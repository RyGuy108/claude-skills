import unittest

import support  # puts scripts/ on sys.path; keep first
import notes

GOOD = ("Hi Brendan, I'm a UT Austin CS student. I built a Chrome extension on "
        "Sourcebot's search API that searches from any GitHub page. Would you take a look?")


class NoteTests(unittest.TestCase):
    def test_good_note_passes(self):
        r = notes.check(GOOD, "linkedin")
        self.assertTrue(r["ok"], r)
        self.assertLessEqual(r["length"], 200)
        self.assertEqual(r["warnings"], [])

    def test_free_limit_and_premium(self):
        text = "I built a thing. " + "x" * 240
        free = notes.check(text, "linkedin")
        self.assertFalse(free["ok"])
        self.assertIn("Premium", free["errors"][0])
        self.assertTrue(notes.check(text, "linkedin-premium")["ok"])
        self.assertFalse(notes.check("I built it. " + "x" * 300, "linkedin-premium")["ok"])

    def test_placeholders_are_errors(self):
        for bad in ("Hi [Name], I built X.", "Hi {{name}}, I built X.", "I built X. TODO add link"):
            self.assertFalse(notes.check(bad, "x")["ok"], bad)

    def test_private_repo_link_is_an_error(self):
        text = "Hi Ana, I built a tool: github.com/RyGuy108/ci-lens. Thoughts?"
        r = notes.check(text, "x", private_repos=["RyGuy108/ci-lens"])
        self.assertFalse(r["ok"])
        self.assertIn("private", r["errors"][0])
        r = notes.check(text, "x")
        self.assertTrue(any("confirm every linked repo" in w for w in r["warnings"]))

    def test_style_warnings(self):
        text = ("I hope this finds you well! I'm passionate about AI! "
                "Could we chat? Are you hiring? — thanks")
        w = " | ".join(notes.check(text, "x")["warnings"])
        for needle in ("hope this finds you well", "passionate", "2 questions", "exclamation", "dash", "what was built"):
            self.assertIn(needle, w)
        self.assertNotIn("dash", " ".join(notes.check(text, "x", allow_dashes=True)["warnings"]))

    def test_email_subject(self):
        self.assertTrue(any("subject" in w for w in notes.check(GOOD, "email")["warnings"]))
        long = "A very long subject line that keeps going and going"
        self.assertTrue(any("subject is" in w for w in notes.check(GOOD, "email", subject=long)["warnings"]))

    def test_unknown_channel(self):
        with self.assertRaises(ValueError):
            notes.check(GOOD, "fax")

    def test_cli_exit_codes(self):
        self.assertEqual(support.run("note", "check", "--text", GOOD).returncode, 0)
        self.assertEqual(support.run("note", "check", "--text", "Hi [Name]").returncode, 1)
        r = support.run_json("note", "check", "--channel", "linkedin", stdin=GOOD)
        self.assertTrue(r["ok"])


if __name__ == "__main__":
    unittest.main()
