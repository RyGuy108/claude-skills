#!/usr/bin/env python3
"""tech-outreach helper CLI. Standard library only; every command prints JSON.

  outreach.py state init|status|export|import
  outreach.py track add|set|list|due|export
  outreach.py jd parse --file POST.txt [--skills "python,c++"]
  outreach.py issues rank --issues issues.json [--pulls pulls.json]
  outreach.py diff check --file change.diff
  outreach.py note check --channel linkedin (--file NOTE | --text TEXT)
  outreach.py scaffold NAME --dest DIR --description TEXT --author NAME
  outreach.py package [--out PATH]
"""
from __future__ import annotations

import argparse
import errno
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import diffcheck  # noqa: E402
import issues  # noqa: E402
import jd  # noqa: E402
import notes  # noqa: E402
import scaffold  # noqa: E402
import state_store  # noqa: E402
import tracker  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = SKILL_DIR.parents[1]


def out(obj) -> None:
    json.dump(obj, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def fail(msg: str, code: int = 2) -> int:
    out({"ok": False, "error": msg})
    return code


def today_of(args) -> date:
    value = getattr(args, "today", None)
    return date.fromisoformat(value) if value else date.today()


def read_input(args) -> str:
    if getattr(args, "text", None) is not None:
        return args.text
    if getattr(args, "file", None) and args.file != "-":
        return Path(args.file).read_text()
    return sys.stdin.read()


# ----- state -----

def cmd_state(args) -> int:
    home = state_store.resolve_home(args.home)
    if args.action == "init":
        out({"home": str(home), "created": state_store.init(home)})
    elif args.action == "status":
        out(state_store.status(home))
    elif args.action == "export":
        if not args.file:
            return fail("--file is required")
        out({"exported": str(state_store.export_zip(home, Path(args.file)))})
    elif args.action == "import":
        if not args.file:
            return fail("--file is required")
        try:
            out({"restored": state_store.import_zip(home, Path(args.file), args.overwrite)})
        except FileExistsError as e:
            return fail(str(e))
    return 0


# ----- track -----

def cmd_track(args) -> int:
    home = state_store.resolve_home(args.home)
    path = home / state_store.TARGETS_FILE
    today = today_of(args)
    try:
        data = tracker.load(path)
        if args.action == "add":
            rec = tracker.add(data, args.company, today, role=args.role or "", source=args.source,
                              url=args.url or "", notes=args.notes or "")
            tracker.save(path, data)
            out(rec)
        elif args.action == "set":
            on = date.fromisoformat(args.date) if args.date else None
            rec = tracker.update(data, args.id, today, stage=args.stage, on=on, followed_up=args.followed_up,
                                 repo=args.repo, pr=args.pr, contact=args.contact, channel=args.channel,
                                 url=args.url, notes=args.notes)
            tracker.save(path, data)
            out(rec)
        elif args.action == "list":
            out({"targets": tracker.listing(data, args.stage)})
        elif args.action == "due":
            out({"today": today.isoformat(), "due": tracker.due(data, today)})
        elif args.action == "export":
            if not args.csv:
                return fail("--csv is required")
            out({"rows": tracker.export_csv(data, Path(args.csv)), "csv": args.csv})
    except tracker.TrackerError as e:
        return fail(str(e))
    return 0


# ----- jd / issues / diff / note -----

def cmd_jd(args) -> int:
    skills = [s for s in args.skills.split(",")] if args.skills is not None else None
    out(jd.parse(read_input(args), skills))
    return 0


def cmd_issues(args) -> int:
    issue_list = json.loads(Path(args.issues).read_text())
    pulls = json.loads(Path(args.pulls).read_text()) if args.pulls else []
    if not isinstance(issue_list, list) or not isinstance(pulls, list):
        return fail("expected JSON arrays as returned by the GitHub REST API")
    out(issues.rank(issue_list, pulls, today_of(args), args.max_age_days, args.limit))
    return 0


def cmd_diff(args) -> int:
    result = diffcheck.check(read_input(args), args.max_lines, args.max_files)
    out(result)
    return 0 if result["ok"] else 1


def cmd_note(args) -> int:
    try:
        result = notes.check(read_input(args), args.channel, args.private_repo, args.subject, args.allow_dashes)
    except ValueError as e:
        return fail(str(e))
    out(result)
    return 0 if result["ok"] else 1


# ----- scaffold / package -----

def cmd_scaffold(args) -> int:
    try:
        written = scaffold.scaffold(args.name, Path(args.dest), args.description, args.author)
    except (ValueError, FileExistsError) as e:
        return fail(str(e))
    out({"dest": args.dest, "package": scaffold.package_name(args.name), "files": written})
    return 0


def build_package(dest: Path) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SKILL_DIR.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            zf.write(path, f"tech-outreach/{path.relative_to(SKILL_DIR).as_posix()}")
            count += 1
    return count


def cmd_package(args) -> int:
    dest = Path(args.out) if args.out else REPO_DIR / "dist" / "tech-outreach.zip"
    out({"zip": str(dest), "files": build_package(dest)})
    return 0


# ----- parser -----

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="outreach.py", description=__doc__.splitlines()[0])
    p.add_argument("--home", help="state folder (default $TECH_OUTREACH_HOME or ~/.tech-outreach)")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("state", help="create, inspect, export or import the private state folder")
    s.add_argument("action", choices=["init", "status", "export", "import"])
    s.add_argument("--file")
    s.add_argument("--overwrite", action="store_true")
    s.set_defaults(func=cmd_state)

    t = sub.add_parser("track", help="the target tracker")
    t.add_argument("action", choices=["add", "set", "list", "due", "export"])
    t.add_argument("id", nargs="?", help="target id (for set)")
    t.add_argument("--company")
    t.add_argument("--role")
    t.add_argument("--source", default="company", choices=tracker.SOURCES)
    t.add_argument("--url")
    t.add_argument("--stage", choices=tracker.STAGES)
    t.add_argument("--repo")
    t.add_argument("--pr")
    t.add_argument("--contact")
    t.add_argument("--channel")
    t.add_argument("--date", help="YYYY-MM-DD the note was sent (default today)")
    t.add_argument("--followed-up", action="store_true")
    t.add_argument("--notes")
    t.add_argument("--csv")
    t.add_argument("--today", help="YYYY-MM-DD, for testing")
    t.set_defaults(func=cmd_track)

    j = sub.add_parser("jd", help="parse a job description")
    j.add_argument("action", choices=["parse"])
    j.add_argument("--file", help="post text (default stdin)")
    j.add_argument("--text")
    j.add_argument("--skills", help="comma-separated skills from the profile, to show matches and gaps")
    j.set_defaults(func=cmd_jd)

    i = sub.add_parser("issues", help="rank open issues for a first contribution")
    i.add_argument("action", choices=["rank"])
    i.add_argument("--issues", required=True)
    i.add_argument("--pulls")
    i.add_argument("--max-age-days", type=int, default=120)
    i.add_argument("--limit", type=int, default=15)
    i.add_argument("--today")
    i.set_defaults(func=cmd_issues)

    d = sub.add_parser("diff", help="check an upstream diff before it becomes a pull request")
    d.add_argument("action", choices=["check"])
    d.add_argument("--file", help="unified diff (default stdin)")
    d.add_argument("--max-lines", type=int, default=150)
    d.add_argument("--max-files", type=int, default=5)
    d.set_defaults(func=cmd_diff)

    n = sub.add_parser("note", help="check a draft note")
    n.add_argument("action", choices=["check"])
    n.add_argument("--channel", default="linkedin", help=", ".join(sorted(notes.CHANNELS)))
    n.add_argument("--file")
    n.add_argument("--text")
    n.add_argument("--subject", help="email subject line")
    n.add_argument("--private-repo", action="append", default=[], help="OWNER/REPO still private (repeatable)")
    n.add_argument("--allow-dashes", action="store_true")
    n.set_defaults(func=cmd_note)

    c = sub.add_parser("scaffold", help="start a new project repo from the template")
    c.add_argument("name")
    c.add_argument("--dest", required=True)
    c.add_argument("--description", required=True)
    c.add_argument("--author", required=True)
    c.set_defaults(func=cmd_scaffold)

    k = sub.add_parser("package", help="zip the skill for uploading to claude.ai or ChatGPT (no saved state)")
    k.add_argument("--out")
    k.set_defaults(func=cmd_package)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "track":
        if args.action == "add" and not args.company:
            return fail("--company is required")
        if args.action == "set" and not args.id:
            return fail("give the target id: track set ID ...")
    try:
        return args.func(args)
    except OSError as e:
        if e.errno in (errno.EACCES, errno.EPERM, errno.EROFS):
            return fail(f"can't write {e.filename}: {e.strerror}. In a sandbox that only "
                        "writes the working folder (Codex), put --home .tech-outreach before "
                        "the subcommand or set TECH_OUTREACH_HOME.")
        raise


if __name__ == "__main__":
    raise SystemExit(main())
