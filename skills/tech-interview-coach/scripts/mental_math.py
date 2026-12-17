"""Timed mental-math sets in the style of trading-firm online tests.

``generate`` makes a seeded set of questions and keeps the answer key in a
session file, so the coach can show only the questions. ``score`` reads the
candidate's answers, counts the time since the set was generated, and scores
with optional negative marking (a wrong answer costs points; a skip costs none).
"""
from __future__ import annotations

import json
import math
import random
import re
import time
from fractions import Fraction
from pathlib import Path

TYPES = ("add", "sub", "mul", "div", "decimal", "percent", "fraction")


def _q(rng: random.Random, kind: str) -> tuple[str, Fraction]:
    if kind == "add":
        a, b = rng.randint(100, 999), rng.randint(10, 999)
        return f"{a} + {b}", Fraction(a + b)
    if kind == "sub":
        a, b = rng.randint(100, 999), rng.randint(10, 999)
        a, b = max(a, b), min(a, b)
        return f"{a} - {b}", Fraction(a - b)
    if kind == "mul":
        if rng.random() < 0.5:
            a, b = rng.randint(12, 99), rng.randint(3, 9)
        else:
            a, b = rng.randint(11, 39), rng.randint(11, 29)
        return f"{a} × {b}", Fraction(a * b)
    if kind == "div":
        b, q = rng.randint(3, 19), rng.randint(6, 60)
        return f"{b * q} ÷ {b}", Fraction(q)
    if kind == "decimal":
        a = Fraction(rng.choice([25, 5, 125, 75, 2, 4, 15]), rng.choice([10, 100, 1000]))
        b = rng.randint(4, 96)
        return f"{float(a):g} × {b}", a * b
    if kind == "percent":
        p, n = rng.choice([5, 10, 12.5, 15, 20, 25, 30, 40, 60, 75]), rng.randint(2, 40) * 8
        return f"{p:g}% of {n}", Fraction(str(p)) * n / 100
    if kind == "fraction":
        d = rng.choice([4, 5, 8, 16, 20, 25, 40])
        n = rng.choice([k for k in range(1, d) if math.gcd(k, d) == 1])
        return f"{n}/{d} as a decimal", Fraction(n, d)
    raise ValueError(kind)


def generate(count: int = 80, minutes: float = 8, seed: int | None = None,
             types: tuple[str, ...] = TYPES, negative: float = 0.0) -> dict:
    seed = seed if seed is not None else random.SystemRandom().randrange(10**9)
    rng = random.Random(seed)
    questions = []
    for i in range(count):
        text, answer = _q(rng, types[i % len(types)] if i < len(types) else rng.choice(types))
        questions.append({"n": i + 1, "text": text, "answer": str(answer)})
    return {"seed": seed, "count": count, "minutes": minutes, "negative": negative,
            "started": time.time(), "questions": questions}


def save_session(session: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(session, indent=2) + "\n")


def questions_only(session: dict) -> str:
    return "\n".join(f"{q['n']}. {q['text']}" for q in session["questions"])


def parse_answers(text: str, count: int) -> dict[int, str]:
    """Accept "12: 340", "12) 340", "12. 340" lines, or bare answers in order.

    A period only counts as a numbering mark when a space or the end of the line
    follows it, so a bare decimal answer such as "0.75" is not read as answer 0.
    """
    answers: dict[int, str] = {}
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    numbered = re.compile(r"^(\d+)\s*(?:[:)]|\.(?=\s|$))\s*(.*)$")
    if lines and all(numbered.match(ln) for ln in lines):
        for ln in lines:
            m = numbered.match(ln)
            answers[int(m.group(1))] = m.group(2).strip()
    else:
        # Bare answers go in order; a blank line inside the list is a skip.
        raw = [ln.strip() for ln in text.strip("\n").splitlines()]
        while raw and not raw[0]:
            raw.pop(0)
        for i, ln in enumerate(raw[:count], start=1):
            if ln:
                answers[i] = ln
    return answers


def _as_fraction(value: str) -> Fraction | None:
    value = value.replace(",", "").replace(" ", "")
    if value in ("", "-", "skip", "?"):
        return None
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError):
        return None


def score(session: dict, answers_text: str, now: float | None = None) -> dict:
    now = now if now is not None else time.time()
    elapsed = now - session["started"]
    limit = session["minutes"] * 60
    answers = parse_answers(answers_text, session["count"])
    right = wrong = skipped = 0
    misses = []
    by_type: dict[str, list[int]] = {}
    for q in session["questions"]:
        given = _as_fraction(answers.get(q["n"], ""))
        kind = _kind_of(q["text"])
        tally = by_type.setdefault(kind, [0, 0])
        tally[1] += 1
        if given is None:
            skipped += 1
            continue
        if given == Fraction(q["answer"]):
            right += 1
            tally[0] += 1
        else:
            wrong += 1
            misses.append({"n": q["n"], "question": q["text"], "given": answers[q["n"]],
                           "answer": _pretty(Fraction(q["answer"]))})
    points = right - session.get("negative", 0) * wrong
    return {
        "right": right, "wrong": wrong, "skipped": skipped, "points": points,
        "elapsed_seconds": round(elapsed), "limit_seconds": round(limit), "over_time": elapsed > limit,
        "accuracy": round(right / (right + wrong), 3) if right + wrong else None,
        "by_type": {k: f"{v[0]}/{v[1]}" for k, v in by_type.items()},
        "misses": misses,
    }


def _kind_of(text: str) -> str:
    if "%" in text:
        return "percent"
    if "as a decimal" in text:
        return "fraction"
    if "×" in text:
        return "decimal" if "." in text.split("×")[0] else "mul"
    if "÷" in text:
        return "div"
    return "add" if "+" in text else "sub"


def _pretty(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{float(value):g}"
