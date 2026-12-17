#!/usr/bin/env python3
"""Check every skills/*/SKILL.md against the Agent Skills spec (agentskills.io/specification).

Standard library only, so it runs anywhere Python 3.8+ does:
    python3 scripts/validate_skills.py
"""
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ALLOWED = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
CLAUDE_ONLY = re.compile(r"\$\{?CLAUDE_|\.claude/skills|mcp__")


def frontmatter(text):
    if not text.startswith("---\n"):
        return None, "SKILL.md must start with a '---' frontmatter line"
    end = text.find("\n---", 4)
    if end == -1:
        return None, "frontmatter has no closing '---' line"
    fields, key = {}, None
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t":
            if key is None:
                return None, f"indented line with no key: {line!r}"
            fields[key] = (fields[key] + "\n" + line).strip()
            continue
        if ":" not in line:
            return None, f"not a 'key: value' line: {line!r}"
        key, _, value = line.partition(":")
        key = key.strip()
        fields[key] = value.strip().strip('"').strip("'")
    return fields, text[end + 4:]


def check(skill_dir):
    errors, warnings = [], []
    md = skill_dir / "SKILL.md"
    if not md.is_file():
        return [f"{skill_dir}: no SKILL.md"], []
    fields, body = frontmatter(md.read_text(encoding="utf-8"))
    if fields is None:
        return [f"{md}: {body}"], []
    name = fields.get("name", "")
    desc = fields.get("description", "")
    if not name:
        errors.append("name is missing")
    elif len(name) > 64 or not NAME_RE.match(name):
        errors.append(f"name {name!r} must be 1-64 lowercase letters, digits and single hyphens")
    elif name != skill_dir.name:
        errors.append(f"name {name!r} must match its folder {skill_dir.name!r}")
    if not desc:
        errors.append("description is missing")
    elif len(desc) > 1024:
        errors.append(f"description is {len(desc)} characters; the limit is 1024")
    if "compatibility" in fields and not 1 <= len(fields["compatibility"]) <= 500:
        errors.append("compatibility must be 1-500 characters")
    for k in fields:
        if k not in ALLOWED:
            warnings.append(f"frontmatter field {k!r} is not in the spec; other agents may ignore it")
    lines = body.count("\n")
    if lines > 500:
        warnings.append(f"SKILL.md body is {lines} lines; the spec suggests under 500")
    for f in skill_dir.rglob("*"):
        if f.is_file() and f.suffix in {".md", ".py", ".sh", ".json"}:
            for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                if CLAUDE_ONLY.search(line):
                    errors.append(f"{f.relative_to(skill_dir)}:{i} uses a Claude-only path or tool name")
    return [f"{skill_dir.name}: {e}" for e in errors], [f"{skill_dir.name}: {w}" for w in warnings]


def main():
    root = Path(__file__).resolve().parent.parent / "skills"
    dirs = sorted(p for p in root.iterdir() if p.is_dir())
    errors, warnings = [], []
    for d in dirs:
        e, w = check(d)
        errors += e
        warnings += w
    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("error:", e)
    print(f"{len(dirs)} skills checked, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
