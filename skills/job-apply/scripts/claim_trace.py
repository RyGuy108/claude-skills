"""No-fabrication trace check for generated application text.

Drafts carry inline citations naming where each claim comes from:

    At Fernwood I cut late deliveries by 12% [[experience:fernwood/1]].
    Your clinics book 40,000 visits a day [[posting]].

The check is mechanical and deliberately strict about the things a reader
cannot verify: every number and every named thing (technology, product,
organisation, credential) in a sentence must appear in the sources that
sentence cites. A sentence that makes a claim about the owner must cite the
profile, and a term that appears only in the job posting cannot back a claim
about the owner. That is the classic fabrication: echoing the posting's
requirements back as experience.

What it cannot see: a claim made only of ordinary words ("I led the
redesign") is checked for a citation, not for truth. The writer still has to
re-read each cited source; this catches the slips that are easy to miss.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from profile_store import Profile

TAG = re.compile(r"\[\[([^\[\]]+)\]\]")
TAG_AFTER_PUNCT = re.compile(r"([.!?])((?:[ \t]*\[\[[^\[\]]+\]\])+)")
SENTENCE_BREAK = re.compile(r"(?<=[.!?])[\"”’)\]]*[ \t]+")
FIRST_PERSON = re.compile(r"\b(I|I'm|I’m|I've|I’ve|I'd|I’d|I'll|I’ll|[Mm]y|[Mm]e|[Mm]ine|[Ww]e|[Oo]ur)\b")
CLAIM_WORDS = re.compile(
    r"\b(built|build|led|lead|shipped|ship|reduced|cut|raised|increased|improved|designed|created|"
    r"developed|launched|managed|trained|won|grew|wrote|published|founded|organi[sz]ed|secured|"
    r"released|piloted|analy[sz]ed|supported|worked|taught|mentored|scaled|automated|deployed|"
    r"implemented|researched|evaluated|extracted|coordinated|directed|placed|qualified|earned|"
    r"ranked|optimi[sz]ed|migrated|maintained|owned|delivered|contributed|achieved|completed|"
    r"graduated|studied|experience|experienced|proficient|expert|certified|fluent|years?)\b", re.I)
# A token starts at a token boundary and may lead with digits ("3D", "5G"), so
# "3D" is checked whole instead of as a stray "D".
WORD = re.compile(r"(?<![A-Za-z0-9])[0-9]*[A-Za-z][A-Za-z0-9+#]*(?:[.\-/'’][A-Za-z0-9+#]+)*\+*")
LIST_MARKER = re.compile(r"^[\s\"“']*(?:[-*•]+|\d+[.)](?=\s))?[\s\"“']*")
NUMBER = re.compile(
    r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(thousand|million|billion|[kKmMbB](?![A-Za-z]))?")
SCALES = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9}
SMALL = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
NUMBER_WORDS = re.compile(
    r"\b(" + "|".join(sorted((set(SMALL) - {"zero", "one"}) | set(TENS) | {"dozen"}, key=len, reverse=True))
    + r")(?:-(one|two|three|four|five|six|seven|eight|nine))?\b", re.I)
ALWAYS_ALLOWED = {
    "i", "i'm", "i’m", "i've", "i’ve", "i'd", "i’d", "i'll", "i’ll", "dear", "hiring", "manager", "team",
    "sincerely", "regards", "best", "thanks", "thank", "hello", "hi", "mr", "ms", "mx", "mrs", "dr",
    "january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
    "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
}
# Ordinary words that open a sentence. Any other capitalised first word is
# checked like a mid-sentence name, so "Kubernetes clusters were my focus"
# can't slip a tool past the check by leading with it. When a posting is
# given, an -ed or -ing word whose stem has a vowel ("Stabilized", "Getting")
# is an ordinary verb too, unless the posting names it ("IBM Sterling").
STARTERS = set("""
a an the this that these those it its he she they their his her you your we our my me i
and but so or nor yet not no yes also then next later earlier finally first second third last
at during in on for with as after before since when while where why how what who which whether
if because although though once until unless by from to of into onto over under within without
about across along among between beyond through throughout outside inside around near toward
even only just still much many more most some all any few each every both either neither other
another such same here there today now recently currently previously lately again
built build led lead ran run wrote write made make took take grew grow won win set put got get
kept keep cut drove drive taught teach brought bring sold sell own found find chose choose
help work design manage ship create develop reduce raise move add improve launch mentor
please thanks thank one two three four five six seven eight nine ten
drawn additionally especially honestly ultimately originally personally initially already
""".split())


def _words_to_digits(text: str) -> str:
    text = re.sub(r"\bone(?=\s+(hundred|thousand|million|billion)\b)", "1", text, flags=re.I)

    def repl(m: re.Match) -> str:
        word = m[1].lower()
        if word == "dozen":
            return "12"
        return str(TENS.get(word, SMALL.get(word, 0)) + (SMALL[m[2].lower()] if m[2] else 0))

    return NUMBER_WORDS.sub(repl, text)


def numbers_in(text: str) -> set[float]:
    """Numeric values in text; number words and 1k/1M/one million normalised."""
    values = set()
    for m in NUMBER.finditer(_words_to_digits(text)):
        value = float(m[1].replace(",", "") + (f".{m[2]}" if m[2] else ""))
        if m[3]:
            value *= SCALES[m[3].lower()]
        values.add(round(value, 6))
    return values


def _contains(corpus_lower: str, token: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(token.lower())}(?![a-z0-9])", corpus_lower) is not None


def found_in(corpus_lower: str, token: str) -> bool:
    """Token appears in the corpus, allowing a possessive or plural 's'."""
    bare = re.sub(r"['’]s$", "", token)
    variants = {token, bare}
    if len(bare) > 3 and bare.endswith("s"):
        variants.add(bare[:-1])
    return any(_contains(corpus_lower, v) for v in variants)


def _ordinary_start(word: str, posting: str | None) -> bool:
    lower = word.lower()
    if lower in STARTERS:
        return True
    stem = re.sub(r"(ed|ing)$", "", lower)
    return (posting is not None and stem != lower and len(stem) >= 3 and re.search(r"[aeiouy]", stem) is not None
            and re.search(rf"(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])", posting) is None)


def _checkable(token: str, first_word: bool, vocab: set[str], posting: str | None) -> bool:
    core = re.sub(r"['’]s$", "", token)
    if not core or core.lower() in ALWAYS_ALLOWED:
        return False
    return (
        any(c.isdigit() for c in core)
        or any(c in "+#" for c in core)
        or any(c.isupper() for c in core[1:])
        or (core[0].isupper() and not (first_word and _ordinary_start(core, posting)))
        or core.lower() in vocab
    )


def terms_in(sentence: str, vocab: set[str], posting: str | None = None) -> list[str]:
    """Named things a reader could check: capitalised words (a first word only
    when it isn't an ordinary sentence opener), words with digits or symbols,
    camelCase, acronyms, and profile skills. Without posting text, a first
    word counts as an opener only if it is in STARTERS."""
    words = WORD.findall(LIST_MARKER.sub("", sentence, count=1))
    terms = []
    for i, word in enumerate(words):
        word = word.rstrip(".")
        parts = re.split(r"[-/]", word) if re.search(r"[A-Za-z]{2}[-/][A-Za-z]", word) else [word]
        for j, part in enumerate(parts):
            if _checkable(part, i == 0 and j == 0, vocab, posting):
                terms.append(part)
    return terms


@dataclass
class Finding:
    sentence: int
    text: str
    message: str


@dataclass
class Report:
    clean_text: str
    errors: list[Finding] = field(default_factory=list)
    warnings: list[Finding] = field(default_factory=list)

    @property
    def words(self) -> int:
        return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’+#.-]*", self.clean_text))

    @property
    def chars(self) -> int:
        return len(self.clean_text.rstrip("\n"))

    @property
    def ok(self) -> bool:
        return not self.errors


def _move_tags_before_punct(text: str) -> str:
    """'...80%. [[x]]' -> '...80% [[x]].' so a tag belongs to its sentence."""
    return TAG_AFTER_PUNCT.sub(lambda m: f"{m[2]}{m[1]}", text)


def split_sentences(text: str) -> list[str]:
    sentences = []
    for line in text.splitlines():
        sentences.extend(s for s in SENTENCE_BREAK.split(line) if s.strip())
    return sentences


def strip_tags(text: str) -> str:
    text = re.sub(r"[ \t]*\[\[[^\[\]]+\]\]", "", _move_tags_before_punct(text))
    return re.sub(r"[ \t]+([,;:.!?])", r"\1", text).strip() + "\n"


def trace(draft: str, profile: Profile, posting: str | None = None,
          company: str = "", role: str = "") -> Report:
    report = Report(clean_text=strip_tags(draft))
    vocab = profile.skill_vocabulary()
    allowed = {w.lower() for w in profile.owner_name_parts() + WORD.findall(company)}
    role_words = sorted({w.lower() for w in WORD.findall(role)}, key=len, reverse=True)
    role_word = rf"(?<![\w])(?:{'|'.join(map(re.escape, role_words))})(?:['’]s)?(?![\w])"
    role_run = re.compile(rf"{role_word}(?:\s+{role_word})" + ("+" if len(role_words) > 1 else "*"), re.I)
    posting_lower = (posting or "").lower()
    posting_numbers = numbers_in(posting or "")

    for n, sentence in enumerate(split_sentences(_move_tags_before_punct(draft)), start=1):
        plain = re.sub(r"[ \t]+([,;:.!?])", r"\1", TAG.sub("", sentence)).strip()
        if not plain:
            continue
        snippet = plain if len(plain) <= 90 else plain[:87] + "..."

        def error(message: str) -> None:
            report.errors.append(Finding(n, snippet, message))

        cited = []
        cites_posting = False
        for ref in (r.strip() for tag in TAG.findall(sentence) for r in tag.split(",")):
            if not ref:
                continue
            if ref == "posting":
                cites_posting = True
                if posting is None:
                    error("cites [[posting]] but no posting text was given (--posting)")
            elif ref in profile.sources:
                cited.append(profile.sources[ref])
                if profile.sources[ref].draft:
                    report.warnings.append(Finding(n, snippet, f"cites {ref}, which the owner has not confirmed (draft)"))
            else:
                close = difflib.get_close_matches(ref, list(profile.sources), n=3)
                error(f"unknown source [[{ref}]]" + (f" (did you mean {', '.join(close)}?)" if close else ""))

        numbers = numbers_in(plain)
        checked = role_run.sub("role", plain) if role_words and not cited else plain
        terms = [t for t in terms_in(checked, vocab, posting or "") if re.sub(r"['’]s$", "", t).lower() not in allowed]
        self_claim = bool(FIRST_PERSON.search(plain)) and bool(CLAIM_WORDS.search(plain) or numbers or terms)
        if self_claim and not cited:
            error("makes a claim about the owner but cites no profile source")
            continue
        corpus_lower = "\n".join(s.text for s in cited).lower()
        about_role = cites_posting and not cited and not FIRST_PERSON.search(plain)
        posting_only = ("appears only in the posting; posting facts need a sentence of their own about the role "
                        "that cites only [[posting]] and never backs a claim about the owner")

        for value in sorted(numbers - numbers_in(corpus_lower)):
            if value in posting_numbers:
                if not about_role:
                    error(f"number {value:g} {posting_only}")
            else:
                error(f"number {value:g} is not in any cited source")

        for term in terms:
            if found_in(corpus_lower, term):
                continue
            if posting_lower and found_in(posting_lower, term):
                if not about_role:
                    error(f"'{term}' {posting_only}")
                continue
            elsewhere = [sid for sid, s in profile.sources.items()
                         if (":" in sid or "." in sid) and found_in(s.text.lower(), term)]
            error(f"'{term}' is not in the cited sources"
                  + (f"; it appears in {', '.join(elsewhere[:3])}" if elsewhere else "; it is not in the profile at all"))
    return report
