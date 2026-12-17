"""Bundled practice exercises: list them and copy the candidate's part into a workspace.

Each exercise folder under assets/exercises/ has:
  exercise.json   name, kind, title, language, summary, number of stages
  candidate/      starting files the candidate works in
  stages/N/       (staged exercises) the spec and tests unlocked at stage N
  coach/          answer key and reference code; never copied to the workspace
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "assets" / "exercises"


def catalog() -> list[dict]:
    items = []
    for meta in sorted(ROOT.glob("*/exercise.json")):
        info = json.loads(meta.read_text())
        info["path"] = str(meta.parent)
        items.append(info)
    return items


def get(name: str) -> dict:
    for item in catalog():
        if item["name"] == name:
            return item
    raise KeyError(f"no exercise named {name!r}; try `exercise list`")


def copy(name: str, dest: Path, stage: int = 1) -> list[str]:
    """Copy the candidate files, plus stages 1..stage, into dest. Returns copied paths."""
    info = get(name)
    src = Path(info["path"])
    stages = int(info.get("stages", 0))
    if stages and not 1 <= stage <= stages:
        raise ValueError(f"{name} has stages 1-{stages}")
    dest.mkdir(parents=True, exist_ok=True)
    copied = []

    def put(from_dir: Path) -> None:
        for path in sorted(from_dir.rglob("*")):
            if path.is_dir() or "__pycache__" in path.parts:
                continue
            rel = path.relative_to(from_dir)
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or from_dir.parent.name == "stages":
                shutil.copyfile(path, target)
                copied.append(str(rel))

    put(src / "candidate")
    for n in range(1, (stage if stages else 0) + 1):
        put(src / "stages" / str(n))
    return copied
