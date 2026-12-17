import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

import support  # puts scripts/ on sys.path; keep first
import issues

TODAY = date(2026, 12, 15)


def issue(n, **kw):
    base = {"number": n, "title": f"Issue {n}", "state": "open", "locked": False, "assignee": None,
            "assignees": [], "labels": [], "comments": 1, "author_association": "NONE",
            "body": "x" * 100, "updated_at": "2026-12-10T12:00:00Z", "html_url": f"https://github.com/o/r/issues/{n}"}
    base.update(kw)
    return base


ISSUES = [
    issue(1, labels=[{"name": "good first issue"}], author_association="MEMBER", body="y" * 300),
    issue(2, assignee={"login": "a"}, assignees=[{"login": "a"}]),
    issue(3),
    issue(4, pull_request={"url": "x"}),
    issue(5, updated_at="2026-01-01T00:00:00Z"),
    issue(6, labels=[{"name": "wontfix"}]),
    issue(7, labels=[{"name": "bug"}], comments=25),
    issue(8),
]
PULLS = [{"state": "open", "title": "Fix parser", "body": "Closes #3", "head": {"ref": "fix"}},
         {"state": "open", "title": "feat", "body": "", "head": {"ref": "issue-8-retry"}}]


class IssueTests(unittest.TestCase):
    def test_filters_and_order(self):
        r = issues.rank(ISSUES, PULLS, TODAY)
        nums = [c["number"] for c in r["candidates"]]
        self.assertEqual(nums, [1, 7])
        d = r["dropped"]
        self.assertEqual((d["assigned"], d["has_open_pr"], d["pull_request"], d["stale"], d["skip_label"]), (1, 2, 1, 1, 1))
        self.assertIn("filed by a maintainer", r["candidates"][0]["why"])
        self.assertIn("busy thread (25 comments)", r["candidates"][1]["why"])

    def test_mentions(self):
        self.assertEqual(issues.mentioned_numbers(PULLS), {3, 8})
        self.assertEqual(issues.mentioned_numbers([{"state": "closed", "body": "#9"}]), set())

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            ip, pp = Path(tmp) / "i.json", Path(tmp) / "p.json"
            ip.write_text(json.dumps(ISSUES))
            pp.write_text(json.dumps(PULLS))
            r = support.run_json("issues", "rank", "--issues", str(ip), "--pulls", str(pp), "--today", "2026-12-15", "--limit", "1")
            self.assertEqual([c["number"] for c in r["candidates"]], [1])
            self.assertEqual(r["kept"], 2)


if __name__ == "__main__":
    unittest.main()
