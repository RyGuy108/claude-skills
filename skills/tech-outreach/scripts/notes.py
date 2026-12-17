"""Check a draft outreach note against a channel's limits and common problems.

Errors are things that would make the note fail or embarrass the sender (over the
limit, a placeholder left in, a link to a private repo). Warnings are judgment
calls the skill should weigh and explain.
"""
from __future__ import annotations

import re

CHANNELS = {
    # name: (hard character limit or None, soft word target or None)
    "linkedin": (200, None),          # free account connection note
    "linkedin-free": (200, None),
    "linkedin-premium": (300, None),
    "linkedin-message": (8000, 150),
    "x": (10000, 120),
    "x-dm": (10000, 120),
    "email": (None, 120),
    "github": (None, None),
}

STOCK_PHRASES = [
    "i hope this finds you well", "hope this finds you well", "hope you're doing well",
    "hope you are doing well", "i came across your profile", "passionate about", "passionate",
    "leverage", "synergy", "pick your brain", "reaching out because", "i am reaching out",
    "i'm reaching out", "touch base", "circle back", "game-changer", "game changer",
    "revolutionize", "cutting-edge", "cutting edge", "delve", "excited to connect",
    "would love to connect", "dream company", "rockstar", "ninja", "world-class",
    "production-ready", "i know you're busy", "quick question",
]

PLACEHOLDER = re.compile(
    r"\[(?:[A-Z][\w ]{0,30}|name|company|role|link|repo|x)\]|\{\{?\s*\w+\s*\}?\}|<\s*(?:name|company|link|repo)\s*>|\bTODO\b|\bXXX\b|\bTBD\b",
    re.I,
)
GITHUB_REPO = re.compile(r"(?:https?://)?(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?(?=[/\s)\].,;:!?]|$)", re.I)
URL = re.compile(r"https?://\S+|\b[\w-]+\.(?:com|dev|io|ai|org|app|so|co)/\S*", re.I)
BUILT_WORDS = re.compile(r"\b(built|made|wrote|opened|shipped|prototyped|put together|fixed|added|created)\b", re.I)
DASHES = re.compile(r"[–—]|\s--\s|\s-\s")


def check(text: str, channel: str = "linkedin", private_repos: list[str] | None = None,
          subject: str | None = None, allow_dashes: bool = False) -> dict:
    channel = channel.lower()
    if channel not in CHANNELS:
        raise ValueError(f"channel must be one of {', '.join(sorted(CHANNELS))}")
    limit, word_target = CHANNELS[channel]
    body = text.strip()
    length = len(body)
    words = len(body.split())
    errors: list[str] = []
    warnings: list[str] = []

    if not body:
        errors.append("the note is empty")
    if limit is not None and length > limit:
        msg = f"{length} characters, over the {limit}-character limit for {channel}"
        if channel in ("linkedin", "linkedin-free") and length <= 300:
            msg += " (fits only on LinkedIn Premium, which allows 300)"
        errors.append(msg)
    elif limit is not None and length > limit - 10 and limit <= 300:
        warnings.append(f"{length} of {limit} characters: no room left if LinkedIn counts differently")
    if word_target and words > word_target:
        warnings.append(f"{words} words; aim for under {word_target} on {channel}")

    for m in PLACEHOLDER.finditer(body):
        errors.append(f"placeholder left in: {m.group(0)!r}")

    private = {r.lower().strip("/") for r in (private_repos or [])}
    repos = []
    for m in GITHUB_REPO.finditer(body):
        full = f"{m.group(1)}/{m.group(2)}".lower()
        repos.append(full)
        if full in private:
            errors.append(f"links {m.group(1)}/{m.group(2)}, which is still private; the reader will get a 404")
    if repos and not private_repos:
        warnings.append("confirm every linked repo is public before sending: " + ", ".join(sorted(set(repos))))

    lower = body.lower()
    seen = set()
    for phrase in STOCK_PHRASES:
        if phrase in lower and not any(phrase in s for s in seen):
            seen.add(phrase)
            warnings.append(f"stock phrase: {phrase!r}")

    asks = body.count("?")
    if asks > 1:
        warnings.append(f"{asks} questions; keep one clear ask")
    if body.count("!") > 1:
        warnings.append("more than one exclamation mark")
    if not allow_dashes and DASHES.search(body):
        warnings.append("dash found; many readers see dashes as a sign of generated text")
    if not BUILT_WORDS.search(body):
        warnings.append("doesn't say what was built or opened; name the project")
    if channel == "email":
        if not subject:
            warnings.append("email has no subject line")
        elif len(subject.split()) > 8:
            warnings.append(f"subject is {len(subject.split())} words; aim for 8 or fewer")
    if channel.startswith("linkedin") and channel != "linkedin-message" and URL.search(body):
        warnings.append("a link takes a large share of a connection note; it can go in the first message after they accept")
    first = re.split(r"(?<=[.?!])\s", body, maxsplit=1)[0] if body else ""
    if len(first) > 160:
        warnings.append("first sentence is long; open with who you are in a few words")

    return {
        "ok": not errors,
        "channel": channel,
        "length": length,
        "limit": limit,
        "words": words,
        "errors": errors,
        "warnings": warnings,
    }
