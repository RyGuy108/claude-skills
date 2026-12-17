"""Where the user's private outreach state lives, and how to create, export and import it.

State is kept outside the skill folder, because a plugin install lives in a cache
that is replaced on every update. Order of lookup:

1. ``--home`` on the command line
2. the ``TECH_OUTREACH_HOME`` environment variable
3. ``~/.tech-outreach``
"""
from __future__ import annotations

import os
import shutil
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = SKILL_DIR / "assets" / "state-template"
PROFILE_FILE = "profile.md"
TARGETS_FILE = "targets.json"
WORKSPACE = "workspace"
EXPORT_MEMBERS = (PROFILE_FILE, TARGETS_FILE)


def resolve_home(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("TECH_OUTREACH_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".tech-outreach"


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
        "profile": (home / PROFILE_FILE).is_file(),
        "targets": (home / TARGETS_FILE).is_file(),
    }


def export_zip(home: Path, dest: Path) -> Path:
    """Write the profile and tracker (not the scratch workspace) to one zip."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in EXPORT_MEMBERS:
            path = home / name
            if path.is_file():
                zf.write(path, name)
    return dest


def import_zip(home: Path, src: Path, overwrite: bool = False) -> list[str]:
    """Restore a state zip. Only the known member names are read, so a crafted
    archive can't write anywhere else."""
    home.mkdir(parents=True, exist_ok=True)
    (home / WORKSPACE).mkdir(exist_ok=True)
    restored = []
    with zipfile.ZipFile(src) as zf:
        names = set(zf.namelist())
        for name in EXPORT_MEMBERS:
            if name not in names:
                continue
            dest = home / name
            if dest.exists() and not overwrite:
                raise FileExistsError(f"{dest} exists; pass --overwrite to replace it")
            dest.write_bytes(zf.read(name))
            restored.append(name)
    return restored
