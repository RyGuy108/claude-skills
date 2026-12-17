import re
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import support
import mental_math as mm


class MentalMathTests(unittest.TestCase):
    def test_same_seed_same_set_and_answers_are_right(self):
        a = mm.generate(count=60, seed=7)
        b = mm.generate(count=60, seed=7)
        self.assertEqual(a["questions"], b["questions"])
        for q in a["questions"]:
            text = q["text"].replace("×", "*").replace("÷", "/").replace("% of", "/ 100 *").replace(" as a decimal", "")
            exact = re.sub(r"\d+(?:\.\d+)?", lambda m: f"F('{m.group()}')", text)
            value = eval(exact, {"__builtins__": {}}, {"F": Fraction})  # arithmetic on generated text only
            self.assertEqual(Fraction(q["answer"]), value, q["text"])

    def test_types_filter(self):
        s = mm.generate(count=20, seed=1, types=["fraction"])
        self.assertTrue(all("/" in q["text"] for q in s["questions"]))

    def test_parse_answers_numbered_and_bare(self):
        self.assertEqual(mm.parse_answers("1: 5\n3: 7\n", 3), {1: "5", 3: "7"})
        self.assertEqual(mm.parse_answers("5\n-\n7\n", 3), {1: "5", 2: "-", 3: "7"})
        self.assertEqual(mm.parse_answers("5\n\n7\n", 3), {1: "5", 3: "7"})
        self.assertEqual(mm.parse_answers("12. 340\n13.\n", 13), {12: "340", 13: ""})

    def test_bare_decimal_answers_are_not_read_as_numbered(self):
        self.assertEqual(mm.parse_answers("0.2\n0.75\n", 2), {1: "0.2", 2: "0.75"})
        s = mm.generate(count=6, seed=1, types=["fraction"])
        text = "\n".join(f"{float(Fraction(q['answer'])):g}" for q in s["questions"])
        r = mm.score(s, text, now=s["started"] + 30)
        self.assertEqual((r["right"], r["wrong"], r["skipped"]), (6, 0, 0))

    def test_score_with_negative_marking(self):
        s = mm.generate(count=4, seed=3, negative=1)
        ans = [q["answer"] for q in s["questions"]]
        text = f"1: {ans[0]}\n2: {Fraction(ans[1]) + 1}\n4: {float(Fraction(ans[3]))}\n"
        r = mm.score(s, text, now=s["started"] + 30)
        self.assertEqual((r["right"], r["wrong"], r["skipped"]), (2, 1, 1))
        self.assertEqual(r["points"], 1.0)
        self.assertFalse(r["over_time"])
        late = mm.score(s, text, now=s["started"] + s["minutes"] * 60 + 1)
        self.assertTrue(late["over_time"])

    def test_cli_hides_answers_then_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            proc = support.coach("math", "new", "--count", "5", "--seed", "3", home=home)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            import json
            session = json.loads((home / "workspace" / "math-session.json").read_text())
            for q in session["questions"]:
                self.assertIn(q["text"], proc.stdout)
                self.assertNotIn(f"= {q['answer']}", proc.stdout)
            answers = "\n".join(q["answer"] for q in session["questions"])
            result = support.coach_json("math", "score", home=home, stdin=answers)
            self.assertEqual(result["right"], 5)


if __name__ == "__main__":
    unittest.main()
