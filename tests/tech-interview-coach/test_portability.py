"""The skill outside Claude Code: an uploaded zip (claude.ai, ChatGPT) and a symlinked folder (Codex)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import support


def run(script: Path, *args: str, home: Path) -> subprocess.CompletedProcess:
    # No CLAUDE_SKILL_DIR and a fresh HOME, as in a Codex or ChatGPT sandbox.
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "TECH_INTERVIEW"))}
    env["HOME"] = str(home)
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                          timeout=120, env=env, cwd=home)


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.zip = self.dir / "tech-interview-coach.zip"
        out = support.coach_json("package", "--out", str(self.zip))
        self.assertGreater(out["files"], 50)

    def tearDown(self):
        self.tmp.cleanup()

    def test_zip_layout(self):
        with zipfile.ZipFile(self.zip) as zf:
            names = zf.namelist()
        self.assertTrue(all(n.startswith("tech-interview-coach/") for n in names))
        for needed in ("SKILL.md", "scripts/coach.py", "references/behavioral/workplace.md",
                       "assets/state-template/coach_state.md", "assets/exercises/debug-shop/exercise.json"):
            self.assertIn(f"tech-interview-coach/{needed}", names)
        self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc")])
        self.assertFalse([n for n in names if n.endswith("review.json") and "state-template" not in n])

    def test_runs_from_the_unzipped_upload(self):
        with zipfile.ZipFile(self.zip) as zf:
            zf.extractall(self.dir / "skills")
        script = self.dir / "skills" / "tech-interview-coach" / "scripts" / "coach.py"
        home = self.dir / "home"
        home.mkdir()
        self.assertEqual(run(script, "state", "init", home=home).returncode, 0)
        self.assertTrue((home / ".tech-interview-coach" / "coach_state.md").is_file())
        added = run(script, "review", "add", "--title", "Code review story", "--kind", "behavioral", home=home)
        self.assertEqual(added.returncode, 0, added.stderr)
        self.assertEqual(run(script, "math", "new", "--count", "3", "--seed", "1", home=home).returncode, 0)
        copied = run(script, "exercise", "copy", "debug-shop", home=home)
        self.assertEqual(copied.returncode, 0, copied.stderr)
        exported = run(script, "state", "export", "--file", str(self.dir / "state.zip"), home=home)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        with zipfile.ZipFile(self.dir / "state.zip") as zf:
            self.assertIn("Code review story", zf.read("review.json").decode())


class CodexLinkTests(unittest.TestCase):
    def test_runs_through_a_symlinked_skills_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            skills = home / ".agents" / "skills"
            skills.mkdir(parents=True)
            (skills / "tech-interview-coach").symlink_to(support.SKILL, target_is_directory=True)
            script = skills / "tech-interview-coach" / "scripts" / "coach.py"
            listed = run(script, "exercise", "list", home=home)
            self.assertEqual(listed.returncode, 0, listed.stderr)
            self.assertEqual({e["name"] for e in json.loads(listed.stdout)}, {"debug-shop", "practical-event-replay"})
            (home / "two.py").write_text("def add(a, b):\n    return a + b\n")
            (home / "t.json").write_text(json.dumps({"function": "add", "cases": [{"args": [1, 2], "expected": 3}]}))
            checked = run(script, "check", "cases", "--solution", str(home / "two.py"), "--tests", str(home / "t.json"),
                          home=home)
            self.assertEqual(json.loads(checked.stdout)["passed"], 1)


class OpenStandardTests(unittest.TestCase):
    def test_frontmatter_fits_the_agent_skills_format(self):
        text = (support.SKILL / "SKILL.md").read_text()
        fm = dict(line.split(": ", 1) for line in re.match(r"---\n(.*?)\n---\n", text, re.S).group(1).splitlines())
        self.assertRegex(fm["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(fm["name"]), 64)
        self.assertEqual(fm["name"], support.SKILL.name)
        self.assertLessEqual(len(fm["description"]), 1024)
        self.assertEqual(set(fm), {"name", "description"})


if __name__ == "__main__":
    unittest.main()
