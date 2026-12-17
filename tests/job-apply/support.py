"""Shared paths and helpers for the test suite (stdlib unittest only)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "job-apply"
SCRIPTS = SKILL / "scripts"
FIXTURE = REPO / "tests" / "job-apply" / "fixtures" / "jordan"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

LUMEN_POSTING = (
    "Lumen Health - Backend Engineer\n"
    "Lumen helps rural clinics offer same-day telehealth appointments. We process 40,000 appointment "
    "requests a day with Python, PostgreSQL and Kafka, running on Kubernetes.\n"
)


def jobkit(*args: str, profile: Path | None = FIXTURE) -> subprocess.CompletedProcess:
    """Run the jobkit CLI the way an agent would."""
    command = [sys.executable, str(SCRIPTS / "jobkit.py")]
    if profile is not None:
        command += ["--profile", str(profile)]
    return subprocess.run(command + list(args), capture_output=True, text=True, timeout=60)
