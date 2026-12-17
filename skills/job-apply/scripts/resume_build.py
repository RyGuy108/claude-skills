"""Build a tailored one-page resume from a plan that only points at the profile.

A plan (JSON) selects and orders profile entries and bullets; it may reword
a bullet, but every number and named term in the new wording must already be
in that bullet's source. Skills listed must exist in the profile. So a
tailored resume can drop, reorder and reword, never add facts.

{
  "summary": {"text": "...", "refs": ["experience:acme", "projects:pantry-planner"]},
  "links": ["github", "linkedin"],
  "sections": [
    {"title": "Experience", "entries": [
      {"ref": "experience:acme", "stack": ["C++20", "PostgreSQL"],
       "bullets": [{"ref": "experience:acme/2"},
                   {"ref": "experience:acme/1", "text": "Reworded, same facts"}]}]},
    {"title": "Education", "entries": [{"ref": "education:state-u", "details": ["gpa", "certificates"]}]},
    {"title": "Skills", "lines": [{"label": "Languages", "items": ["Python", "C++20"]}]}
  ]
}

"details" prints other fields of the entry as they are in the profile (e.g. gpa,
honors, certificates, coursework) on a line under its heading.
"""
from __future__ import annotations

import re

from claim_trace import found_in, numbers_in, terms_in
from doc_render import unprintable
from profile_store import PLACEHOLDER, Profile

TITLE_KEYS = ("title", "name", "degree")
ORG_KEYS = ("org", "company", "school", "issuer", "venue")
MONTH_NAMES = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class PlanError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


def format_month(value) -> str:
    text = str(value).strip()
    if text.lower() == "present":
        return "Present"
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", text)
    return f"{MONTH_NAMES[int(m[2]) - 1]} {m[1]}" if m and 1 <= int(m[2]) <= 12 else text


def entry_dates(entry: dict) -> str:
    if entry.get("dates"):
        return str(entry["dates"])
    start, end = entry.get("start"), entry.get("end")
    if start and end:
        return f"{format_month(start)} – {format_month(end)}"
    return format_month(start or end or entry.get("date", ""))


def entry_heading(entry: dict) -> tuple[str, str, str]:
    """(bold title, rest of the left side, dates on the right)."""
    title = next((str(entry[k]) for k in TITLE_KEYS if entry.get(k)), "")
    org = next((str(entry[k]) for k in ORG_KEYS if entry.get(k)), "")
    rest = ", ".join(part for part in (org, str(entry.get("location", ""))) if part)
    if title and rest:
        rest = f", {rest}"
    elif not title:
        title, rest = rest, ""
    return title, rest, entry_dates(entry)


def unsupported(text: str, source: str, vocab: set[str]) -> list[str]:
    """Numbers and named terms in text that the source text doesn't contain."""
    source_lower = source.lower()
    missing = [f"{v:g}" for v in sorted(numbers_in(text) - numbers_in(source))]
    missing += [t for t in terms_in(text, vocab) if not found_in(source_lower, t)]
    return missing


def contact_line(profile: Profile, link_keys: list[str] | None) -> str:
    contact = profile.data.get("contact", {})
    links = profile.data.get("links", {})
    keys = link_keys if link_keys is not None else [k for k in links if k != "draft"]
    parts = [str(contact.get(k, "")) for k in ("location", "phone", "email")]
    parts += [re.sub(r"^https?://(www\.)?", "", str(links.get(k, ""))).rstrip("/") for k in keys]
    return " · ".join(p for p in parts if p)


def build_blocks(plan: dict, profile: Profile) -> list[tuple]:
    """Resolve a plan into layout blocks, or raise PlanError listing every
    reference or wording the profile does not support."""
    problems: list[str] = []
    vocab = profile.skill_vocabulary()
    contact = profile.data.get("contact", {})
    blocks: list[tuple] = [("name", str(contact.get("name", ""))),
                           ("contact", contact_line(profile, plan.get("links")))]

    summary = plan.get("summary")
    if summary:
        refs = summary.get("refs", [])
        unknown = [r for r in refs if r not in profile.sources]
        if unknown or not refs:
            problems.append(f"summary: refs must name profile sources (unknown: {unknown or 'none given'})")
        else:
            missing = unsupported(summary.get("text", ""), "\n".join(profile.sources[r].text for r in refs), vocab)
            if missing:
                problems.append(f"summary: not supported by its refs: {', '.join(missing)}")
        blocks.append(("para", summary.get("text", "")))

    profile_text = "\n".join([*profile.sources, *(s.text for s in profile.sources.values())])

    def check_heading(kind: str, text: str) -> None:
        missing = unsupported(f"x {text}", profile_text, vocab)
        if missing:
            problems.append(f"{kind} '{text}': not in the profile: {', '.join(missing)}")

    for section in plan.get("sections", []):
        title = section.get("title", "")
        check_heading("section title", title)
        blocks.append(("section", title))
        for line in section.get("lines", []):
            items = [str(i) for i in line.get("items", [])]
            problems += [f"{title}: skill '{i}' is not in the profile" for i in items if i.lower() not in vocab]
            check_heading("line label", line.get("label", ""))
            blocks.append(("line", line.get("label", ""), ", ".join(items)))
        for planned in section.get("entries", []):
            ref = planned.get("ref", "")
            entry = profile.entry(ref)
            if entry is None:
                problems.append(f"{title}: unknown entry {ref!r}")
                continue
            blocks.append(("entry", *entry_heading(entry)))
            stack = [str(s) for s in planned.get("stack", [])]
            entry_text = profile.sources[ref].text.lower()
            problems += [f"{ref}: stack item '{s}' is not part of this entry" for s in stack if not found_in(entry_text, s)]
            if stack:
                blocks.append(("sub", " · ".join(stack)))
            details = []
            for key in planned.get("details", []):
                value = entry.get(key)
                if not value:
                    problems.append(f"{ref}: detail {key!r} is empty or not in this entry")
                    continue
                text = ", ".join(map(str, value)) if isinstance(value, list) else str(value)
                details.append(f"GPA: {text}" if key == "gpa" else text)
            if details:
                blocks.append(("sub", " · ".join(details)))
            for bullet in planned.get("bullets", []):
                bullet_ref = bullet.get("ref", "")
                if not bullet_ref.startswith(f"{ref}/") or bullet_ref not in profile.sources:
                    problems.append(f"{ref}: {bullet_ref!r} is not one of this entry's bullets")
                    continue
                original = entry["bullets"][int(bullet_ref.rsplit("/", 1)[1]) - 1]
                text = bullet.get("text") or original
                missing = unsupported(text, profile.sources[bullet_ref].text, vocab)
                if missing:
                    problems.append(f"{bullet_ref}: rewording adds facts not in the source: {', '.join(missing)}")
                blocks.append(("bullet", text))
    for block in blocks:
        for part in block[1:]:
            if not isinstance(part, str):
                continue
            if found := PLACEHOLDER.search(part):
                problems.append(f"template placeholder {found.group()} would be printed; fill it in the profile first")
            if bad := unprintable(part):
                problems.append(f"{part!r}: the PDF font cannot print {' '.join(bad)}; use a plain equivalent")
    if problems:
        raise PlanError(problems)
    return blocks
