"""Where the candidate's private state lives, and how to create, export and import it.

State is kept outside the skill folder, because a plugin install lives in a cache
that is replaced on every update. Order of lookup:

1. ``--home`` on the command line
2. the ``TECH_INTERVIEW_HOME`` environment variable
3. ``~/.tech-interview-coach``
"""
from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = SKILL_DIR / "assets" / "state-template"
STATE_FILE = "coach_state.md"
REVIEW_FILE = "review.json"
WORKSPACE = "workspace"
EXPORT_MEMBERS = (STATE_FILE, REVIEW_FILE)


def resolve_home(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("TECH_INTERVIEW_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".tech-interview-coach"


def init(home: Path) -> list[str]:
    """Create the state folder from the template. Never overwrites existing files."""
    home.mkdir(parents=True, exist_ok=True)
    (home / WORKSPACE).mkdir(exist_ok=True)
    created = []
    for src in sorted(TEMPLATE_DIR.iterdir()):
        dest = home / src.name
        if not dest.exists():
            shutil.copyfile(src, dest)
            created.append(src.name)
    return created


def status(home: Path) -> dict:
    return {
        "home": str(home),
        "exists": home.is_dir(),
        "state_file": (home / STATE_FILE).is_file(),
        "review_file": (home / REVIEW_FILE).is_file(),
    }


def export_zip(home: Path, dest: Path) -> Path:
    """Write the state (not the scratch workspace) to one zip the candidate can keep."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in EXPORT_MEMBERS:
            path = home / name
            if path.is_file():
                zf.write(path, name)
    return dest


def import_zip(home: Path, src: Path, overwrite: bool = False) -> list[str]:
    """Restore state from an export. Only the known state files are read from the zip."""
    home.mkdir(parents=True, exist_ok=True)
    restored = []
    with zipfile.ZipFile(src) as zf:
        names = set(zf.namelist())
        for name in EXPORT_MEMBERS:
            if name not in names:
                continue
            dest = home / name
            if dest.exists() and not overwrite:
                raise FileExistsError(f"{dest} exists; pass --overwrite to replace it")
            data = zf.read(name)
            if len(data) > 5_000_000:
                raise ValueError(f"{name} in the export is too large")
            dest.write_bytes(data)
            restored.append(name)
    return restored
