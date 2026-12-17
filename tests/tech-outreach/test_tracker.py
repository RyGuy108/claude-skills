import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

import support  # puts scripts/ on sys.path; keep first
import tracker


class TrackerUnitTests(unittest.TestCase):
    def test_workdays_skip_weekends(self):
        self.assertEqual(tracker.add_workdays(date(2026, 12, 18), 5), date(2026, 12, 25))  # Fri -> Fri
        self.assertEqual(tracker.add_workdays(date(2026, 12, 14), 5), date(2026, 12, 21))  # Mon -> Mon

    def test_ids_include_role_and_reject_duplicates(self):
        data = {"version": 1, "targets": []}
        a = tracker.add(data, "Acme AI", date(2026, 1, 5))
        b = tracker.add(data, "Acme AI", date(2026, 1, 5), role="ML Intern", source="jd")
        self.assertEqual((a["id"], b["id"]), ("acme-ai", "acme-ai-ml-intern"))
        with self.assertRaises(tracker.TrackerError):
            tracker.add(data, "acme ai", date(2026, 1, 5))

    def test_bad_stage_and_source(self):
        data = {"version": 1, "targets": []}
        tracker.add(data, "X", date(2026, 1, 5))
        with self.assertRaises(tracker.TrackerError):
            tracker.update(data, "x", date(2026, 1, 5), stage="emailed")
        with self.assertRaises(tracker.TrackerError):
            tracker.add(data, "Y", date(2026, 1, 5), source="spam")

    def test_one_follow_up_then_off_the_due_list(self):
        data = {"version": 1, "targets": []}
        tracker.add(data, "X", date(2026, 1, 5))
        tracker.update(data, "x", date(2026, 1, 5), stage="sent")
        self.assertEqual(tracker.due(data, date(2026, 1, 9)), [])
        self.assertEqual(len(tracker.due(data, date(2026, 1, 12))), 1)
        tracker.update(data, "x", date(2026, 1, 12), followed_up=True)
        self.assertEqual(tracker.due(data, date(2026, 2, 1)), [])

    def test_follow_up_needs_sent_stage(self):
        data = {"version": 1, "targets": []}
        tracker.add(data, "X", date(2026, 1, 5))
        with self.assertRaises(tracker.TrackerError):
            tracker.update(data, "x", date(2026, 1, 5), followed_up=True)

    def test_notes_append(self):
        data = {"version": 1, "targets": []}
        tracker.add(data, "X", date(2026, 1, 5), notes="first")
        t = tracker.update(data, "x", date(2026, 1, 6), notes="second")
        self.assertEqual(t["notes"], "first | second")


class TrackerCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "state"

    def tearDown(self):
        self.tmp.cleanup()

    def test_full_flow(self):
        support.run_json("state", "init", home=self.home)
        support.run_json("track", "add", "--company", "Sourcebot", "--url", "https://example.com", "--today", "2026-12-12", home=self.home)
        support.run_json("track", "set", "sourcebot", "--stage", "built", "--repo", "https://github.com/u/r", "--today", "2026-12-12", home=self.home)
        rec = support.run_json("track", "set", "sourcebot", "--stage", "sent", "--date", "2026-12-14",
                               "--contact", "Brendan Kellam, CTO", "--channel", "linkedin", "--today", "2026-12-14", home=self.home)
        self.assertEqual(rec["follow_up_on"], "2026-12-21")
        self.assertEqual(rec["repo"], "https://github.com/u/r")
        due = support.run_json("track", "due", "--today", "2026-12-21", home=self.home)
        self.assertEqual([t["id"] for t in due["due"]], ["sourcebot"])
        listed = support.run_json("track", "list", "--stage", "sent", home=self.home)
        self.assertEqual(len(listed["targets"]), 1)
        dest = Path(self.tmp.name) / "t.csv"
        support.run_json("track", "export", "--csv", str(dest), home=self.home)
        with dest.open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["contact"], "Brendan Kellam, CTO")

    def test_errors_are_json(self):
        proc = support.run("track", "set", "nobody", "--stage", "sent", home=self.home)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no target", proc.stdout)
        proc = support.run("track", "add", home=self.home)
        self.assertIn("--company is required", proc.stdout)


if __name__ == "__main__":
    unittest.main()
