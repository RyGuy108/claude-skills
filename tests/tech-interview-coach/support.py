"""Shared paths and helpers for the test suite (stdlib unittest only)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "tech-interview-coach"
SCRIPTS = SKILL / "scripts"
EXERCISES = SKILL / "assets" / "exercises"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def coach(*args: str, home: Path | None = None, stdin: str | None = None) -> subprocess.CompletedProcess:
    """Run the coach CLI the way the skill does."""
    command = [sys.executable, str(SCRIPTS / "coach.py")]
    if home is not None:
        command += ["--home", str(home)]
    return subprocess.run(command + list(args), input=stdin, capture_output=True, text=True, timeout=120)


def coach_json(*args: str, home: Path | None = None, stdin: str | None = None):
    proc = coach(*args, home=home, stdin=stdin)
    if proc.returncode != 0:
        raise AssertionError(f"coach {' '.join(args)} failed: {proc.stderr}")
    return json.loads(proc.stdout)


def run_unittests(folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "." if not (folder / "tests").is_dir() else "tests", "-t", "."],
                          cwd=folder, capture_output=True, text=True, timeout=120)
