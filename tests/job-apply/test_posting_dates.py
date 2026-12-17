"""The 7-day filter: only verifiably recent postings pass; nothing is assumed."""
import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from support import jobkit
from posting_dates import classify, parse_posted

TODAY = date(2026, 12, 7)


def status(raw, window=7):
    return classify(parse_posted(raw, TODAY), window)[0]


class PostingDateTests(unittest.TestCase):
    def test_exact_dates_inside_and_at_the_boundary_are_recent(self):
        self.assertEqual(status("2026-12-03"), "recent")
        self.assertEqual(status("2026-11-30"), "recent")  # exactly 7 days
        self.assertEqual(status("2026-12-03T23:30:00Z"), "recent")
        self.assertEqual(status("December 3, 2026"), "recent")
        self.assertEqual(status("Posted on 3 Dec 2026"), "recent")

    def test_exact_dates_past_the_window_are_stale(self):
        self.assertEqual(status("2026-11-29"), "stale")  # 8 days
        self.assertEqual(status("Nov 2, 2026"), "stale")

    def test_epoch_timestamps_from_ats_feeds(self):
        millis = int(datetime(2026, 12, 5, 15, tzinfo=timezone.utc).timestamp() * 1000)
        self.assertEqual(status(millis), "recent")  # Lever createdAt
        self.assertEqual(status(millis // 1000), "recent")
        self.assertEqual(status(str(millis)), "recent")
        old = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000)
        self.assertEqual(status(old), "stale")

    def test_relative_labels(self):
        for label in ("Posted Today", "Just posted", "Posted Yesterday", "3 days ago", "Posted 7 Days Ago",
                      "3d", "3 hours ago", "45 minutes ago", "this week"):
            self.assertEqual(status(label), "recent", label)
        for label in ("8 days ago", "Posted 30+ Days Ago", "2 weeks ago", "a month ago", "over a week ago", "1 year ago"):
            self.assertEqual(status(label), "stale", label)

    def test_labels_that_straddle_the_cutoff_are_unverified_not_assumed(self):
        # Boards show "1 week ago" for 7-13 days, so it can't be verified as within 7.
        self.assertEqual(status("1 week ago"), "unverified")
        self.assertEqual(status("last week"), "unverified")
        age = parse_posted("1 week ago", TODAY)
        self.assertEqual((age.min_days, age.max_days), (7, 13))

    def test_missing_ambiguous_or_non_posting_dates_are_unverified(self):
        for raw in (None, "", "   ", "soon", "Updated 2 days ago", "Closes Dec 20", "5m ago", True):
            self.assertEqual(status(raw), "unverified", raw)
        self.assertEqual(status("12/03/2026"), "unverified")  # Dec 3 or Mar 12?
        self.assertEqual(status("13/11/2026"), "stale")  # only one reading is a real date

    def test_future_dates_are_unverified(self):
        self.assertEqual(status("2026-12-09"), "unverified")
        self.assertEqual(status("12/25/2026"), "unverified")

    def test_missing_year_takes_the_most_recent_past_occurrence(self):
        self.assertEqual(parse_posted("Dec 5", TODAY).posted, date(2026, 12, 5))
        self.assertEqual(parse_posted("Dec 10", TODAY).posted, date(2025, 12, 10))
        self.assertEqual(status("Dec 10"), "stale")

    def test_window_is_configurable(self):
        self.assertEqual(status("5 days ago", window=3), "stale")
        self.assertEqual(status("2 days ago", window=3), "recent")

    def test_cli_sorts_candidates(self):
        candidates = [
            {"url": "https://example.com/a", "company": "A", "role": "Engineer", "posted": "Posted 2 days ago"},
            {"url": "https://example.com/b", "company": "B", "role": "Engineer", "posted": "1 week ago"},
            {"url": "https://example.com/c", "company": "C", "role": "Engineer", "posted": "2026-10-01"},
            {"url": "https://example.com/d", "company": "D", "role": "Engineer", "posted": None},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp, "c.json"), Path(tmp, "out.json")
            src.write_text(json.dumps(candidates))
            result = jobkit("posts", "filter", str(src), "--today", TODAY.isoformat(), "--json", str(out),
                            profile=Path(tmp, "no-profile"))
            self.assertEqual(result.returncode, 0, result.stderr)
            got = {r["company"]: r["status"] for r in json.loads(out.read_text())}
        self.assertEqual(got, {"A": "recent", "B": "unverified", "C": "stale", "D": "unverified"})
        self.assertIn("summary: 1 recent, 0 in-log, 2 unverified, 1 stale", result.stdout)


if __name__ == "__main__":
    unittest.main()
