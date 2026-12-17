"""The application tracker: the applications log shown as the owner's own table.

The log (app_log.py) stays the source the skill checks before every
application. This module turns it into a table with the columns people keep
in a spreadsheet (Company, Role, Job ID, Location, Application link, Status,
Date applied, Notes), reads such a table back (a CSV or TSV file, or the
values a Google Sheets connector returns), and works out what to write to a
sheet so the two agree: rows to append, status cells to change, and rows the
owner added by hand to take into the log.

Everything here is local and deterministic. Reading and writing the sheet is
the assistant's job, through whatever Google connector the owner has; see
references/tracking.md.
"""
from __future__ import annotations

import csv
import io
import json
import re
import tomllib
from datetime import date, datetime
from pathlib import Path

from app_log import AppLog

COLUMNS = ["Company", "Role", "Job ID", "Location", "Application link", "Status", "Date applied", "Notes"]
FIELD_OF = {"Company": "company", "Role": "role", "Job ID": "job_id", "Location": "location",
            "Application link": "url", "Status": "status", "Date applied": "date_applied", "Notes": "notes"}
STATUS_OPTIONS = ["Not applied", "Applied", "Interview", "Offer", "Rejected"]
# skipped and declined rows stay in the log for duplicate checks, but they aren't on the tracker.
LABEL = {"found": "Not applied", "drafted": "Not applied", "submitted": "Applied", "interview": "Interview",
         "offer": "Offer", "rejected": "Rejected"}
# How far along a job is. A sheet and the log are reconciled toward the later stage; two different
# final stages (offer and rejected) are a conflict for the owner to settle.
RANK = {"found": 0, "drafted": 0, "skipped": 0, "declined": 0, "submitted": 1, "interview": 2, "offer": 3,
        "rejected": 3}

HEADER_ALIASES = {
    "company": ("company", "company name", "employer", "organization", "organisation"),
    "role": ("role", "position", "title", "job title", "job", "role title"),
    "job_id": ("job id", "job id #", "job #", "req id", "req", "requisition", "requisition id", "job number",
               "posting id", "id"),
    "location": ("location", "locations", "city"),
    "url": ("application link", "link", "url", "job link", "posting", "posting link", "job posting", "apply link",
            "application url", "job url"),
    "status": ("status", "stage", "application status"),
    "date_applied": ("date applied", "applied on", "applied date", "application date", "date"),
    "notes": ("notes", "note", "comments", "comment"),
}
STATUS_ALIASES = {
    "found": ("not applied", "to apply", "saved", "planned", "interested", "wishlist", "not started", "to do",
              "todo"),
    "submitted": ("applied", "submitted", "application submitted", "in review", "under review", "pending",
                  "waiting"),
    "interview": ("interview", "interviewing", "phone screen", "screen", "oa", "online assessment", "assessment",
                  "coding challenge", "technical interview", "final round", "onsite", "on site", "superday"),
    "offer": ("offer", "offered", "accepted", "offer accepted"),
    "rejected": ("rejected", "rejection", "no offer", "not selected", "denied"),
    "skipped": ("not interested", "skip", "skipped", "pass"),
}
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y", "%Y/%m/%d")


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9# ]", " ", str(text).lower().replace("-", " ")).split())


def parse_status(text: str) -> str | None:
    """A sheet's status label as a log status; blank means not applied yet; None if unknown."""
    label = _norm(text)
    if not label:
        return "found"
    return next((status for status, names in STATUS_ALIASES.items() if label in names), None)


def parse_date(text: str) -> str:
    """ISO date for the formats people type in sheets; otherwise the text unchanged."""
    text = " ".join(str(text).split())
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text


def iso_date(text: str) -> date | None:
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def safe_cell(value) -> str:
    """Text that a spreadsheet shows as typed. Company names and notes come from
    postings and mail, so a leading = + - @ must not run as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def hyperlink(url: str, text: str) -> str:
    return f'=HYPERLINK("{url.replace(chr(34), chr(34) * 2)}","{text.replace(chr(34), chr(34) * 2)}")'


def column_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rem = divmod(index - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def a1(tab: str, cell: str) -> str:
    return "'" + tab.replace("'", "''") + "'!" + cell


def on_tracker(row: dict) -> bool:
    return row["status"] in LABEL


def cell_for(row: dict, field: str, link_text: str = "") -> str:
    if field == "status":
        return LABEL.get(row["status"], "")
    value = row.get(field, "")
    if field == "url" and link_text and re.match(r"https?://", value):
        return hyperlink(value, link_text)
    return safe_cell(value)


def export_table(log: AppLog) -> list[list[str]]:
    """The whole tracker as rows, header first."""
    return [list(COLUMNS)] + [[cell_for(row, FIELD_OF[c]) for c in COLUMNS] for row in log.rows if on_tracker(row)]


def write_table(table: list[list[str]], path: Path, fmt: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        path.write_text(json.dumps({"values": table}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    buffer = io.StringIO()
    csv.writer(buffer, delimiter="\t" if fmt == "tsv" else ",", lineterminator="\r\n").writerows(table)
    # The byte-order mark makes Excel read the file as UTF-8 (role titles often have dashes and accents).
    path.write_text(buffer.getvalue(), encoding="utf-8-sig" if fmt == "csv" else "utf-8")


def read_table(path: Path) -> list[list[str]]:
    """Rows from a CSV or TSV file, or JSON values ({"values": [[...]]} or a bare list)."""
    text = Path(path).read_text(encoding="utf-8-sig")
    if Path(path).suffix.lower() == ".json" or text.lstrip()[:1] in ("{", "["):
        data = json.loads(text)
        rows = data.get("values", []) if isinstance(data, dict) else data
    else:
        first = text.split("\n", 1)[0]
        delimiter = "\t" if Path(path).suffix.lower() == ".tsv" or first.count("\t") > first.count(",") else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    rows = [["" if cell is None else str(cell) for cell in row] for row in rows]
    while rows and not any(cell.strip() for cell in rows[-1]):
        rows.pop()
    return rows


def find_header(table: list[list[str]]) -> tuple[int, dict[str, int]]:
    """Index of the header row and the column of each field it has."""
    for index, row in enumerate(table[:15]):
        columns: dict[str, int] = {}
        for col, cell in enumerate(row):
            name = _norm(cell)
            for field, names in HEADER_ALIASES.items():
                if name in names and field not in columns:
                    columns[field] = col
                    break
        if "company" in columns and "role" in columns:
            return index, columns
    raise ValueError("no header row with Company and Role columns in the first 15 rows")


def records(table: list[list[str]]) -> tuple[int, dict[str, int], list[tuple[int, dict]]]:
    header, columns = find_header(table)
    found = []
    for index in range(header + 1, len(table)):
        row = table[index]
        record = {field: (row[col].strip() if col < len(row) else "") for field, col in columns.items()}
        if not (record.get("company") or record.get("role")):
            continue
        if record.get("url") and not re.match(r"https?://", record["url"]):
            record["url"] = ""  # display text of a link ("View posting"), not the address
        if record.get("date_applied"):
            record["date_applied"] = parse_date(record["date_applied"])
        found.append((index, record))
    return header, columns, found


def match(log: AppLog, record: dict) -> dict | None:
    return log.find(record.get("url", ""), record.get("company", ""), record.get("role", ""),
                    record.get("job_id", ""))


def import_table(log: AppLog, table: list[list[str]], today: date | None = None) -> dict:
    """Take a sheet's rows into the log. New jobs are added; a job the sheet shows
    at a later stage moves forward; blank log details are filled in. Nothing in
    the log moves backward, and a different final stage is reported, not chosen."""
    today = today or date.today()
    summary = {"added": [], "moved": [], "filled": [], "unknown_status": [], "conflicts": []}
    _, _, rows = records(table)
    for index, record in rows:
        name = f"{record.get('company', '')} | {record.get('role', '')}"
        sheet_status = parse_status(record.get("status", ""))
        if sheet_status is None:
            summary["unknown_status"].append(f"row {index + 1}: {name}: status {record['status']!r}")
            continue
        if not (record.get("company") and record.get("role")):
            continue
        row = match(log, record)
        sheet_date = record.get("date_applied", "")
        if row is None:
            row = log.upsert(url=record.get("url", ""), company=record["company"], role=record["role"],
                             job_id=record.get("job_id", ""), location=record.get("location", ""),
                             status=sheet_status, date_applied=sheet_date, notes=record.get("notes", ""),
                             today=today, save=False)
            row["date_applied"] = sheet_date  # the sheet's date, or none: don't invent one
            row["last_update"] = sheet_date if iso_date(sheet_date) else today.isoformat()
            summary["added"].append(name)
            continue
        if RANK[sheet_status] > RANK[row["status"]]:
            before, had_date = row["status"], row["date_applied"]
            log.upsert(url=row["url"], company=row["company"], role=row["role"], job_id=row["job_id"],
                       status=sheet_status, date_applied=sheet_date, today=today, save=False)
            if not (sheet_date or had_date):
                row["date_applied"] = ""
            summary["moved"].append(f"{name}: {before} -> {sheet_status}")
        elif RANK[sheet_status] == RANK[row["status"]] and LABEL.get(sheet_status) != LABEL.get(row["status"]) \
                and on_tracker(row) and sheet_status in LABEL:
            summary["conflicts"].append(f"{name}: sheet says {LABEL[sheet_status]}, log says {LABEL[row['status']]}")
        filled = [f for f in ("job_id", "location", "url", "notes", "date_applied") if record.get(f) and not row[f]]
        for field in filled:
            row[field] = record[field]
        if filled:
            summary["filled"].append(f"{name}: {', '.join(filled)}")
    log.save()
    return summary


def sync_plan(log: AppLog, table: list[list[str]], tab: str, first_row: int = 1, link_text: str = "",
              add_columns: bool = False, today: date | None = None) -> dict:
    """Import the sheet, then list the writes that bring the sheet up to date.
    `table` must be the sheet's values read from column A of `first_row`."""
    imported = import_table(log, table, today)
    header, columns, rows = records(table)
    header_row = first_row + header
    missing = [c for c in COLUMNS if FIELD_OF[c] not in columns]
    header_update = None
    if add_columns and missing:
        start = max(len(table[header]), max(columns.values()) + 1)
        for offset, name in enumerate(missing):
            columns[FIELD_OF[name]] = start + offset
        header_update = {"range": a1(tab, f"{column_letter(start)}{header_row}:"
                                          f"{column_letter(start + len(missing) - 1)}{header_row}"),
                         "values": [missing]}
        missing = []

    updates, seen = [], set()
    for index, record in rows:
        row = match(log, record)
        if row is None:
            continue
        seen.add(id(row))
        sheet_row = first_row + index
        sheet_status = parse_status(record.get("status", ""))
        if on_tracker(row) and sheet_status is not None and RANK[row["status"]] > RANK[sheet_status]:
            updates.append({"range": a1(tab, f"{column_letter(columns['status'])}{sheet_row}"),
                            "values": [[LABEL[row["status"]]]],
                            "job": f"{row['company']} | {row['role']}",
                            "change": f"{record.get('status') or '(blank)'} -> {LABEL[row['status']]}"})
        if "date_applied" in columns and row["date_applied"] and not record.get("date_applied"):
            updates.append({"range": a1(tab, f"{column_letter(columns['date_applied'])}{sheet_row}"),
                            "values": [[row["date_applied"]]],
                            "job": f"{row['company']} | {row['role']}", "change": f"date applied {row['date_applied']}"})

    width = max(columns.values()) + 1
    new_rows = []
    for row in log.rows:
        if on_tracker(row) and id(row) not in seen:
            cells = [""] * width
            for field, col in columns.items():
                cells[col] = cell_for(row, field, link_text)
            new_rows.append(cells)
    next_row = first_row + len(table)
    append = None
    if new_rows:
        append = {"range": a1(tab, f"A{next_row}:{column_letter(width - 1)}{next_row + len(new_rows) - 1}"),
                  "values": new_rows}
    return {"tab": tab, "header_row": header_row,
            "columns": {name: column_letter(columns[FIELD_OF[name]]) for name in COLUMNS if FIELD_OF[name] in columns},
            "missing_columns": missing, "header_update": header_update, "updates": updates, "append": append,
            "imported": imported}


def single_row(row: dict, link_text: str = "") -> list[str]:
    return [cell_for(row, FIELD_OF[c], link_text) for c in COLUMNS]


def followups(log: AppLog, days: int, today: date | None = None) -> list[tuple[int | None, dict]]:
    """Applications still waiting (Applied or Interview) with no change for `days` or more."""
    today = today or date.today()
    waiting = []
    for row in log.rows:
        if row["status"] not in ("submitted", "interview"):
            continue
        since = iso_date(row["last_update"]) or iso_date(row["date_applied"])
        age = (today - since).days if since else None
        if age is None or age >= days:
            waiting.append((age, row))
    return sorted(waiting, key=lambda item: -1 if item[0] is None else item[0], reverse=True)


def setup_requests(sheet_id: int, status_column: int = COLUMNS.index("Status"), header_columns: int = len(COLUMNS),
                   rows: int = 1000) -> list[dict]:
    """Sheets batchUpdate requests for a tracker the skill created: bold, frozen
    header and a Status dropdown. Not for a sheet the owner already styled."""
    return [
        {"repeatCell": {"range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1,
                                  "startColumnIndex": 0, "endColumnIndex": header_columns},
                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True}}},
                        "fields": "userEnteredFormat.textFormat.bold"}},
        {"updateSheetProperties": {"properties": {"sheetId": sheet_id, "gridProperties": {"frozenRowCount": 1}},
                                   "fields": "gridProperties.frozenRowCount"}},
        {"setDataValidation": {"range": {"sheetId": sheet_id, "startRowIndex": 1, "endRowIndex": rows,
                                         "startColumnIndex": status_column, "endColumnIndex": status_column + 1},
                               "rule": {"condition": {"type": "ONE_OF_LIST",
                                                      "values": [{"userEnteredValue": v} for v in STATUS_OPTIONS]},
                                        "strict": True, "showCustomUi": True}}},
    ]


# Where the owner's tracker lives: <profile>/tracker.toml -----------------

SETTINGS_KEYS = ("mode", "sheet_id", "tab", "title", "link_text")
MODES = ("sheets", "drive", "file")


def read_settings(profile_dir: Path) -> dict:
    path = Path(profile_dir) / "tracker.toml"
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def write_settings(profile_dir: Path, settings: dict) -> Path:
    if settings.get("mode") and settings["mode"] not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")
    if settings.get("sheet_id") and not re.fullmatch(r"[A-Za-z0-9_-]{10,}", settings["sheet_id"]):
        raise ValueError("sheet id should be the long id from the sheet's address (letters, digits, - and _)")
    lines = ["# Where this profile's application tracker lives. Private: part of the profile."]
    lines += [f"{key} = {json.dumps(str(settings[key]), ensure_ascii=False)}" for key in SETTINGS_KEYS
              if settings.get(key)]
    path = Path(profile_dir) / "tracker.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tomllib.loads(path.read_text(encoding="utf-8"))
    return path
