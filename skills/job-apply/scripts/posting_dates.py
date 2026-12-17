"""Turn whatever a job board shows as a posting date into a verified age.

A posting counts as recent only when its *oldest possible* age is within the
window. Relative labels are ranges ("1 week ago" can mean 7-13 days), so a
label that straddles the cutoff is reported as unverified rather than
guessed. Anything that is not a posting date (an "updated" stamp, a closing
date, an unrecognised string) is unverified too.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

WINDOW_DAYS = 7

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
WORD_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
# Bare "m" is deliberately absent: it means minutes on some boards and months on others.
UNITS = {"minute": "minute", "min": "minute", "hour": "hour", "hr": "hour", "h": "hour",
         "day": "day", "d": "day", "week": "week", "wk": "week", "w": "week",
         "month": "month", "mo": "month", "year": "year", "yr": "year", "y": "year"}
RELATIVE = re.compile(
    r"(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s*(\+)?\s*"
    r"(minute|min|hour|hr|h|day|d|week|wk|w|month|mo|year|yr|y)s?\s*(\+)?(\s+ago)?"
)
NOT_A_POSTING_DATE = re.compile(r"\b(updated|modified|edited|closes|closing|deadline|expires|apply by|valid through)\b", re.I)
LEADING_LABEL = re.compile(r"^(posted|reposted|listed|published|active)\s*(on\s*)?:?\s*")


@dataclass
class Age:
    """Possible age of a posting in whole days; max_days None = no upper bound."""
    min_days: int | None
    max_days: int | None
    posted: date | None = None
    note: str = ""


def _unverified(note: str) -> Age:
    return Age(None, None, None, note)


def _exact(posted: date, today: date, note: str) -> Age:
    days = (today - posted).days
    return Age(days, days, posted, note)


def parse_posted(raw, today: date) -> Age:
    """Parse a posting-date value: ISO date/datetime, epoch seconds or
    milliseconds (Lever's createdAt), a written date, or a relative label."""
    if raw is None or isinstance(raw, bool) or (isinstance(raw, str) and not raw.strip()):
        return _unverified("no posting date shown")
    if isinstance(raw, (int, float)):
        seconds = raw / 1000 if raw > 10**11 else raw
        return _exact(datetime.fromtimestamp(seconds, tz=timezone.utc).date(), today, "epoch timestamp (UTC)")

    text = " ".join(str(raw).split())
    lower = text.lower()
    if NOT_A_POSTING_DATE.search(lower):
        return _unverified(f"{text!r} is not a posting date")
    if re.fullmatch(r"\d{10}(\d{3})?", lower):
        return parse_posted(int(lower), today)

    iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})([t ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(z|[+-]\d{2}:?\d{2})?)?", lower)
    if iso:
        try:
            return _exact(date(int(iso[1]), int(iso[2]), int(iso[3])), today, "ISO date")
        except ValueError:
            return _unverified(f"invalid date {text!r}")

    lower = LEADING_LABEL.sub("", lower)
    for parser in (_parse_relative, _parse_written):
        age = parser(lower, today)
        if age is not None:
            return age
    return _unverified(f"unrecognised posting date {text!r}")


def _parse_relative(lower: str, today: date) -> Age | None:
    if lower in ("just posted", "just now", "today", "moments ago", "a moment ago", "now"):
        return Age(0, 0, today, "posted today")
    if lower == "yesterday":
        return Age(1, 1, today - timedelta(days=1), "posted yesterday")
    if lower == "this week":
        return Age(0, 6, None, "posted this week")
    if lower == "last week":
        return Age(1, 13, None, "posted last week")
    if re.fullmatch(r"(over|more than) (a|one|1) (week|wk)s? ago", lower):
        return Age(8, None, None, "over a week ago")

    m = RELATIVE.fullmatch(lower)
    if not m:
        return None
    count = int(m[1]) if m[1].isdigit() else WORD_NUMBERS[m[1]]
    unit = UNITS[m[3]]
    open_ended = bool(m[2] or m[4])  # "30+ days ago"
    note = f"{count}{'+' if open_ended else ''} {unit}{'s' if count != 1 else ''} ago"
    if unit in ("minute", "hour"):
        # Hours ago can cross midnight, so allow one extra day.
        low = int((count if unit == "hour" else count / 60) // 24)
        return Age(low, None if open_ended else low + 1, None, note)
    if unit == "day":
        if open_ended:
            return Age(count, None, None, note)
        return Age(count, count, today - timedelta(days=count), note)
    # Boards round down: "2 weeks ago" covers 14-20 days, "1 month ago" 28-61.
    per = {"week": (7, 7), "month": (28, 31), "year": (365, 366)}[unit]
    max_days = None if open_ended else (count + 1) * per[1] - 1
    return Age(count * per[0], max_days, None, note)


def _parse_written(lower: str, today: date) -> Age | None:
    lower = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", lower.replace(",", " ")).strip()

    # 12/03/2026 is ambiguous between month-first and day-first unless one
    # reading is impossible, so both readings must agree.
    m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", lower)
    if m:
        a, b, year = int(m[1]), int(m[2]), int(m[3])
        readings = set()
        for month, day in ((a, b), (b, a)):
            try:
                readings.add(date(year, month, day))
            except ValueError:
                pass
        if len(readings) == 1:
            return _exact(readings.pop(), today, "numeric date")
        if readings:
            return _unverified(f"{lower!r} is ambiguous (month/day order unknown)")
        return _unverified(f"invalid date {lower!r}")

    month = day = year = None
    for part in lower.split():
        if month is None and part.isalpha() and part[:3] in MONTHS:
            month = MONTHS[part[:3]]
        elif part.isdigit() and len(part) == 4 and year is None:
            year = int(part)
        elif part.isdigit() and day is None and 1 <= int(part) <= 31:
            day = int(part)
        elif part != "of":
            return None
    if month is None or day is None:
        return None
    if year is not None:
        try:
            return _exact(date(year, month, day), today, "written date")
        except ValueError:
            return _unverified(f"invalid date {lower!r}")
    # No year shown: a posting date cannot be in the future, so the most
    # recent past occurrence of that month and day is the only reading.
    for candidate_year in (today.year, today.year - 1):
        try:
            candidate = date(candidate_year, month, day)
        except ValueError:
            continue
        if candidate <= today:
            return _exact(candidate, today, "written date, year inferred as the most recent past one")
    return _unverified(f"invalid date {lower!r}")


def classify(age: Age, window: int = WINDOW_DAYS) -> tuple[str, str]:
    """Return (status, reason). status is recent (certainly within the
    window), stale (certainly older) or unverified (unknown, ambiguous,
    straddling the cutoff, or in the future)."""
    if age.min_days is None:
        return "unverified", age.note
    if age.min_days < 0:
        return "unverified", f"{age.note}; date is in the future"
    if age.max_days is not None and age.max_days <= window:
        return "recent", age.note
    if age.min_days > window:
        return "stale", age.note
    return "unverified", f"{age.note}; could be older than {window} days"


def describe(age: Age) -> str:
    if age.min_days is None:
        return "unknown"
    if age.max_days == age.min_days:
        return f"{age.min_days}d"
    if age.max_days is None:
        return f"{age.min_days}+d"
    return f"{age.min_days}-{age.max_days}d"
