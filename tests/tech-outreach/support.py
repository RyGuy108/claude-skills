"""Shared paths and helpers for the test suite (stdlib unittest only)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "tech-outreach"
SCRIPTS = SKILL / "scripts"
CLI = SCRIPTS / "outreach.py"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def run(*args: str, home: Path | None = None, stdin: str | None = None) -> subprocess.CompletedProcess:
    """Run the CLI the way the skill does."""
    command = [sys.executable, str(CLI)]
    if home is not None:
        command += ["--home", str(home)]
    return subprocess.run(command + list(args), input=stdin, capture_output=True, text=True, timeout=120)


def run_json(*args: str, home: Path | None = None, stdin: str | None = None, ok_codes=(0,)):
    proc = run(*args, home=home, stdin=stdin)
    if proc.returncode not in ok_codes:
        raise AssertionError(f"outreach {' '.join(args)} exited {proc.returncode}: {proc.stdout}{proc.stderr}")
    return json.loads(proc.stdout)
