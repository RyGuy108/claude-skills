import unittest

import support  # puts scripts/ on sys.path; keep first
import jd

POST = """Machine Learning Engineer Intern

About us
We build evals for AI agents.

What you'll do
- Build evaluation pipelines for LLM agents in Python
- Ship dashboards in TypeScript and React

Requirements
- Currently pursuing a degree in CS or related field
- Strong Python and PyTorch
- Experience with SQL

Nice to have
- Kubernetes or Docker
- Published research in NLP

Remote (US). Benefits include lunch.
"""


class JdTests(unittest.TestCase):
    def setUp(self):
        self.r = jd.parse(POST, ["Python", "C++", "React", "pytorch"])

    def test_title_and_level(self):
        self.assertEqual(self.r["title"], "Machine Learning Engineer Intern")
        self.assertIn("intern", self.r["seniority"])
        self.assertEqual(self.r["work_mode"], "remote")

    def test_sections(self):
        self.assertEqual(len(self.r["must_have"]), 3)
        self.assertEqual(len(self.r["responsibilities"]), 2)
        self.assertEqual(self.r["nice_to_have"], ["Kubernetes or Docker", "Published research in NLP"])

    def test_skills_split_by_section(self):
        self.assertEqual(self.r["must_have_skills"], ["python", "pytorch", "sql"])
        for s in ("docker", "kubernetes", "nlp"):
            self.assertIn(s, self.r["nice_to_have_skills"])
        self.assertIn("llms", self.r["skills"]["ml"])

    def test_match(self):
        self.assertEqual(self.r["match"]["have"], ["python", "pytorch"])
        self.assertEqual(self.r["match"]["missing"], ["sql"])
        self.assertIn("react", self.r["match"]["extra_from_post"])

    def test_years_flag_for_experienced_roles(self):
        r = jd.parse("Senior Backend Engineer\n\nRequirements\n- 5+ years of Go and Postgres\n", ["go"])
        self.assertEqual(r["years_asked"], [5])
        self.assertTrue(any("5+ years" in n for n in r["fit_notes"]))

    def test_java_is_not_javascript(self):
        self.assertEqual(jd.find_skills("We use JavaScript").get("languages"), ["javascript"])
        self.assertEqual(jd.find_skills("We use Java and C++").get("languages"), ["c++", "java"])

    def test_cli(self):
        r = support.run_json("jd", "parse", "--skills", "python", stdin=POST)
        self.assertEqual(r["match"]["have"], ["python"])
        r = support.run_json("jd", "parse", stdin=POST)
        self.assertNotIn("match", r)


if __name__ == "__main__":
    unittest.main()
