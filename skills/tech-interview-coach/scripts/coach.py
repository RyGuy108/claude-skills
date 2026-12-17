#!/usr/bin/env python3
"""tech-interview-coach CLI. Standard library only (Python 3.11+).

  coach.py state init|status|export|import
  coach.py review add|grade|due|list|summary
  coach.py math new|score
  coach.py check cases|stress|scale
  coach.py research filter
  coach.py exercise list|copy
  coach.py package [--out PATH]
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import code_check  # noqa: E402
import exercises  # noqa: E402
import mental_math  # noqa: E402
import research_filter  # noqa: E402
import review_queue  # noqa: E402
import state_store  # noqa: E402


def out(obj) -> None:
    if isinstance(obj, str):
        print(obj)
    else:
        print(json.dumps(obj, indent=2, default=str))


def today_of(args) -> date:
    return date.fromisoformat(args.today) if getattr(args, "today", None) else date.today()


# ----- state -----

def cmd_state(args) -> int:
    home = state_store.resolve_home(args.home)
    if args.action == "init":
        created = state_store.init(home)
        out({"home": str(home), "created": created})
    elif args.action == "status":
        out(state_store.status(home))
    elif args.action == "export":
        dest = Path(args.file or Path.cwd() / "tech-interview-coach-state.zip")
        out({"exported": str(state_store.export_zip(home, dest))})
    elif args.action == "import":
        if not args.file:
            print("import needs --file", file=sys.stderr)
            return 2
        out({"restored": state_store.import_zip(home, Path(args.file), args.overwrite), "home": str(home)})
    return 0


# ----- review -----

def cmd_review(args) -> int:
    home = state_store.resolve_home(args.home)
    queue = review_queue.Queue(home / state_store.REVIEW_FILE)
    today = today_of(args)
    if args.action == "add":
        card = queue.add(args.title, args.kind or "other", today, args.source or "", args.note or "",
                         [t for t in (args.tags or "").split(",") if t])
        queue.save()
        out({"id": card.id, "box": card.box, "due": card.due})
    elif args.action == "grade":
        card = queue.grade(args.id, args.grade, today, args.note or "")
        queue.save()
        out({"id": card.id, "box": card.box, "due": None if card.retired else card.due, "retired": card.retired})
    elif args.action == "due":
        out([{"id": c.id, "title": c.title, "kind": c.kind, "box": c.box, "due": c.due, "note": c.note,
              "source": c.source} for c in queue.due(today, args.kind, args.limit)])
    elif args.action == "list":
        out([{"id": c.id, "title": c.title, "kind": c.kind, "box": c.box, "due": c.due, "retired": c.retired}
             for c in queue.cards.values()])
    elif args.action == "summary":
        out(queue.summary(today))
    return 0


# ----- mental math -----

def cmd_math(args) -> int:
    home = state_store.resolve_home(args.home)
    session_path = home / state_store.WORKSPACE / "math-session.json"
    if args.action == "new":
        types = tuple(args.types.split(",")) if args.types else mental_math.TYPES
        bad = [t for t in types if t not in mental_math.TYPES]
        if bad:
            print(f"unknown types: {bad}; choose from {mental_math.TYPES}", file=sys.stderr)
            return 2
        session = mental_math.generate(args.count, args.minutes, args.seed, types, args.negative)
        mental_math.save_session(session, session_path)
        out(f"{args.count} questions, {args.minutes:g} minutes. Timer started.\n\n"
            + mental_math.questions_only(session))
    else:
        if not session_path.is_file():
            print("no math session; run `math new` first", file=sys.stderr)
            return 1
        session = json.loads(session_path.read_text())
        answers = Path(args.answers).read_text() if args.answers else sys.stdin.read()
        out(mental_math.score(session, answers))
    return 0


# ----- code checks -----

def cmd_check(args) -> int:
    if args.action == "cases":
        tests = code_check.load_tests(Path(args.tests))
        if args.cmd:
            result = code_check.run_cmd_cases(shlex.split(args.cmd), tests, args.timeout)
        else:
            if not args.solution:
                print("cases needs --solution (Python) or --cmd", file=sys.stderr)
                return 2
            result = code_check.run_cases(Path(args.solution), tests, args.timeout)
    elif args.action == "stress":
        result = code_check.stress(Path(args.solution), Path(args.reference), Path(args.generator),
                                   args.function, args.cls, args.trials, args.seed, args.compare, args.timeout)
    else:
        sizes = [int(s) for s in args.sizes.split(",")] if args.sizes else None
        result = code_check.scale(Path(args.solution), Path(args.generator), args.function, args.cls,
                                  sizes, args.seed, args.timeout)
    out(result)
    return 0


# ----- research -----

def cmd_research(args) -> int:
    data = research_filter.load(args.file)
    result = research_filter.apply_rules(data, today_of(args), args.max_age_days, args.source_max_age_days,
                                         args.min_recent)
    out(research_filter.to_markdown(result) if args.markdown else result)
    return 0


# ----- package -----

SKILL_DIR = Path(__file__).resolve().parents[1]
PACKAGE_NAME = "tech-interview-coach"


def build_package(out: Path) -> int:
    """Zip the skill folder (no saved state, no caches) as tech-interview-coach/... for upload."""
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(SKILL_DIR.rglob("*")):
            rel = path.relative_to(SKILL_DIR)
            if path.is_dir() or "__pycache__" in rel.parts or path.suffix == ".pyc" or path.name == ".DS_Store":
                continue
            archive.write(path, f"{PACKAGE_NAME}/{rel.as_posix()}")
            count += 1
    return count


def cmd_package(args) -> int:
    default = SKILL_DIR.parents[1] / "dist" if (SKILL_DIR.parents[1] / ".claude-plugin").is_dir() else Path.cwd()
    dest = Path(args.out).expanduser() if args.out else default / f"{PACKAGE_NAME}.zip"
    count = build_package(dest)
    out({"zip": str(dest), "files": count})
    return 0


# ----- exercises -----

def cmd_exercise(args) -> int:
    if args.action == "list":
        out([{k: v for k, v in item.items() if k != "path"} for item in exercises.catalog()])
        return 0
    home = state_store.resolve_home(args.home)
    dest = Path(args.to) if args.to else home / state_store.WORKSPACE / args.name
    copied = exercises.copy(args.name, dest, args.stage)
    out({"workspace": str(dest), "copied": copied})
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="coach.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--home", help="state folder (default: $TECH_INTERVIEW_HOME or ~/.tech-interview-coach)")
    sub = p.add_subparsers(dest="group", required=True)

    s = sub.add_parser("state", help="create, inspect, export or import the private state folder")
    s.add_argument("action", choices=["init", "status", "export", "import"])
    s.add_argument("--file")
    s.add_argument("--overwrite", action="store_true")
    s.set_defaults(func=cmd_state)

    r = sub.add_parser("review", help="spaced review of weak spots")
    r.add_argument("action", choices=["add", "grade", "due", "list", "summary"])
    r.add_argument("--title")
    r.add_argument("--kind", choices=review_queue.KINDS, help="card kind (add: default other; due: filter)")
    r.add_argument("--source")
    r.add_argument("--note")
    r.add_argument("--tags")
    r.add_argument("--id")
    r.add_argument("--grade", choices=review_queue.GRADES)
    r.add_argument("--limit", type=int)
    r.add_argument("--today", help="YYYY-MM-DD (default: today)")
    r.set_defaults(func=cmd_review)

    m = sub.add_parser("math", help="timed mental-math sets")
    m.add_argument("action", choices=["new", "score"])
    m.add_argument("--count", type=int, default=80)
    m.add_argument("--minutes", type=float, default=8)
    m.add_argument("--seed", type=int)
    m.add_argument("--types", help=f"comma list from {','.join(mental_math.TYPES)}")
    m.add_argument("--negative", type=float, default=0.0, help="points lost per wrong answer")
    m.add_argument("--answers", help="file with answers (default: stdin)")
    m.set_defaults(func=cmd_math)

    c = sub.add_parser("check", help="run code against tests, a reference, or growing inputs")
    c.add_argument("action", choices=["cases", "stress", "scale"])
    c.add_argument("--solution")
    c.add_argument("--tests")
    c.add_argument("--cmd", help='command for a non-Python solution, in quotes (reads stdin), e.g. "java -cp workspace Main"')
    c.add_argument("--reference")
    c.add_argument("--generator")
    c.add_argument("--function")
    c.add_argument("--class", dest="cls")
    c.add_argument("--trials", type=int, default=300)
    c.add_argument("--seed", type=int, default=0)
    c.add_argument("--compare", default="exact", choices=["exact", "unordered", "unordered_deep", "float", "any_of"])
    c.add_argument("--sizes", help="comma list of n for scale")
    c.add_argument("--timeout", type=float, default=20)
    c.set_defaults(func=cmd_check)

    q = sub.add_parser("research", help="apply freshness rules to a company lookup")
    q.add_argument("action", choices=["filter"])
    q.add_argument("--file", required=True)
    q.add_argument("--today")
    q.add_argument("--max-age-days", type=int, default=research_filter.REPORT_MAX_AGE)
    q.add_argument("--source-max-age-days", type=int, default=research_filter.SOURCE_MAX_AGE)
    q.add_argument("--min-recent", type=int, default=research_filter.MIN_RECENT)
    q.add_argument("--markdown", action="store_true")
    q.set_defaults(func=cmd_research)

    e = sub.add_parser("exercise", help="bundled debugging and practical-coding exercises")
    e.add_argument("action", choices=["list", "copy"])
    e.add_argument("name", nargs="?")
    e.add_argument("--to")
    e.add_argument("--stage", type=int, default=1)
    e.set_defaults(func=cmd_exercise)

    k = sub.add_parser("package", help="zip the skill for uploading to ChatGPT or claude.ai (no saved state)")
    k.add_argument("--out", help="zip path (default: <repo>/dist/tech-interview-coach.zip)")
    k.set_defaults(func=cmd_package)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.group == "review" and args.action == "add" and not args.title:
        print("review add needs --title", file=sys.stderr)
        return 2
    if args.group == "review" and args.action == "grade" and not (args.id and args.grade):
        print("review grade needs --id and --grade", file=sys.stderr)
        return 2
    if args.group == "exercise" and args.action == "copy" and not args.name:
        print("exercise copy needs a name", file=sys.stderr)
        return 2
    try:
        return args.func(args)
    except (KeyError, ValueError, FileExistsError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
