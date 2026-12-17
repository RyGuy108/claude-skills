"""Duplicate detection: the same job is recognised across URL variants, and
the log never loses or downgrades a submitted application."""
import csv
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from support import jobkit
from app_log import FIELDS, AppLog, job_key, similar_titles

GH = "https://job-boards.greenhouse.io/mockco/jobs/4012345"


class JobKeyTests(unittest.TestCase):
    def test_greenhouse_variants_are_one_job(self):
        variants = [GH, "https://boards.greenhouse.io/mockco/jobs/4012345?gh_src=abc123",
                    "https://www.mockco.com/careers/openings?gh_jid=4012345", GH + "#app"]
        self.assertEqual({job_key(v) for v in variants}, {"greenhouse:4012345"})

    def test_lever_and_ashby_apply_pages_match_the_posting(self):
        lever = "https://jobs.lever.co/acme/0b5c7d2e-1111-2222-3333-444455556666"
        self.assertEqual(job_key(lever), job_key(lever + "/apply?lever-source=LinkedIn"))
        ashby = "https://jobs.ashbyhq.com/acme/9f1e2d3c-aaaa-bbbb-cccc-111122223333"
        self.assertEqual(job_key(ashby), job_key(ashby + "/application?utm_source=x"))
        self.assertNotEqual(job_key(lever), job_key(ashby))

    def test_workday_requisition_ignores_locale_and_apply_suffix(self):
        a = "https://acme.wd5.myworkdayjobs.com/en-US/External/job/Austin-TX/Software-Engineer_R12345"
        b = "https://acme.wd5.myworkdayjobs.com/External/job/Austin-TX/Software-Engineer_R12345/apply"
        self.assertEqual(job_key(a), job_key(b))
        self.assertEqual(job_key(a), "workday:acme:r12345")
        for suffix in ("/apply/applyManually", "/apply/autofillWithResume"):
            self.assertEqual(job_key(a + suffix), "workday:acme:r12345")
        other = "https://acme.wd5.myworkdayjobs.com/External/job/Austin-TX/Data-Engineer_R99999/apply/applyManually"
        self.assertEqual(job_key(other), "workday:acme:r99999")

    def test_ashby_jobs_embedded_on_a_careers_page_stay_distinct(self):
        one = "https://acme.com/careers?ashby_jid=9f1e2d3c-aaaa-bbbb-cccc-111122223333"
        two = "https://acme.com/careers?ashby_jid=1d2c3b4a-dddd-eeee-ffff-444455556666&utm_source=x"
        self.assertNotEqual(job_key(one), job_key(two))
        self.assertEqual(job_key(one), job_key("https://jobs.ashbyhq.com/acme/9f1e2d3c-aaaa-bbbb-cccc-111122223333"))

    def test_generic_urls_keep_meaningful_query_and_drop_tracking(self):
        self.assertNotEqual(job_key("https://x.example.com/job?id=1"), job_key("https://x.example.com/job?id=2"))
        self.assertEqual(job_key("https://x.example.com/jobs/7/?utm_source=li&ref=feed"),
                         job_key("https://X.example.com/jobs/7"))

    def test_handshake_job_ids(self):
        for url in ("https://app.joinhandshake.com/jobs/9876543", "https://app.joinhandshake.com/stu/jobs/9876543/",
                    "https://mockstate.joinhandshake.com/jobs/9876543?ref=web&searchId=abc",
                    "https://app.joinhandshake.com/job-search/9876543?page=1"):
            self.assertEqual(job_key(url), "handshake:9876543", url)
        self.assertNotEqual(job_key("https://app.joinhandshake.com/jobs/1"), job_key("https://app.joinhandshake.com/jobs/2"))


class SimilarTitleTests(unittest.TestCase):
    def test_one_role_worded_differently_on_two_sites(self):
        for a, b in [("Software Engineering Intern", "SWE Intern - Summer 2027"),
                     ("Software Engineer Internship (Austin, TX)", "SWE Intern, Fall 2027"),
                     ("SDE Intern", "Software Engineering Internship"),
                     ("Machine Learning Engineer Intern", "ML Engineering Intern - 2027"),
                     ("Backend Software Engineer, Payments Platform", "Software Engineer - Backend Payments")]:
            self.assertTrue(similar_titles(a, b), (a, b))

    def test_different_roles_at_one_company_stay_apart(self):
        for a, b in [("Software Engineering Intern", "Software Quality Engineering Intern"),
                     ("AI/ML Software Development", "Software Development"),
                     ("Software Engineering Intern", "Hardware Engineering Intern"),
                     ("Software Engineer Intern", "Senior Software Engineer"),
                     ("Data Science Intern", "Data Engineering Intern"),
                     ("Summer 2027", "Fall 2027")]:
            self.assertFalse(similar_titles(a, b), (a, b))


class AppLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "applications.csv"

    def tearDown(self):
        self.tmp.cleanup()

    def test_submitted_job_is_found_from_any_url_variant_after_reload(self):
        AppLog(self.path).upsert(url=GH, company="Mockco, Inc.", role="Backend Engineer", posted_date="2026-12-05",
                                 status="submitted", today=date(2026, 12, 7))
        log = AppLog(self.path)
        kinds = [kind for kind, _ in log.matches(GH + "?gh_src=x")]
        self.assertEqual(kinds, ["same-job"])
        self.assertEqual(log.rows[0]["date_applied"], "2026-12-07")
        with self.path.open(newline="") as handle:
            self.assertEqual(next(csv.reader(handle)), FIELDS)

    def test_same_company_and_role_under_another_posting_is_only_a_note(self):
        AppLog(self.path).upsert(url=GH, company="Mockco, Inc.", role="Backend Engineer", status="submitted")
        matches = AppLog(self.path).matches("https://mockco.example.com/jobs/backend", "mockco", "backend  engineer")
        self.assertEqual([kind for kind, _ in matches], ["same-role"])
        self.assertEqual(AppLog(self.path).matches("https://other.example.com/1", "Other Co", "Backend Engineer"), [])

    def test_same_company_and_id_is_the_same_job_whatever_the_title(self):
        log = AppLog(self.path)
        log.upsert(url="https://app.joinhandshake.com/stu/jobs/9876543", company="Mockco",
                   role="Software Engineering Intern", status="submitted")
        found = log.matches("https://app.joinhandshake.com/jobs/9876543?ref=feed", "Mockco, Inc.", "SWE Intern - Summer 2027")
        self.assertEqual([kind for kind, _ in found], ["same-job"])
        found = log.matches("", "Mockco", "Software Engineer Internship (Austin, TX)", "9876543")
        self.assertEqual([kind for kind, _ in found], ["same-job"])
        found = log.matches("https://app.joinhandshake.com/jobs/9876543", "Mockco", "Data Science Intern")
        self.assertEqual([kind for kind, _ in found], ["same-job"])
        found = log.matches("https://job-boards.greenhouse.io/mockco/jobs/9876543", "Mockco", "Data Science Intern")
        self.assertEqual([kind for kind, _ in found], ["same-job"], "the backfilled job ID matches within the company")
        self.assertEqual(log.matches("", "Other Co", "Data Science Intern", "9876543"), [])

    def test_reposted_role_with_a_new_id_is_only_a_note(self):
        log = AppLog(self.path)
        log.upsert(url="https://app.joinhandshake.com/stu/jobs/9876543", company="Mockco",
                   role="Software Engineering Intern", status="submitted")
        log.upsert(url=GH, company="Mockco", role="Backend Software Engineer, Payments Platform", status="submitted")
        greenhouse = "https://job-boards.greenhouse.io/mockco/jobs/555"
        found = log.matches(greenhouse, "Mockco, Inc.", "SWE Intern - Summer 2027")
        self.assertEqual([kind for kind, _ in found], ["same-role"])
        found = log.matches(greenhouse, "Mockco", "Software Engineer - Backend Payments")
        self.assertEqual([kind for kind, _ in found], ["similar-role"])
        self.assertEqual(log.matches(greenhouse, "Mockco", "Software Quality Engineering Intern"), [])
        self.assertEqual(log.matches(greenhouse, "Other Co", "SWE Intern - Summer 2027"), [])
        # Updating the log keeps exact matching: a similar title is a new row, not an overwrite.
        log.upsert(url=greenhouse, company="Mockco", role="SWE Intern - Summer 2027", status="found")
        self.assertEqual([r["status"] for r in log.rows], ["submitted", "submitted", "found"])

    def test_upsert_fills_the_job_id_from_the_url(self):
        log = AppLog(self.path)
        log.upsert(url="https://app.joinhandshake.com/stu/jobs/9876543", company="Mockco", role="Intern", status="found")
        log.upsert(url=GH, company="Brightpath", role="Backend Engineer", job_id="REQ-7", status="found")
        log.upsert(url="https://x.example.com/jobs/7", company="Nope Co", role="Sales", status="found")
        self.assertEqual([r["job_id"] for r in log.rows], ["9876543", "REQ-7", ""])
        legacy = {**log.rows[2], "url": GH.replace("4012345", "555"), "company": "Oldco"}
        log.rows.append(legacy)
        log.upsert(url=legacy["url"], status="drafted")
        self.assertEqual(legacy["job_id"], "555")

    def test_upsert_updates_in_place_and_never_downgrades_a_submission(self):
        log = AppLog(self.path)
        log.upsert(url=GH, company="Mockco", role="Backend Engineer", status="found")
        log.upsert(url=GH + "/apply", status="drafted")
        self.assertEqual(len(log.rows), 1)
        self.assertEqual(log.rows[0]["status"], "drafted")
        log.upsert(url=GH, status="submitted")
        with self.assertRaises(ValueError):
            log.upsert(url=GH, status="declined")
        self.assertEqual(AppLog(self.path).rows[0]["status"], "submitted")

    def test_bad_input_is_rejected(self):
        log = AppLog(self.path)
        with self.assertRaises(ValueError):
            log.upsert(url=GH, company="Mockco", role="Backend Engineer", status="applied")
        with self.assertRaises(ValueError):
            log.upsert(url=GH, status="found")  # new rows need company and role
        self.assertFalse(self.path.exists())

    def test_cli_check_exits_nonzero_on_duplicate_and_filter_marks_in_log(self):
        profile = Path(self.tmp.name)
        added = jobkit("log", "upsert", "--url", GH, "--company", "Mockco", "--role", "Backend Engineer",
                       "--posted", "2026-12-05", "--status", "submitted", profile=profile)
        self.assertEqual(added.returncode, 0, added.stderr)
        dup = jobkit("log", "check", "--url", GH + "?gh_src=feed", profile=profile)
        self.assertEqual(dup.returncode, 1)
        self.assertIn("same-job", dup.stdout)
        same = jobkit("log", "check", "--url", GH, "--company", "Mockco", "--role", "Backend Engineering (Remote)",
                      profile=profile)
        self.assertEqual(same.returncode, 1)
        self.assertIn("same-job (same job ID", same.stdout)
        repost = jobkit("log", "check", "--url", "https://app.joinhandshake.com/jobs/1", "--company", "Mockco",
                        "--role", "Backend Engineering (Remote)", profile=profile)
        self.assertEqual(repost.returncode, 0, "a reposted role under a new ID must not block")
        self.assertIn("same-role (same company and role, different posting", repost.stdout)
        retitled = jobkit("log", "check", "--company", "Mockco", "--job-id", "4012345", "--role", "Data Engineer",
                          profile=profile)
        self.assertEqual(retitled.returncode, 1, "the same company and job ID block whatever the title")
        fresh = jobkit("log", "check", "--url", "https://job-boards.greenhouse.io/mockco/jobs/999", profile=profile)
        self.assertEqual(fresh.returncode, 0)

        candidates = Path(self.tmp.name) / "c.json"
        candidates.write_text(json.dumps([
            {"url": GH, "company": "Mockco", "role": "Backend Engineer", "posted": "2 days ago"},
            {"url": "https://job-boards.greenhouse.io/mockco/jobs/999", "company": "Mockco", "role": "Data Engineer",
             "posted": "2 days ago"}]))
        out = Path(self.tmp.name) / "out.json"
        jobkit("posts", "filter", str(candidates), "--today", "2026-12-07", "--json", str(out), profile=profile)
        got = {r["role"]: r["status"] for r in json.loads(out.read_text())}
        self.assertEqual(got, {"Backend Engineer": "in-log", "Data Engineer": "recent"})


if __name__ == "__main__":
    unittest.main()
