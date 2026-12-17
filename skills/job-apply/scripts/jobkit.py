#!/usr/bin/env python3
"""jobkit: the deterministic half of the job-apply skill.

  profile init|check|sources   set up and inspect the private profile
  profile export|import        save the profile to a zip, or load one (chat has no disk)
  posts filter FILE            keep only postings verifiably from the past 7 days
  log check|upsert|list        the applications log (never apply twice)
  tracker ...                  the log as a spreadsheet: export, sync with a Google Sheet, follow-ups
  trace DRAFT                  no-fabrication check for answers and letters
  resume build PLAN            tailored one-page resume as PDF + DOCX
  package                      zip the skill (optionally with the profile) for upload

Python 3.11+, standard library only. Run with --help on any command.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_log import BLOCKING, MATCH_KINDS, STATUSES, AppLog  # noqa: E402
from claim_trace import trace  # noqa: E402
from doc_render import LayoutError, layout, render_docx, render_pdf  # noqa: E402
from posting_dates import WINDOW_DAYS, classify, describe, parse_posted  # noqa: E402
from profile_store import SKILL_DIR, TEMPLATE_DIR, Profile, ProfileError, default_profile_dir, find_profile_dir  # noqa: E402
from resume_build import PlanError, build_blocks  # noqa: E402
import tracker  # noqa: E402

PACKAGE_SKIP_DIRS = {"evals", "__pycache__", "profile"}
PROFILE_BUNDLE = ("profile.toml", "answers.toml", "hooks.md", "applications.csv", "tracker.toml")


def load_profile(args) -> Profile:
    return Profile.load(find_profile_dir(args.profile))


def log_path(args) -> Path:
    return find_profile_dir(args.profile) / "applications.csv"


# profile ---------------------------------------------------------------

def cmd_profile_init(args) -> int:
    dest = Path(args.dest).expanduser() if args.dest else (Path(args.profile).expanduser() if args.profile else default_profile_dir())
    if (dest / "profile.toml").exists():
        print(f"{dest}/profile.toml already exists; not overwriting it.")
        return 1
    shutil.copytree(TEMPLATE_DIR, dest, dirs_exist_ok=True)
    print(f"Created {dest} from the template. Fill it in (or run the intake workflow), then `profile check`.")
    return 0


def cmd_profile_check(args) -> int:
    profile = load_profile(args)
    errors, warnings, notes = profile.check()
    print(f"profile: {profile.root}")
    for label, items in (("ERROR", errors), ("WARN", warnings), ("note", notes)):
        for item in items:
            print(f"  {label}: {item}")
    print("OK" if not errors else f"{len(errors)} error(s): fix these before filling applications")
    return 1 if errors else 0


def cmd_profile_sources(args) -> int:
    profile = load_profile(args)
    needle = (args.grep or "").lower()
    for source_id, source in profile.sources.items():
        if needle and needle not in source_id.lower() and needle not in source.text.lower():
            continue
        text = " ".join(source.text.split())
        print(f"{source_id}{' [draft]' if source.draft else ''}: {text[:160]}{'...' if len(text) > 160 else ''}")
    return 0


def _profile_files(profile_dir: Path) -> list[Path]:
    files = [profile_dir / n for n in PROFILE_BUNDLE] + sorted((profile_dir / "resumes").glob("*"))
    return [p for p in files if p.is_file() and not p.name.startswith(".")]


def cmd_profile_export(args) -> int:
    profile_dir = find_profile_dir(args.profile)
    Profile.load(profile_dir)  # refuse to export a profile that doesn't parse
    out = Path(args.out).expanduser() if args.out else profile_dir / "dist" / "job-apply-profile.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    files = _profile_files(profile_dir)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, f"profile/{path.relative_to(profile_dir).as_posix()}")
    print(f"wrote {out} ({len(files)} files). It holds your private profile: keep it, and share it with no one.")
    return 0


def _import_target(name: str) -> str | None:
    """Map an archive or folder path to where it belongs in a profile, or None.
    Only known file names are taken, by their last path parts, so nothing in a
    zip can write outside the profile."""
    parts = [p for p in name.replace("\\", "/").split("/") if p and p != "."]
    if not parts or ".." in parts or parts[-1].startswith("."):
        return None
    if parts[-1] in PROFILE_BUNDLE:
        return parts[-1]
    if len(parts) >= 2 and parts[-2] == "resumes":
        return f"resumes/{parts[-1]}"
    return None


def cmd_profile_import(args) -> int:
    dest = Path(args.dest).expanduser() if args.dest else default_profile_dir()
    if (dest / "profile.toml").exists() and not args.force:
        print(f"{dest}/profile.toml already exists; pass --force to replace it.")
        return 1
    items: list[tuple[str, bytes]] = []
    for source in (Path(s).expanduser() for s in args.sources):
        if source.is_dir():
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    items.append((path.relative_to(source).as_posix(), path.read_bytes()))
        elif zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as archive:
                items += [(i.filename, archive.read(i)) for i in archive.infolist() if not i.is_dir()]
        elif source.is_file():
            items.append((source.name, source.read_bytes()))
        else:
            raise FileNotFoundError(f"{source} not found")
    written = []
    for name, data in items:
        target = _import_target(name)
        if target is None:
            continue
        (dest / target).parent.mkdir(parents=True, exist_ok=True)
        (dest / target).write_bytes(data)
        written.append(target)
    if "profile.toml" not in written:
        raise ProfileError("no profile.toml found in what was given; nothing usable to import")
    Profile.load(dest)
    print(f"imported {len(written)} files into {dest}: {', '.join(sorted(written))}")
    return 0


# posts -----------------------------------------------------------------

def cmd_posts_filter(args) -> int:
    raw = json.loads(Path(args.file).read_text(encoding="utf-8") if args.file != "-" else sys.stdin.read())
    postings = raw.get("postings", raw) if isinstance(raw, dict) else raw
    today = date.fromisoformat(args.today) if args.today else date.today()
    try:
        log = AppLog(log_path(args))
    except ProfileError:
        log = None
        print("note: no profile found, so the applications log was not checked", file=sys.stderr)

    results = []
    for post in postings:
        age = parse_posted(post.get("posted"), today)
        status, reason = classify(age, args.days)
        role = post.get("role") or post.get("title", "")
        matches = log.matches(post.get("url", ""), post.get("company", ""), role, post.get("job_id", "")) if log else []
        notes = [f"{kind}: logged {row['status']} {row['date_applied'] or row['posted_date']}".strip()
                 for kind, row in matches]
        if status == "recent" and any(kind in BLOCKING for kind, _ in matches):
            status, reason = "in-log", "; ".join(notes)
        elif notes:
            reason = "; ".join([reason, *notes])
        results.append({**post, "role": role, "status": status, "age": describe(age),
                        "posted_date": age.posted.isoformat() if age.posted else "", "reason": reason})

    order = {"recent": 0, "in-log": 1, "unverified": 2, "stale": 3}
    results.sort(key=lambda r: order[r["status"]])
    print(f"today {today.isoformat()}, window {args.days} days")
    for r in results:
        source = f" [{r['date_source']}]" if r.get("date_source") else ""
        print(f"{r['status'].upper():10} {r['age']:>7}  {r.get('company', '')} | {r['role']} | {r.get('url', '')}"
              f"{source}\n{'':19}{r['reason']}")
    counts = {k: sum(r["status"] == k for r in results) for k in order}
    print("summary: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


# log -------------------------------------------------------------------

def cmd_log_check(args) -> int:
    matches = AppLog(log_path(args)).matches(args.url or "", args.company or "", args.role or "", args.job_id or "")
    if not matches:
        print("no match: not applied to before")
        return 0
    for kind, row in matches:
        print(f"{kind} ({MATCH_KINDS[kind]}): {row['company']} | {row['role']} | {row['status']} | "
              f"job id {row['job_id'] or '-'} | posted {row['posted_date'] or '-'} | "
              f"applied {row['date_applied'] or '-'} | {row['url'] or '-'}")
    if any(kind in BLOCKING for kind, _ in matches):
        return 1
    print("not applied to before: the rows above are notes for the owner")
    return 0


def cmd_log_upsert(args) -> int:
    row = AppLog(log_path(args)).upsert(url=args.url or "", company=args.company or "", role=args.role or "",
                                        posted_date=args.posted or "", status=args.status,
                                        date_applied=args.applied or "", notes=args.notes or "",
                                        job_id=args.job_id or "", location=args.location or "")
    print("logged: " + " | ".join(f"{k}={v}" for k, v in row.items() if v))
    return 0


def cmd_log_list(args) -> int:
    for row in AppLog(log_path(args)).rows:
        if args.status and row["status"] != args.status:
            continue
        print(" | ".join(row[k] or "-" for k in ("status", "date_applied", "company", "role", "job_id", "location",
                                                  "posted_date", "url")))
    return 0


# tracker ---------------------------------------------------------------

def cmd_tracker_export(args) -> int:
    log = AppLog(log_path(args))
    table = tracker.export_table(log)
    out = Path(args.out).expanduser() if args.out else \
        find_profile_dir(args.profile) / "dist" / f"applications-tracker.{args.format}"
    tracker.write_table(table, out, args.format)
    print(f"wrote {out} ({len(table) - 1} applications). It holds your job search: keep it private.")
    return 0


def cmd_tracker_row(args) -> int:
    log = AppLog(log_path(args))
    row = log.find(args.url or "", args.company or "", args.role or "", args.job_id or "")
    if row is None:
        print("no such job in the log", file=sys.stderr)
        return 1
    if not tracker.on_tracker(row):
        print(f"{row['company']} | {row['role']} is logged as {row['status']}, which isn't shown on the tracker",
              file=sys.stderr)
        return 1
    link_text = "" if args.plain_link else (args.link_text or tracker.read_settings(find_profile_dir(args.profile)).get("link_text", ""))
    cells = tracker.single_row(row, link_text)
    print(json.dumps([cells], ensure_ascii=False) if args.format == "json" else "\t".join(cells))
    return 0


def _print_import(summary: dict) -> None:
    for key, label in (("added", "added to the log"), ("moved", "moved forward in the log"),
                       ("filled", "details filled in"), ("conflicts", "CONFLICT (ask the owner)"),
                       ("unknown_status", "status not recognised (ask the owner)")):
        for item in summary[key]:
            print(f"  {label}: {item}")
    print("import: " + ", ".join(f"{len(v)} {k.replace('_', ' ')}" for k, v in summary.items()))


def cmd_tracker_import(args) -> int:
    log = AppLog(log_path(args))
    summary = tracker.import_table(log, tracker.read_table(Path(args.file)),
                                   date.fromisoformat(args.today) if args.today else None)
    _print_import(summary)
    return 1 if summary["conflicts"] or summary["unknown_status"] else 0


def cmd_tracker_sync(args) -> int:
    log = AppLog(log_path(args))
    settings = tracker.read_settings(find_profile_dir(args.profile))
    tab = args.tab or settings.get("tab")
    if not tab:
        raise ValueError("say which tab: --tab, or save it once with `tracker sheet --tab NAME`")
    plan = tracker.sync_plan(log, tracker.read_table(Path(args.file)), tab, args.first_row,
                             args.link_text or settings.get("link_text", ""), args.add_columns,
                             date.fromisoformat(args.today) if args.today else None)
    _print_import(plan["imported"])
    print(f"sheet columns: {', '.join(f'{k}={v}' for k, v in plan['columns'].items())}")
    if plan["missing_columns"]:
        print(f"  the sheet has no {', '.join(plan['missing_columns'])} column(s); "
              "rerun with --add-columns to add them after the last header, or leave them out")
    if plan["header_update"]:
        print(f"  add headers at {plan['header_update']['range']}: {', '.join(plan['header_update']['values'][0])}")
    for update in plan["updates"]:
        print(f"  update {update['range']}: {update['job']}: {update['change']}")
    if plan["append"]:
        print(f"  append {len(plan['append']['values'])} row(s) at {plan['append']['range']}")
    if not (plan["updates"] or plan["append"] or plan["header_update"]):
        print("  the sheet is up to date")
    if args.out:
        Path(args.out).write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote the plan to {args.out}")
    return 1 if plan["imported"]["conflicts"] or plan["imported"]["unknown_status"] else 0


def cmd_tracker_followups(args) -> int:
    today = date.fromisoformat(args.today) if args.today else date.today()
    waiting = tracker.followups(AppLog(log_path(args)), args.days, today)
    for age, row in waiting:
        since = row["last_update"] or row["date_applied"] or "unknown date"
        print(f"{tracker.LABEL[row['status']]:9} {'?' if age is None else age:>4} days  {row['company']} | {row['role']}"
              f" | since {since} | {row['url'] or row['job_id'] or '-'}")
    print(f"{len(waiting)} application(s) with no change in {args.days}+ days")
    return 0


def cmd_tracker_setup(args) -> int:
    print(json.dumps({"requests": tracker.setup_requests(args.sheet_id)}, indent=1))
    return 0


def cmd_tracker_sheet(args) -> int:
    profile_dir = find_profile_dir(args.profile)
    settings = {} if args.clear else tracker.read_settings(profile_dir)
    changes = {k: getattr(args, k) for k in tracker.SETTINGS_KEYS if getattr(args, k, None)}
    if changes or args.clear:
        settings.update(changes)
        tracker.write_settings(profile_dir, settings)
    if not settings:
        print("no tracker set up yet (mode: file until one is chosen)")
    for key in tracker.SETTINGS_KEYS:
        if settings.get(key):
            print(f"{key} = {settings[key]}")
    return 0


# trace -----------------------------------------------------------------

def cmd_trace(args) -> int:
    profile = load_profile(args)
    draft = Path(args.draft).read_text(encoding="utf-8")
    posting = Path(args.posting).read_text(encoding="utf-8") if args.posting else None
    report = trace(draft, profile, posting, company=args.company or "", role=args.role or "")
    for finding in report.errors:
        print(f"ERROR s{finding.sentence}: {finding.message}\n        \"{finding.text}\"")
    for finding in report.warnings:
        print(f"WARN  s{finding.sentence}: {finding.message}")
    limits = []
    if args.max_words and report.words > args.max_words:
        limits.append(f"{report.words} words is over the {args.max_words}-word limit")
    if args.min_words and report.words < args.min_words:
        limits.append(f"{report.words} words is under the {args.min_words}-word minimum")
    if args.max_chars and report.chars > args.max_chars:
        limits.append(f"{report.chars} characters is over the {args.max_chars}-character limit")
    for problem in limits:
        print(f"ERROR length: {problem}")
    passed = report.ok and not limits
    print(f"{report.words} words, {report.chars} characters; "
          f"{len(report.errors) + len(limits)} error(s), {len(report.warnings)} warning(s): {'PASS' if passed else 'FAIL'}")
    if passed and args.out:
        Path(args.out).write_text(report.clean_text, encoding="utf-8")
        print(f"wrote clean text to {args.out}")
    return 0 if passed else 1


# resume ----------------------------------------------------------------

def cmd_resume_build(args) -> int:
    profile = load_profile(args)
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    try:
        blocks = build_blocks(plan, profile)
        lines, used = layout(blocks)
    except PlanError as exc:
        print("plan rejected:\n  " + "\n  ".join(exc.problems))
        return 1
    except LayoutError as exc:
        print(f"layout rejected: {exc}")
        return 1
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = str(profile.data.get("contact", {}).get("name", ""))
    title = f"{name} resume" + (f" - {plan['target']}" if plan.get("target") else "")
    (out_dir / f"{args.name}.pdf").write_bytes(render_pdf(lines, title, name))
    (out_dir / f"{args.name}.docx").write_bytes(render_docx(blocks, title, name))
    bullets = sum(1 for b in blocks if b[0] == "bullet")
    print(f"wrote {out_dir / (args.name + '.pdf')} and .docx: one page, {used:.0%} of the page used, {bullets} bullets")
    return 0


# package ---------------------------------------------------------------

def cmd_package(args) -> int:
    profile_dir = None
    if args.with_profile or not args.out:
        profile_dir = find_profile_dir(args.profile)
    out = Path(args.out).expanduser() if args.out else profile_dir / "dist" / "job-apply.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(SKILL_DIR.rglob("*")):
            rel = path.relative_to(SKILL_DIR)
            if path.is_dir() or rel.parts[0] in PACKAGE_SKIP_DIRS or "__pycache__" in rel.parts or path.suffix == ".pyc":
                continue
            archive.write(path, f"job-apply/{rel.as_posix()}")
            count += 1
        if args.with_profile:
            Profile.load(profile_dir)  # refuse to bundle a profile that doesn't parse
            for path in _profile_files(profile_dir):
                archive.write(path, f"job-apply/profile/{path.relative_to(profile_dir).as_posix()}")
                count += 1
    print(f"wrote {out} ({count} files{', includes your private profile: do not share it' if args.with_profile else ''})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jobkit.py", description=__doc__.split("\n\n")[0])
    profile_help = "profile directory (default: $JOB_APPLY_PROFILE, bundled, <repo>/profile, or ~/.job-apply/profile)"
    parser.add_argument("--profile", help=profile_help)
    # Also accept --profile after the subcommand; SUPPRESS keeps the top-level value when it's absent there.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--profile", default=argparse.SUPPRESS, help=profile_help)
    sub = parser.add_subparsers(dest="group", required=True)

    profile = sub.add_parser("profile", help="set up and inspect the profile").add_subparsers(dest="action", required=True)
    init = profile.add_parser("init", parents=[common], help="create a profile from the template")
    init.add_argument("--dest", help="where to create it (default: $JOB_APPLY_PROFILE, <repo>/profile, or ~/.job-apply/profile)")
    init.set_defaults(func=cmd_profile_init)
    profile.add_parser("check", parents=[common], help="validate the profile and list gaps").set_defaults(func=cmd_profile_check)
    sources = profile.add_parser("sources", parents=[common], help="list citable source ids and their text")
    sources.add_argument("--grep", help="only sources whose id or text contains this")
    sources.set_defaults(func=cmd_profile_sources)
    export = profile.add_parser("export", parents=[common], help="zip the profile so you can keep it and load it again later")
    export.add_argument("--out", help="zip path (default: <profile>/dist/job-apply-profile.zip)")
    export.set_defaults(func=cmd_profile_export)
    imp = profile.add_parser("import", help="load a profile from an exported zip, a folder, or attached files")
    imp.add_argument("sources", nargs="+", help="a zip from `profile export`, a profile folder, or profile files")
    imp.add_argument("--dest", help="where to put it (default: $JOB_APPLY_PROFILE, <repo>/profile, or ~/.job-apply/profile)")
    imp.add_argument("--force", action="store_true", help="replace an existing profile")
    imp.set_defaults(func=cmd_profile_import)

    posts = sub.add_parser("posts", help="posting dates").add_subparsers(dest="action", required=True)
    flt = posts.add_parser("filter", parents=[common], help="classify postings as recent, stale, unverified or already logged")
    flt.add_argument("file", help="JSON list of {url, company, role, posted, date_source}; - for stdin")
    flt.add_argument("--today", help="YYYY-MM-DD (default: today)")
    flt.add_argument("--days", type=int, default=WINDOW_DAYS)
    flt.add_argument("--json", help="also write the classified list here")
    flt.set_defaults(func=cmd_posts_filter)

    log = sub.add_parser("log", help="the applications log").add_subparsers(dest="action", required=True)
    check = log.add_parser("check", parents=[common], help="exit 1 if this job (or company+role) is already logged")
    check.add_argument("--url")
    check.add_argument("--company")
    check.add_argument("--role")
    check.add_argument("--job-id")
    check.set_defaults(func=cmd_log_check)
    upsert = log.add_parser("upsert", parents=[common], help="add or update the row for a job (by URL, job ID, or company and role)")
    upsert.add_argument("--url")
    upsert.add_argument("--company")
    upsert.add_argument("--role")
    upsert.add_argument("--job-id", help="the posting's job or requisition ID")
    upsert.add_argument("--location")
    upsert.add_argument("--posted", help="posting date YYYY-MM-DD")
    upsert.add_argument("--status", required=True, choices=STATUSES)
    upsert.add_argument("--applied", help="date applied YYYY-MM-DD (default today when submitted)")
    upsert.add_argument("--notes")
    upsert.set_defaults(func=cmd_log_upsert)
    lst = log.add_parser("list", parents=[common], help="print the log")
    lst.add_argument("--status", choices=STATUSES)
    lst.set_defaults(func=cmd_log_list)

    trk = sub.add_parser("tracker", help="the log as a spreadsheet tracker").add_subparsers(dest="action", required=True)
    exp = trk.add_parser("export", parents=[common], help="write the tracker as CSV (Excel), TSV or JSON values")
    exp.add_argument("--format", choices=("csv", "tsv", "json"), default="csv")
    exp.add_argument("--out", help="file path (default: <profile>/dist/applications-tracker.<format>)")
    exp.set_defaults(func=cmd_tracker_export)
    row = trk.add_parser("row", parents=[common], help="one job's tracker row, to append or paste")
    row.add_argument("--url")
    row.add_argument("--job-id")
    row.add_argument("--company")
    row.add_argument("--role")
    row.add_argument("--format", choices=("tsv", "json"), default="tsv")
    row.add_argument("--link-text", help='show the link as this text, e.g. "View posting" (a HYPERLINK formula)')
    row.add_argument("--plain-link", action="store_true", help="the bare address even if a link text is saved")
    row.set_defaults(func=cmd_tracker_row)
    imp_t = trk.add_parser("import", parents=[common], help="take rows from an existing tracker (CSV, TSV or JSON values) into the log")
    imp_t.add_argument("file")
    imp_t.add_argument("--today", help="YYYY-MM-DD (default: today)")
    imp_t.set_defaults(func=cmd_tracker_import)
    sync = trk.add_parser("sync", parents=[common], help="import a sheet's values, then plan the writes that update it")
    sync.add_argument("file", help="the sheet's values read from column A (JSON from the Sheets connector, or CSV)")
    sync.add_argument("--tab", help="the sheet tab's name, for A1 ranges (default: the saved one)")
    sync.add_argument("--first-row", type=int, default=1, help="sheet row of the first row in FILE (default 1)")
    sync.add_argument("--link-text", help='write links as HYPERLINK formulas with this text, e.g. "View posting"')
    sync.add_argument("--add-columns", action="store_true", help="add missing tracker columns after the last header")
    sync.add_argument("--today", help="YYYY-MM-DD (default: today)")
    sync.add_argument("--out", help="write the plan as JSON here")
    sync.set_defaults(func=cmd_tracker_sync)
    fol = trk.add_parser("followups", parents=[common], help="applications with no reply or change in N days")
    fol.add_argument("--days", type=int, default=21)
    fol.add_argument("--today", help="YYYY-MM-DD (default: today)")
    fol.set_defaults(func=cmd_tracker_followups)
    setup = trk.add_parser("setup", parents=[common], help="Sheets requests for a new tracker: bold frozen header, Status dropdown")
    setup.add_argument("--sheet-id", type=int, default=0, help="the tab's numeric sheetId (0 for a new file's first tab)")
    setup.set_defaults(func=cmd_tracker_setup)
    sheet = trk.add_parser("sheet", parents=[common], help="show or set where the tracker lives")
    sheet.add_argument("--mode", choices=tracker.MODES, help="sheets (Sheets connector), drive (Drive only) or file")
    sheet.add_argument("--sheet-id", dest="sheet_id", help="the id in the sheet's address")
    sheet.add_argument("--tab")
    sheet.add_argument("--title")
    sheet.add_argument("--link-text", dest="link_text")
    sheet.add_argument("--clear", action="store_true", help="forget the saved settings")
    sheet.set_defaults(func=cmd_tracker_sheet)

    tr = sub.add_parser("trace", parents=[common], help="check a cited draft against the profile and write the clean text")
    tr.add_argument("draft")
    tr.add_argument("--posting", help="job posting text file, for [[posting]] citations")
    tr.add_argument("--company", help="company name (allowed anywhere)")
    tr.add_argument("--role", help="role title (a run of two or more of its words is allowed in sentences that cite no profile source)")
    tr.add_argument("--max-words", type=int)
    tr.add_argument("--min-words", type=int)
    tr.add_argument("--max-chars", type=int)
    tr.add_argument("--out", help="write the citation-free text here when the check passes")
    tr.set_defaults(func=cmd_trace)

    resume = sub.add_parser("resume", help="tailored resume").add_subparsers(dest="action", required=True)
    build = resume.add_parser("build", parents=[common], help="render a resume plan to one-page PDF and DOCX")
    build.add_argument("plan")
    build.add_argument("--out-dir", required=True)
    build.add_argument("--name", default="resume", help="file name without extension")
    build.set_defaults(func=cmd_resume_build)

    pkg = sub.add_parser("package", parents=[common], help="zip the skill for upload to claude.ai or ChatGPT")
    pkg.add_argument("--with-profile", action="store_true", help="bundle your private profile inside the zip")
    pkg.add_argument("--out", help="zip path (default: <profile>/dist/job-apply.zip)")
    pkg.set_defaults(func=cmd_package)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ProfileError, ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
