"""Start a new mini project from the bundled template: package, CLI, tests, CI, README, license."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "project-template"
RENAMES = {"gitignore.tmpl": ".gitignore"}
NAME_RX = re.compile(r"^[a-z][a-z0-9-]{1,48}[a-z0-9]$")


def package_name(name: str) -> str:
    return name.replace("-", "")


def scaffold(name: str, dest: Path, description: str, author: str, year: int | None = None) -> list[str]:
    if not NAME_RX.match(name):
        raise ValueError("name must be 3 to 50 lowercase letters, digits or hyphens, starting with a letter")
    if not description.strip() or "\n" in description:
        raise ValueError("description must be one line")
    if not author.strip():
        raise ValueError("author is required")
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"{dest} exists and is not empty")
    values = {
        "{{name}}": name,
        "{{package}}": package_name(name),
        "{{description}}": description.strip().replace('"', "'"),
        "{{author}}": author.strip().replace('"', "'"),
        "{{year}}": str(year or date.today().year),
    }
    written = []
    for src in sorted(TEMPLATE.rglob("*")):
        if not src.is_file() or "__pycache__" in src.parts:
            continue
        rel = src.relative_to(TEMPLATE)
        parts = [values["{{package}}"] if p == "__package__" else RENAMES.get(p, p) for p in rel.parts]
        out = dest.joinpath(*parts)
        out.parent.mkdir(parents=True, exist_ok=True)
        text = src.read_text()
        for key, val in values.items():
            text = text.replace(key, val)
        out.write_text(text)
        written.append("/".join(parts))
    return written
