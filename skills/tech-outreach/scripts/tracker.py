"""The target tracker: one record per company (and role), moved through stages."""
from __future__ import annotations

import csv
import json
import os
import re
import tempfile
from datetime import date, timedelta
from pathlib import Path

STAGES = ("found", "researched", "idea-picked", "building", "built", "public",
          "drafted", "sent", "replied", "call", "closed")
SOURCES = ("company", "jd", "find")
FOLLOW_UP_WORKDAYS = 5
MAX_FOLLOW_UPS = 1
FIELDS = ("id", "company", "role", "source", "url", "stage", "repo", "pr", "contact",
          "channel", "sent_on", "follow_up_on", "follow_ups", "notes", "updated")


class TrackerError(ValueError):
    pass


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "target"


def add_workdays(start: date, days: int) -> date:
    d = start
    left = days
    while left > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            left -= 1
    return d


def load(path: Path) -> dict:
    if not path.is_file():
        return {"version": 1, "targets": []}
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or not isinstance(data.get("targets"), list):
        raise TrackerError(f"{path} is not a tracker file")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".targets-", suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def find(data: dict, target_id: str) -> dict:
    for t in data["targets"]:
        if t["id"] == target_id:
            return t
    raise TrackerError(f"no target with id {target_id!r}")


def add(data: dict, company: str, today: date, role: str = "", source: str = "company",
        url: str = "", notes: str = "") -> dict:
    if not company.strip():
        raise TrackerError("company is required")
    if source not in SOURCES:
        raise TrackerError(f"source must be one of {', '.join(SOURCES)}")
    target_id = slug(company + (f" {role}" if role else ""))
    if any(t["id"] == target_id for t in data["targets"]):
        raise TrackerError(f"{target_id!r} is already tracked")
    record = {f: "" for f in FIELDS}
    record.update(id=target_id, company=company.strip(), role=role.strip(), source=source,
                  url=url, stage="found", follow_ups=0, notes=notes, updated=today.isoformat())
    data["targets"].append(record)
    return record


def update(data: dict, target_id: str, today: date, stage: str | None = None,
           on: date | None = None, followed_up: bool = False, **fields: str | None) -> dict:
    t = find(data, target_id)
    if stage is not None:
        if stage not in STAGES:
            raise TrackerError(f"stage must be one of {', '.join(STAGES)}")
        t["stage"] = stage
        if stage == "sent":
            sent = on or today
            t["sent_on"] = sent.isoformat()
            t["follow_up_on"] = add_workdays(sent, FOLLOW_UP_WORKDAYS).isoformat()
    for key, value in fields.items():
        if key not in FIELDS or key in ("id", "stage", "follow_ups", "updated"):
            raise TrackerError(f"unknown field {key!r}")
        if value is not None:
            if key == "notes" and t.get("notes"):
                t["notes"] = f"{t['notes']} | {value}"
            else:
                t[key] = value
    if followed_up:
        if t["stage"] != "sent":
            raise TrackerError("a follow-up only applies to a target at stage 'sent'")
        t["follow_ups"] = int(t.get("follow_ups") or 0) + 1
        t["follow_up_on"] = ""
    t["updated"] = today.isoformat()
    return t


def listing(data: dict, stage: str | None = None) -> list[dict]:
    rows = data["targets"]
    if stage:
        if stage not in STAGES:
            raise TrackerError(f"stage must be one of {', '.join(STAGES)}")
        rows = [t for t in rows if t["stage"] == stage]
    return sorted(rows, key=lambda t: (STAGES.index(t["stage"]), t["company"].lower()))


def due(data: dict, today: date) -> list[dict]:
    out = []
    for t in data["targets"]:
        if t["stage"] != "sent" or not t.get("follow_up_on"):
            continue
        if int(t.get("follow_ups") or 0) >= MAX_FOLLOW_UPS:
            continue
        if date.fromisoformat(t["follow_up_on"]) <= today:
            out.append(t)
    return sorted(out, key=lambda t: t["follow_up_on"])


def export_csv(data: dict, dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for t in listing(data):
            w.writerow(t)
    return len(data["targets"])
