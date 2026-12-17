"""Apply the freshness rules to what a company lookup found, and lay it out.

Input is a JSON file the coach writes while researching:

{
  "company": "Acme", "role": "SWE intern",
  "rounds": ["Online test", "Recruiter call", "Coding", "Hiring manager"],
  "sources": [{"url": "...", "type": "forum", "last_updated": "2026-11-02", "status": "ok"}],
  "reports": [{"url": "...", "source": "<url of the source it came from>",
               "posted": "2026-10-14", "round": "Coding",
               "question": "Merge overlapping intervals", "key": "merge-intervals"}]
}

Rules (from the skill's spec):
* a source that is gone, or not updated for more than SOURCE_MAX_AGE days, is dropped
* reports newer than REPORT_MAX_AGE days are kept; older ones are used only when
  fewer than MIN_RECENT recent reports exist, and are marked as older
* each question shows its links, newest post date and how many reports mention it
* rounds with no reports are named, so the gaps are visible
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

SOURCE_MAX_AGE = 365
REPORT_MAX_AGE = 365
MIN_RECENT = 3


def _d(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _key(report: dict) -> str:
    if report.get("key"):
        return str(report["key"]).strip().lower()
    return re.sub(r"[^a-z0-9]+", " ", str(report.get("question", "")).lower()).strip()


def apply_rules(data: dict, today: date, report_max_age: int = REPORT_MAX_AGE,
                source_max_age: int = SOURCE_MAX_AGE, min_recent: int = MIN_RECENT) -> dict:
    kept_sources, dropped_sources = [], []
    for src in data.get("sources", []):
        updated = _d(src.get("last_updated"))
        if src.get("status") in ("gone", "error", "login"):
            dropped_sources.append({**src, "reason": src["status"]})
        elif updated is None:
            dropped_sources.append({**src, "reason": "no update date"})
        elif (today - updated).days > source_max_age:
            dropped_sources.append({**src, "reason": f"not updated since {updated}"})
        else:
            kept_sources.append(src)
    dropped_urls = {s.get("url") for s in dropped_sources}

    reports = [r for r in data.get("reports", []) if r.get("source") not in dropped_urls and _d(r.get("posted"))]
    undated = [r for r in data.get("reports", []) if not _d(r.get("posted"))]
    cutoff = today - timedelta(days=report_max_age)
    recent = [r for r in reports if _d(r["posted"]) >= cutoff]
    older = [r for r in reports if _d(r["posted"]) < cutoff]
    # One post can describe several rounds; count posts, not entries.
    n_recent = len({_post(r) for r in recent})
    n_older = len({_post(r) for r in older})
    used_older = n_recent < min_recent
    pool = [dict(r, older=False) for r in recent] + ([dict(r, older=True) for r in older] if used_older else [])

    rounds = list(data.get("rounds", []))
    for r in pool:
        if r.get("round") and r["round"] not in rounds:
            rounds.append(r["round"])
    grouped: dict[str, dict[str, dict]] = {name: {} for name in rounds}
    for r in pool:
        bucket = grouped.setdefault(r.get("round") or "Unknown round", {})
        q = bucket.setdefault(_key(r), {"question": r.get("question", ""), "mentions": 0, "links": [],
                                         "newest": r["posted"], "older": True})
        q["mentions"] += 1
        if r.get("url") and r["url"] not in q["links"]:
            q["links"].append(r["url"])
        q["newest"] = max(q["newest"], r["posted"])
        q["older"] = q["older"] and r["older"]
    by_round = {name: list(qs.values()) for name, qs in grouped.items()}
    for qs in by_round.values():
        qs.sort(key=lambda q: (-q["mentions"], _neg_date(q["newest"])))
    return {
        "company": data.get("company"), "role": data.get("role"), "today": today.isoformat(),
        "recent_reports": n_recent, "older_reports_used": n_older if used_older else 0,
        "older_reports_skipped": 0 if used_older else n_older, "undated_reports_skipped": len(undated),
        "sources_kept": kept_sources, "sources_dropped": dropped_sources,
        "by_round": by_round, "rounds_without_reports": [n for n, qs in by_round.items() if not qs],
    }


def _post(report: dict) -> str:
    return report.get("url") or json.dumps(report, sort_keys=True)


def _neg_date(iso: str) -> int:
    return -date.fromisoformat(iso).toordinal()


def to_markdown(result: dict) -> str:
    lines = [f"## {result.get('company') or 'Company'} — {result.get('role') or 'role'} "
             f"(reports as of {result['today']})", ""]
    lines.append(f"{result['recent_reports']} reports from the last 12 months"
                 + (f", plus {result['older_reports_used']} older ones because fewer than "
                    f"{MIN_RECENT} recent reports exist" if result["older_reports_used"] else "") + ".")
    lines.append("Questions are what applicants reported, not confirmed by the company.")
    lines.append("")
    for n, (name, qs) in enumerate(result["by_round"].items(), start=1):
        lines.append(f"### {n}. {name}")
        if not qs:
            lines.append("No reports found for this round.")
        for q in qs:
            tag = " (older)" if q["older"] else ""
            links = ", ".join(q["links"]) or "no link"
            lines.append(f"- {q['question']} — {q['mentions']} report(s), newest {q['newest']}{tag}; {links}")
        lines.append("")
    if result["sources_dropped"]:
        lines.append("Sources skipped: " + "; ".join(f"{s.get('url')} ({s['reason']})" for s in result["sources_dropped"]))
    return "\n".join(lines).rstrip() + "\n"


def load(path) -> dict:
    with open(path) as fh:
        return json.load(fh)
