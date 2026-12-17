import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import support
import research_filter as rf

TODAY = date(2026, 12, 12)
LIVE = "https://forum.example/acme"
STALE = "https://old.example/acme"
GONE = "https://gone.example/acme"


def data(reports):
    return {
        "company": "Acme", "role": "SWE intern",
        "rounds": ["Online test", "Coding", "Hiring manager"],
        "sources": [
            {"url": LIVE, "type": "forum", "last_updated": "2026-11-30", "status": "ok"},
            {"url": STALE, "type": "list", "last_updated": "2024-05-01", "status": "ok"},
            {"url": GONE, "type": "list", "last_updated": "2026-10-01", "status": "gone"},
        ],
        "reports": reports,
    }


def rep(posted, question, rnd="Coding", source=LIVE, n=0):
    return {"url": f"{source}/post{n}", "source": source, "posted": posted, "round": rnd, "question": question}


class ResearchFilterTests(unittest.TestCase):
    def test_drops_stale_and_gone_sources_and_their_reports(self):
        out = rf.apply_rules(data([rep("2026-10-01", "Merge intervals", n=1),
                                   rep("2026-10-02", "LRU cache", source=STALE, n=2),
                                   rep("2026-10-03", "Top k", source=GONE, n=3),
                                   rep("2026-09-01", "Merge intervals", n=4),
                                   rep("2026-08-01", "Two sum", rnd="Online test", n=5)]), TODAY)
        self.assertEqual({s["url"] for s in out["sources_dropped"]}, {STALE, GONE})
        questions = [q["question"] for qs in out["by_round"].values() for q in qs]
        self.assertNotIn("LRU cache", questions)
        self.assertNotIn("Top k", questions)
        merge = out["by_round"]["Coding"][0]
        self.assertEqual((merge["question"], merge["mentions"], merge["newest"]), ("Merge intervals", 2, "2026-10-01"))
        self.assertEqual(out["rounds_without_reports"], ["Hiring manager"])

    def test_older_reports_only_when_fewer_than_three_recent(self):
        few = rf.apply_rules(data([rep("2026-10-01", "A", n=1), rep("2025-01-01", "B", n=2)]), TODAY)
        self.assertEqual(few["older_reports_used"], 1)
        older = [q for q in few["by_round"]["Coding"] if q["question"] == "B"][0]
        self.assertTrue(older["older"])
        many = rf.apply_rules(data([rep("2026-10-01", "A", n=1), rep("2026-09-01", "C", n=3),
                                    rep("2026-08-01", "D", n=4), rep("2025-01-01", "B", n=2)]), TODAY)
        self.assertEqual((many["older_reports_used"], many["older_reports_skipped"]), (0, 1))

    def test_one_post_covering_two_rounds_counts_once(self):
        a = rep("2026-10-01", "OA", rnd="Online test", n=1)
        b = rep("2026-10-01", "Intervals", n=1)
        out = rf.apply_rules(data([a, b]), TODAY)
        self.assertEqual(out["recent_reports"], 1)

    def test_markdown_says_reported_not_confirmed(self):
        out = rf.apply_rules(data([rep("2026-10-01", "Merge intervals", n=1)]), TODAY)
        md = rf.to_markdown(out)
        self.assertIn("not confirmed", md)
        self.assertIn("No reports found for this round.", md)
        self.assertIn(f"{LIVE}/post1", md)
        self.assertIn("Sources skipped", md)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lookup.json"
            path.write_text(json.dumps(data([rep("2026-10-01", "Merge intervals", n=1)])))
            proc = support.coach("research", "filter", "--file", str(path), "--today", "2026-12-12", "--markdown")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("### 2. Coding", proc.stdout)


if __name__ == "__main__":
    unittest.main()
