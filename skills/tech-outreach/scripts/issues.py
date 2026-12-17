"""Rank a repo's open issues for a first outside contribution.

Input is the JSON GitHub's REST API returns for
``GET /repos/OWNER/REPO/issues?state=open`` and, optionally, for
``GET /repos/OWNER/REPO/pulls?state=open``. An issue is dropped if it is a pull
request, closed, locked, assigned, already mentioned by an open pull request, or
quiet for longer than ``max_age_days``. The rest are scored and explained.
"""
from __future__ import annotations

import re
from datetime import date, datetime

FRIENDLY_LABELS = ("good first issue", "good-first-issue", "help wanted", "help-wanted",
                   "beginner", "easy", "starter", "first-timers-only", "contributions welcome")
FEATURE_LABELS = ("enhancement", "feature", "feature request", "improvement")
SKIP_LABELS = ("wontfix", "won't fix", "duplicate", "invalid", "question", "discussion",
               "needs design", "blocked", "on hold", "do not merge")
MAINTAINER_ASSOC = ("OWNER", "MEMBER", "COLLABORATOR")


def _day(ts: str) -> date:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).date()


def _labels(issue: dict) -> list[str]:
    out = []
    for lab in issue.get("labels") or []:
        name = lab.get("name") if isinstance(lab, dict) else lab
        if name:
            out.append(str(name).lower())
    return out


def mentioned_numbers(pulls: list[dict]) -> set[int]:
    nums: set[int] = set()
    for pr in pulls or []:
        if pr.get("state", "open") != "open":
            continue
        text = f"{pr.get('title') or ''}\n{pr.get('body') or ''}\n{(pr.get('head') or {}).get('ref') or ''}"
        nums.update(int(n) for n in re.findall(r"(?<![\w/])#(\d+)\b", text))
        nums.update(int(n) for n in re.findall(r"/issues/(\d+)\b", text))
        nums.update(int(n) for n in re.findall(r"(?:issue|fix|fixes|close|closes|resolve|resolves)[-_ ]?(\d+)\b", text, re.I))
    return nums


def rank(issues: list[dict], pulls: list[dict] | None, today: date, max_age_days: int = 120,
         limit: int = 15) -> dict:
    taken = mentioned_numbers(pulls or [])
    kept, dropped = [], {"pull_request": 0, "not_open": 0, "locked": 0, "assigned": 0,
                         "has_open_pr": 0, "stale": 0, "skip_label": 0}
    for it in issues:
        if "pull_request" in it:
            dropped["pull_request"] += 1
            continue
        if it.get("state", "open") != "open":
            dropped["not_open"] += 1
            continue
        if it.get("locked"):
            dropped["locked"] += 1
            continue
        if it.get("assignee") or it.get("assignees"):
            dropped["assigned"] += 1
            continue
        num = int(it["number"])
        if num in taken:
            dropped["has_open_pr"] += 1
            continue
        labels = _labels(it)
        if any(s in labels for s in SKIP_LABELS):
            dropped["skip_label"] += 1
            continue
        updated = _day(it.get("updated_at") or it.get("created_at"))
        age = (today - updated).days
        if age > max_age_days:
            dropped["stale"] += 1
            continue

        score, why = 0, []
        if any(l in FRIENDLY_LABELS for l in labels):
            score += 3
            why.append("labeled for newcomers")
        if "bug" in labels:
            score += 1
            why.append("bug")
        if any(l in FEATURE_LABELS for l in labels):
            score += 1
            why.append("feature request")
        if it.get("author_association") in MAINTAINER_ASSOC:
            score += 2
            why.append("filed by a maintainer")
        comments = int(it.get("comments") or 0)
        if comments <= 3:
            score += 1
            why.append(f"{comments} comments")
        elif comments > 10:
            score -= 1
            why.append(f"busy thread ({comments} comments)")
        body = it.get("body") or ""
        if len(body) >= 200:
            score += 1
            why.append("detailed description")
        elif len(body) < 40:
            score -= 1
            why.append("thin description")
        if age <= 30:
            score += 1
            why.append(f"active {age} days ago")
        kept.append({
            "number": num,
            "title": it.get("title", ""),
            "url": it.get("html_url", ""),
            "labels": labels,
            "score": score,
            "why": why,
            "updated": updated.isoformat(),
        })
    kept.sort(key=lambda r: (-r["score"], -date.fromisoformat(r["updated"]).toordinal(), r["number"]))
    return {"candidates": kept[:limit], "considered": len(issues), "kept": len(kept), "dropped": dropped}
