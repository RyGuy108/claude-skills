"""The no-fabrication trace check against the fictional Jordan profile."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from support import FIXTURE, LUMEN_POSTING, SKILL, jobkit
from claim_trace import numbers_in, trace
from profile_store import Profile

PROFILE = Profile.load(FIXTURE)


def run(draft, posting=LUMEN_POSTING, **kw):
    return trace(draft, PROFILE, posting, company="Lumen Health", role="Backend Engineer", **kw)


def messages(report):
    return [f.message for f in report.errors]


class TokenTests(unittest.TestCase):
    def test_digit_led_terms_are_checked_whole(self):
        from claim_trace import terms_in
        from resume_build import unsupported
        self.assertEqual(terms_in("Stabilized 3D eye-model updates", set(), ""), ["3D"])
        self.assertEqual(terms_in("3D printed a bracket", set()), ["3D"])
        # A true bullet must never fail against its own source text.
        self.assertEqual(unsupported("Built 3D maps", "Built 3D maps", set()), [])
        self.assertTrue(unsupported("Built 3D maps", "Built 2D maps", set()))

    def test_list_markers_are_still_stripped(self):
        from claim_trace import terms_in
        self.assertEqual(terms_in("1. Built a FastAPI service", set()), ["FastAPI"])
        self.assertEqual(terms_in("- Built a FastAPI service", set()), ["FastAPI"])


class TraceTests(unittest.TestCase):
    def test_grounded_draft_passes_and_cleans_citations(self):
        report = run(
            "Lumen's same-day telehealth for rural clinics is the kind of software I want to build [[posting, hooks]].\n"
            "At Fernwood Logistics I built a FastAPI service that cut late-delivery complaints by 12% "
            "across 300 daily routes. [[experience:fernwood/1]]\n"
            "I'd bring the same care to Lumen Health.")
        self.assertEqual(messages(report), [])
        self.assertNotIn("[[", report.clean_text)
        self.assertIn("300 daily routes.\n", report.clean_text)
        self.assertNotIn(" .", report.clean_text)

    def test_posting_requirement_echoed_as_experience_fails(self):
        report = run("At Fernwood I built Kafka pipelines [[experience:fernwood/1]].")
        self.assertTrue(any("'Kafka' appears only in the posting" in m for m in messages(report)))

    def test_posting_number_cannot_back_a_claim_about_the_owner(self):
        report = run("I handled 40,000 requests a day at Fernwood [[experience:fernwood/1]].")
        self.assertTrue(any("40000 appears only in the posting" in m for m in messages(report)))

    def test_posting_terms_without_a_pronoun_still_cannot_describe_the_owner(self):
        posting = "We need 5 years of Kubernetes and Terraform experience."
        for draft in ("Shipped Kubernetes and Terraform migrations at scale [[experience:fernwood]].",
                      "Five years running Kubernetes [[experience:fernwood]].",
                      "Kubernetes and Terraform are my daily tools.",
                      "Kubernetes and Terraform are my daily tools [[posting]].",
                      "Five years of Kubernetes, and I built a FastAPI service [[posting, experience:fernwood/1]]."):
            report = trace(draft, PROFILE, posting)
            self.assertFalse(report.ok, draft)
            self.assertTrue(any("appears only in the posting" in m or "cites no profile source" in m
                                for m in messages(report)), (draft, messages(report)))

    def test_posting_facts_in_their_own_sentence_pass(self):
        posting = "Mockco plans 2,500 pickups a week across 60 partner pantries with Kubernetes."
        report = trace("Mockco plans 2,500 pickups a week across 60 partner pantries on Kubernetes [[posting]].",
                       PROFILE, posting, company="Mockco")
        self.assertEqual(messages(report), [])

    def test_number_not_in_the_cited_source_fails(self):
        report = run("I cut late-delivery complaints by 25% at Fernwood [[experience:fernwood/1]].")
        self.assertIn("number 25 is not in any cited source", messages(report))

    def test_uncited_claim_about_the_owner_fails(self):
        report = run("I led a team migration last year.")
        self.assertIn("makes a claim about the owner but cites no profile source", messages(report))

    def test_skill_from_the_wrong_entry_points_to_the_right_one(self):
        report = run("I built the Fernwood dispatch tools in Django [[experience:fernwood]].")
        found = [m for m in messages(report) if "'Django'" in m]
        self.assertTrue(found and "projects:pantry-planner" in found[0], messages(report))

    def test_skill_absent_from_the_profile_fails(self):
        report = run("I used PyTorch at Fernwood [[experience:fernwood]].")
        self.assertTrue(any("'PyTorch' is not in the cited sources; it is not in the profile at all" in m
                            for m in messages(report)))

    def test_unknown_source_suggests_close_ids(self):
        report = run("I moved cron jobs into Airflow [[experience:fernwod/2]].")
        self.assertTrue(any("unknown source [[experience:fernwod/2]]" in m and "experience:fernwood/2" in m
                            for m in messages(report)))

    def test_number_words_match_digits(self):
        self.assertEqual(numbers_in("fourteen jobs, twenty-five users, one million rows, 1.5k, $1,000"),
                         {14.0, 25.0, 1e6, 1500.0, 1000.0})
        report = run("I moved fourteen nightly cron jobs into Airflow [[experience:fernwood/2]].")
        self.assertEqual(messages(report), [])

    def test_company_facts_need_no_profile_citation_when_not_about_the_owner(self):
        self.assertEqual(messages(run("Lumen serves rural clinics across the region.")), [])

    def test_posting_citation_without_posting_text_fails(self):
        report = trace("Lumen serves rural clinics [[posting]].", PROFILE, None)
        self.assertIn("cites [[posting]] but no posting text was given (--posting)", messages(report))

    def test_citing_a_draft_entry_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(FIXTURE, tmp, dirs_exist_ok=True)
            path = Path(tmp, "profile.toml")
            path.write_text(path.read_text().replace('id = "trailcast"', 'id = "trailcast"\ndraft = true'))
            report = trace("I built Trailcast in Go [[projects:trailcast/1]].", Profile.load(Path(tmp)), None)
        self.assertEqual(messages(report), [])
        self.assertTrue(any("not confirmed" in w.message for w in report.warnings))

    def test_reference_examples_hold_up(self):
        """The 'strong' example in short-answers.md must itself pass the check."""
        doc = (SKILL / "references" / "short-answers.md").read_text()
        example = re.search(r"Strong \(draft with citations\):\n> (.+)\n", doc)[1]
        report = run(example)
        self.assertEqual(messages(report), [])
        self.assertLess(report.chars, 600)

    def test_good_cover_letter_example_is_grounded(self):
        """A cited version of the good cover letter in cover-letters.md."""
        posting = "Tidewater Grid - Data Engineer. Make our nightly pipelines boring. Python, Airflow, SQL. Load forecasts for utilities."
        letter = (
            "Dear Tidewater Grid hiring team,\n"
            "Your posting asks for someone to make nightly pipelines boring [[posting]]. At Fernwood Logistics that was "
            "my summer: I moved 14 nightly cron jobs into Airflow with retries and alerts, and the dispatch team stopped "
            "spending part of every week re-running them by hand [[experience:fernwood/2]].\n"
            "At Fernwood I also added PostgreSQL indexes and query fixes that took the route dashboard from 9 seconds to "
            "under 2 [[experience:fernwood/3]]. Outside work I built Trailcast, a Go tool that merges NOAA forecasts with "
            "trail elevation data [[projects:trailcast/1]]. It runs on AWS Lambda for under $1 a month "
            "[[projects:trailcast/2]]. As a teaching assistant I wrote autograder tests in Python for six assignments "
            "[[experience:psu-ta/1]].\n"
            "I want my first full-time role to be on a small team that owns production systems end to end [[hooks]].\n"
            "Jordan Rivera")
        report = trace(letter, PROFILE, posting, company="Tidewater Grid", role="Data Engineer")
        self.assertEqual(messages(report), [])

    def test_tool_named_first_in_a_sentence_is_still_checked(self):
        posting = "We need Kubernetes experience."
        for draft in ("Kubernetes clusters were my focus at Fernwood [[experience:fernwood]].",
                      "Kubernetes, on-call and incident reviews filled my weeks at Fernwood [[experience:fernwood]].",
                      "Salesforce admin work filled my time [[experience:fernwood]].",
                      "Kubernetes is my daily tool.",
                      "Spring services were my focus at Fernwood [[experience:fernwood]]."):
            with self.subTest(draft=draft):
                self.assertFalse(run(draft, posting).ok, draft)
        self.assertTrue(run("Built a FastAPI service at Fernwood [[experience:fernwood/1]].", posting).ok)
        self.assertFalse(run("Sterling integrations were my focus at Fernwood [[experience:fernwood]].",
                             "Experience with IBM Sterling required.").ok)

    def test_role_title_does_not_back_a_cited_claim_about_the_owner(self):
        claim = "I ran Kubernetes clusters at Fernwood [[experience:fernwood]]."
        for role in ("Backend Engineer", "Kubernetes Platform Engineer"):
            with self.subTest(role=role):
                self.assertFalse(trace(claim, PROFILE, "We need Kubernetes experience.",
                                       company="Lumen Health", role=role).ok)
        interest = trace("I'd love to join Lumen Health as a Kubernetes Platform Engineer.", PROFILE,
                         "We need Kubernetes experience.", company="Lumen Health", role="Kubernetes Platform Engineer")
        self.assertEqual(messages(interest), [])
        for role, sentence in (
                ("Senior Backend Engineer, Payments",
                 "I am excited to apply for the Senior Backend Engineer role at Lumen Health."),
                ("Senior Backend Engineer", "I would love to join Lumen Health as a Backend Engineer.")):
            with self.subTest(sentence=sentence):
                report = trace(sentence, PROFILE, LUMEN_POSTING, company="Lumen Health", role=role)
                self.assertEqual(messages(report), [])

    def test_lone_role_word_does_not_exempt_an_uncited_owner_claim(self):
        posting = "We need Kubernetes and Terraform experience."
        for role, draft in (("Kubernetes Platform Engineer", "Kubernetes is my daily tool."),
                            ("Kubernetes Platform Engineer", "I run Kubernetes clusters every day."),
                            ("Terraform Engineer", "My Terraform modules power everything."),
                            ("Senior Python Developer", "Python is my daily tool.")):
            with self.subTest(role=role, draft=draft):
                self.assertFalse(trace(draft, PROFILE, posting, company="Lumen Health", role=role).ok)

    def test_cli_writes_clean_text_only_on_pass_and_enforces_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft, posting, out = Path(tmp, "d.md"), Path(tmp, "p.txt"), Path(tmp, "out.txt")
            posting.write_text(LUMEN_POSTING)
            draft.write_text("At Fernwood I built a FastAPI service [[experience:fernwood/1]].\n")
            ok = jobkit("trace", str(draft), "--posting", str(posting), "--max-chars", "100", "--out", str(out))
            self.assertEqual(ok.returncode, 0, ok.stdout)
            self.assertEqual(out.read_text(), "At Fernwood I built a FastAPI service.\n")
            out.unlink()
            too_long = jobkit("trace", str(draft), "--max-chars", "20", "--out", str(out))
            self.assertEqual(too_long.returncode, 1)
            self.assertIn("over the 20-character limit", too_long.stdout)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
