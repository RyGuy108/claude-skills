"""The application tracker: the log as a spreadsheet, reconciled with a sheet
the owner keeps, without inventing dates or moving a job backward."""
import csv
import json
import shutil
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

from support import FIXTURE, jobkit
from app_log import FIELDS, AppLog
import tracker

GH = "https://job-boards.greenhouse.io/mockco/jobs/4012345"
LEVER = "https://jobs.lever.co/brightpath/0b5c7d2e-1111-2222-3333-444455556666"
DAY = date(2026, 12, 10)

# A tracker as an owner might keep it: links shown as "View posting", a note column, mixed statuses.
SHEET = [
    ["Company", "Role", "Job ID", "Location", "Application link", "Status"],
    ["Mockco", "Backend Engineer Intern", "4012345", "Austin, TX", "View posting", "Applied"],
    ["Brightpath Labs", "Data Engineering Intern", "R17828", "Remote", "View posting", "Not applied"],
    ["Fernwood Health", "Software Engineer Intern", "JR104025", "Denver, CO", "View posting", "Interview"],
]


class TrackerCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.log = AppLog(self.dir / "applications.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def write_json(self, name, table):
        path = self.dir / name
        path.write_text(json.dumps({"values": table}))
        return path


class LogStatusTests(TrackerCase):
    def test_old_logs_load_and_gain_the_new_columns(self):
        old = self.dir / "applications.csv"
        old.write_text("company,role,url,posted_date,date_applied,status,notes\n"
                       f"Mockco,Backend Engineer,{GH},2026-12-01,2026-12-02,submitted,\n")
        log = AppLog(old)
        self.assertEqual((log.rows[0]["status"], log.rows[0]["job_id"]), ("submitted", ""))
        log.upsert(url=GH, status="interview", today=DAY)
        with old.open(newline="") as handle:
            self.assertEqual(next(csv.reader(handle)), FIELDS)
        self.assertEqual(AppLog(old).rows[0]["last_update"], DAY.isoformat())

    def test_status_moves_forward_after_applying_but_never_back(self):
        self.log.upsert(url=GH, company="Mockco", role="Backend Engineer", status="submitted", today=date(2026, 12, 1))
        self.log.upsert(url=GH, status="interview", today=DAY)
        row = self.log.rows[0]
        self.assertEqual((row["status"], row["date_applied"], row["last_update"]), ("interview", "2026-12-01", "2026-12-10"))
        self.log.upsert(url=GH, status="rejected", today=DAY)
        for status in ("found", "drafted", "skipped", "declined"):
            with self.assertRaises(ValueError):
                self.log.upsert(url=GH, status=status)
        self.assertEqual(AppLog(self.log.path).rows[0]["status"], "rejected")

    def test_job_id_identifies_a_job_across_links(self):
        self.log.upsert(url="https://careers.mockco.example/jobs/77", company="Mockco", role="Backend Engineer",
                        job_id="R-12345", status="submitted")
        found = self.log.matches("https://mockco.wd1.example.com/apply/xyz", "Mockco Inc.", "Platform Engineer", "r12345")
        self.assertEqual([kind for kind, _ in found], ["same-job"])
        self.assertEqual(self.log.matches("", "Other Co", "Backend Engineer", "R-12345"), [])
        result = jobkit("log", "check", "--company", "Mockco", "--job-id", "R12345", profile=self.dir)
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_jobs_without_a_link_can_be_logged_by_company_and_role(self):
        result = jobkit("log", "upsert", "--company", "Mockco", "--role", "Data Intern", "--job-id", "D-9",
                        "--location", "Austin, TX", "--status", "submitted", "--applied", "2026-11-30", profile=self.dir)
        self.assertEqual(result.returncode, 0, result.stderr)
        jobkit("log", "upsert", "--job-id", "D-9", "--company", "Mockco", "--status", "interview", profile=self.dir)
        [row] = AppLog(self.dir / "applications.csv").rows
        self.assertEqual((row["status"], row["location"], row["url"]), ("interview", "Austin, TX", ""))


class ExportTests(TrackerCase):
    def test_csv_export_opens_in_excel_and_hides_skipped_jobs(self):
        self.log.upsert(url=GH, company="Mockco", role="Backend Engineer — Summer 2027", job_id="4012345",
                        status="submitted", notes="Referral from a friend", today=DAY)
        self.log.upsert(url=LEVER, company="Brightpath", role="Data Intern", status="found")
        self.log.upsert(url="https://x.example.com/jobs/3", company="Nope Co", role="Sales", status="skipped")
        self.log.upsert(url="https://x.example.com/jobs/4", company="=HYPERLINK(\"http://evil\")", role="Intern",
                        status="drafted")
        out = self.dir / "tracker.csv"
        result = jobkit("tracker", "export", "--out", str(out), profile=self.dir)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.read_bytes().startswith(b"\xef\xbb\xbf"), "Excel needs the UTF-8 byte-order mark")
        rows = list(csv.reader(out.read_text(encoding="utf-8-sig").splitlines()))
        self.assertEqual(rows[0], tracker.COLUMNS)
        self.assertEqual([r[5] for r in rows[1:]], ["Applied", "Not applied", "Not applied"])
        self.assertEqual(rows[1][6:], [DAY.isoformat(), "Referral from a friend"])
        self.assertTrue(rows[3][0].startswith("'="), "a formula from a posting must stay text")
        self.assertNotIn("Nope Co", out.read_text(encoding="utf-8-sig"))

    def test_single_row_with_link_text(self):
        self.log.upsert(url=GH + '?q="x"', company="Mockco", role="Backend", status="submitted", today=DAY)
        result = jobkit("tracker", "row", "--url", GH + '?q="x"', "--link-text", "View posting", "--format", "json",
                        profile=self.dir)
        [cells] = json.loads(result.stdout)
        self.assertEqual(cells[4], f'=HYPERLINK("{GH}?q=""x""","View posting")')
        self.assertEqual(cells[5], "Applied")


class ImportTests(TrackerCase):
    def test_import_takes_the_owners_rows_without_inventing_dates(self):
        summary = tracker.import_table(self.log, SHEET, today=DAY)
        self.assertEqual(len(summary["added"]), 3)
        rows = {r["company"]: r for r in AppLog(self.log.path).rows}
        self.assertEqual(rows["Mockco"]["status"], "submitted")
        self.assertEqual(rows["Mockco"]["date_applied"], "", "the sheet gave no date, so none is made up")
        self.assertEqual(rows["Mockco"]["url"], "", "'View posting' is link text, not an address")
        self.assertEqual(rows["Brightpath Labs"]["status"], "found")
        self.assertEqual(rows["Fernwood Health"]["status"], "interview")
        # The imported rows now count as already applied.
        self.assertEqual(self.log.matches("", "Mockco", "Some Other Title", "4012345")[0][0], "same-job")
        again = tracker.import_table(AppLog(self.log.path), SHEET, today=DAY)
        self.assertEqual(sum(len(v) for v in again.values()), 0)

    def test_sheet_ahead_moves_the_log_and_conflicts_are_reported(self):
        self.log.upsert(url=GH, company="Mockco", role="Backend Engineer Intern", job_id="4012345",
                        status="submitted", today=date(2026, 12, 1))
        self.log.upsert(url=LEVER, company="Fernwood Health", role="Software Engineer Intern", job_id="JR104025",
                        status="submitted", today=date(2026, 12, 1))
        self.log.upsert(url=LEVER, status="offer", today=DAY)
        sheet = [SHEET[0], SHEET[1][:5] + ["Phone screen"], SHEET[3][:5] + ["Rejected"],
                 ["Acme", "Intern", "", "", "", "Ghosted"]]
        summary = tracker.import_table(self.log, sheet, today=DAY)
        self.assertEqual(summary["moved"], ["Mockco | Backend Engineer Intern: submitted -> interview"])
        self.assertEqual(len(summary["conflicts"]), 1)
        self.assertIn("Ghosted", summary["unknown_status"][0])
        statuses = {r["company"]: r["status"] for r in AppLog(self.log.path).rows}
        self.assertEqual(statuses, {"Mockco": "interview", "Fernwood Health": "offer"})

    def test_import_cli_reads_csv_with_other_header_names_and_dates(self):
        path = self.dir / "old.csv"
        path.write_text("Employer,Position,Req ID,Link,Stage,Applied on,Comments\n"
                        f"Mockco,Backend Intern,77,{GH},Applied,11/24/2026,Referral\n", encoding="utf-8")
        result = jobkit("tracker", "import", str(path), "--today", "2026-12-10", profile=self.dir)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        [row] = AppLog(self.dir / "applications.csv").rows
        self.assertEqual((row["url"], row["date_applied"], row["notes"], row["job_id"]),
                         (GH, "2026-11-24", "Referral", "77"))


class SyncPlanTests(TrackerCase):
    def test_plan_appends_new_jobs_and_updates_statuses_in_the_sheets_own_layout(self):
        tracker.import_table(self.log, SHEET, today=DAY)
        self.log.upsert(job_id="4012345", company="Mockco", status="interview", today=DAY)
        self.log.upsert(url=GH.replace("4012345", "999"), company="Mockco", role="Data Intern", job_id="999",
                        location="Austin, TX", status="submitted", today=DAY)
        plan = tracker.sync_plan(self.log, SHEET, "Owner's apps", link_text="View posting", today=DAY)
        self.assertEqual(plan["missing_columns"], ["Date applied", "Notes"])
        self.assertEqual([(u["range"], u["values"]) for u in plan["updates"]],
                         [("'Owner''s apps'!F2", [["Interview"]])])
        self.assertEqual(plan["append"]["range"], "'Owner''s apps'!A5:F5")
        [new] = plan["append"]["values"]
        self.assertEqual(new[:4] + new[5:], ["Mockco", "Data Intern", "999", "Austin, TX", "Applied"])
        self.assertTrue(new[4].startswith('=HYPERLINK("https://job-boards'))

    def test_add_columns_puts_missing_headers_after_the_last_one(self):
        self.log.upsert(url=GH, company="Mockco", role="Backend Engineer Intern", job_id="4012345",
                        status="submitted", today=DAY)
        plan = tracker.sync_plan(self.log, SHEET, "Applications", add_columns=True, today=DAY)
        self.assertEqual(plan["header_update"], {"range": "'Applications'!G1:H1", "values": [["Date applied", "Notes"]]})
        self.assertIn({"range": "'Applications'!G2", "values": [[DAY.isoformat()]], "job": "Mockco | Backend Engineer Intern",
                       "change": f"date applied {DAY.isoformat()}"}, plan["updates"])

    def test_sync_cli_with_offset_and_nothing_to_do(self):
        values = self.write_json("values.json", [["My job search"], []] + SHEET)
        out = self.dir / "plan.json"
        result = jobkit("tracker", "sync", str(values), "--tab", "Sheet1", "--today", "2026-12-10",
                        "--out", str(out), profile=self.dir)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plan = json.loads(out.read_text())
        self.assertEqual(plan["header_row"], 3)
        self.assertEqual((plan["append"], plan["updates"]), (None, []))
        self.assertIn("up to date", result.stdout)


class FollowupAndSetupTests(TrackerCase):
    def test_followups_list_waiting_applications_oldest_first(self):
        self.log.upsert(url=GH, company="Mockco", role="A", status="submitted", today=date(2026, 11, 1))
        self.log.upsert(url=LEVER, company="Brightpath", role="B", status="submitted", today=date(2026, 11, 15))
        self.log.upsert(url="https://x.example.com/j/1", company="Recent", role="C", status="submitted", today=DAY)
        self.log.upsert(url="https://x.example.com/j/2", company="Done", role="D", status="submitted",
                        today=date(2026, 11, 1))
        self.log.upsert(url="https://x.example.com/j/2", status="rejected", today=date(2026, 11, 2))
        waiting = tracker.followups(self.log, 21, DAY)
        self.assertEqual([(age, r["company"]) for age, r in waiting], [(39, "Mockco"), (25, "Brightpath")])
        result = jobkit("tracker", "followups", "--days", "21", "--today", "2026-12-10", profile=self.dir)
        self.assertIn("2 application(s)", result.stdout)

    def test_setup_requests_add_the_status_dropdown(self):
        requests = tracker.setup_requests(0)
        rule = next(r["setDataValidation"] for r in requests if "setDataValidation" in r)
        self.assertEqual(rule["range"]["startColumnIndex"], tracker.COLUMNS.index("Status"))
        self.assertEqual([v["userEnteredValue"] for v in rule["rule"]["condition"]["values"]], tracker.STATUS_OPTIONS)

    def test_sheet_settings_stay_in_the_profile_and_travel_with_it(self):
        profile = self.dir / "p"
        shutil.copytree(FIXTURE, profile)
        bad = jobkit("tracker", "sheet", "--sheet-id", "x; rm -rf /", profile=profile)
        self.assertEqual(bad.returncode, 2)
        ok = jobkit("tracker", "sheet", "--mode", "sheets", "--sheet-id", "1AbC_def-GHIjkl", "--tab", "Apps \"2027\"",
                    profile=profile)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(tracker.read_settings(profile)["tab"], 'Apps "2027"')
        archive = self.dir / "p.zip"
        jobkit("profile", "export", "--out", str(archive), profile=profile)
        with zipfile.ZipFile(archive) as z:
            self.assertIn("profile/tracker.toml", z.namelist())


if __name__ == "__main__":
    unittest.main()
