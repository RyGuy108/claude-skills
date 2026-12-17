"""Size and hygiene check on a unified diff meant for someone else's repo.

A pull request from an outsider should be small, focused and in the project's
style. This flags the things that make a change look careless or machine-made.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

LOCKFILES = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock",
             "Cargo.lock", "go.sum", "Gemfile.lock", "composer.lock", "Pipfile.lock")
MANIFESTS = ("package.json", "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg",
             "Cargo.toml", "go.mod", "Gemfile", "pom.xml", "build.gradle", "build.gradle.kts")
GENERATED_DIRS = ("dist/", "build/", "node_modules/", "vendor/", "__pycache__/", ".next/", "target/")
DEBUG = re.compile(r"\bconsole\.log\(|\bprint\(|\bbreakpoint\(\)|\bpdb\.set_trace\(|\bdebugger;|\bdbg!\(|\bfmt\.Println\(|\bTODO\b|\bFIXME\b|\bXXX\b")
NARRATION = re.compile(r"^\s*(?:#|//|/\*|\*)\s*(?:this (?:function|method|class|code)|added|we now|now we|here we|the following|updated|changed)\b", re.I)
TEST_PATH = re.compile(r"(^|/)(tests?|spec|__tests__)(/|$)|(^|/)test_[^/]+$|_test\.\w+$|\.test\.\w+$|\.spec\.\w+$|Test\w*\.\w+$")


def parse(diff: str) -> list[dict]:
    files: list[dict] = []
    cur = None
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.+?) b/(.+)$", line)
            cur = {"path": m.group(2) if m else line[11:], "added": [], "removed": [], "binary": False, "new": False, "deleted": False}
            files.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("new file mode"):
            cur["new"] = True
        elif line.startswith("deleted file mode"):
            cur["deleted"] = True
        elif line.startswith("Binary files"):
            cur["binary"] = True
        elif line.startswith("+++ ") or line.startswith("--- "):
            continue
        elif line.startswith("+"):
            cur["added"].append(line[1:])
        elif line.startswith("-"):
            cur["removed"].append(line[1:])
    return files


def check(diff: str, max_lines: int = 150, max_files: int = 5) -> dict:
    files = parse(diff)
    errors: list[str] = []
    warnings: list[str] = []
    added = sum(len(f["added"]) for f in files)
    removed = sum(len(f["removed"]) for f in files)
    per_file = []
    test_touched = False
    for f in files:
        path = f["path"]
        name = PurePosixPath(path).name
        per_file.append({"path": path, "added": len(f["added"]), "removed": len(f["removed"])})
        if TEST_PATH.search(path):
            test_touched = True
        if name in LOCKFILES:
            warnings.append(f"{path}: lockfile changed; leave it out unless the change needs a new dependency")
        if name in MANIFESTS and f["added"]:
            warnings.append(f"{path}: dependency or build manifest changed; say why in the description")
        if any(path.startswith(d) or f"/{d}" in path for d in GENERATED_DIRS):
            errors.append(f"{path}: generated or vendored file in the diff")
        if f["binary"]:
            warnings.append(f"{path}: binary file")
        stripped_removed = {r.strip() for r in f["removed"]}
        ws_only = [a for a in f["added"] if a.strip() and a.strip() in stripped_removed and a not in f["removed"]]
        if ws_only:
            warnings.append(f"{path}: {len(ws_only)} line(s) changed only in whitespace; revert formatting-only edits")
        trailing = [a for a in f["added"] if a != a.rstrip()]
        if trailing:
            warnings.append(f"{path}: {len(trailing)} added line(s) with trailing whitespace")
        debug = [a.strip() for a in f["added"] if DEBUG.search(a) and not TEST_PATH.search(path)]
        if debug:
            warnings.append(f"{path}: possible debug leftover or TODO: {debug[0][:80]!r}")
        narr = [a.strip() for a in f["added"] if NARRATION.search(a)]
        if narr:
            warnings.append(f"{path}: comment narrates the change ({narr[0][:60]!r}); comments should explain the code, not the edit")
    total = added + removed
    if not files:
        errors.append("no files in the diff")
    if total > max_lines:
        errors.append(f"{total} changed lines, over the {max_lines}-line budget for a first outside pull request")
    if len(files) > max_files:
        errors.append(f"{len(files)} files changed, over the budget of {max_files}")
    code_files = [f for f in files if not TEST_PATH.search(f["path"]) and not f["path"].lower().endswith((".md", ".rst", ".txt"))]
    if code_files and not test_touched:
        warnings.append("code changed but no test file changed; add or update a test the way the project does")
    return {
        "ok": not errors,
        "files": len(files),
        "added": added,
        "removed": removed,
        "changed": total,
        "tests_touched": test_touched,
        "per_file": per_file,
        "errors": errors,
        "warnings": warnings,
    }
