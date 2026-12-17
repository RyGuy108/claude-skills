import ast
import json
import re
import unittest

import support

SKILL_MD = support.SKILL / "SKILL.md"
ADAPTED = ["references/behavioral/storybank.md", "references/behavioral/rubrics.md",
           "references/behavioral/differentiation.md", "references/evidence.md", "references/voice.md"]


class RepoTests(unittest.TestCase):
    def frontmatter(self):
        text = SKILL_MD.read_text()
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(m)
        fields = dict(line.split(": ", 1) for line in m.group(1).splitlines())
        return fields

    def test_skill_frontmatter(self):
        fm = self.frontmatter()
        self.assertEqual(fm["name"], "tech-interview-coach")
        self.assertLessEqual(len(fm["description"]), 1024)
        self.assertNotIn("<", fm["description"])

    def test_every_referenced_file_exists(self):
        files = [SKILL_MD, *support.SKILL.glob("references/**/*.md")]
        missing = []
        for f in files:
            for ref in re.findall(r"`((?:references|scripts|assets)/[\w./-]+\.(?:md|py|json))`", f.read_text()):
                if not (support.SKILL / ref).exists():
                    missing.append(f"{f.name}: {ref}")
        self.assertEqual(missing, [])

    def test_every_reference_file_is_reachable_from_skill_md(self):
        reachable = set(re.findall(r"references/[\w./-]+\.md", SKILL_MD.read_text()))
        for f in support.SKILL.glob("references/**/*.md"):
            reachable |= set(re.findall(r"references/[\w./-]+\.md", f.read_text()))
        for f in support.SKILL.glob("references/**/*.md"):
            self.assertIn(str(f.relative_to(support.SKILL)), reachable)

    def test_adapted_files_credit_the_original(self):
        for rel in ADAPTED:
            self.assertIn("Adapted from noamseg/interview-coach-skill", (support.SKILL / rel).read_text(), rel)
        license_text = (support.SKILL / "CREDITS.md").read_text()
        self.assertIn("Copyright (c) 2026 Noam Segal", license_text)
        self.assertIn("noamseg/interview-coach-skill", (support.REPO / "README.md").read_text())

    def test_plugin_manifests(self):
        # The skill installs from this repo's shared marketplace as its own plugin.
        market = json.loads((support.REPO / ".claude-plugin" / "marketplace.json").read_text())
        [entry] = [p for p in market["plugins"] if p["name"] == "tech-interview-coach"]
        self.assertEqual(entry["skills"], ["./skills/tech-interview-coach"])
        self.assertTrue((support.REPO / entry["skills"][0] / "SKILL.md").is_file())

    def test_scripts_use_only_the_standard_library(self):
        allowed_local = {p.stem for p in support.SCRIPTS.glob("*.py")}
        for path in support.SCRIPTS.glob("*.py"):
            tree = ast.parse(path.read_text())
            mods = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
            mods += [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module]
            for mod in mods:
                top = mod.split(".")[0]
                self.assertTrue(top in allowed_local or top == "__future__" or top in __import__("sys").stdlib_module_names,
                                f"{path.name} imports {mod}")

    def test_research_reads_sources_live(self):
        # Question lists are read live during research; the repo only names them as starting points.
        text = (support.SKILL / "references" / "research.md").read_text()
        self.assertIn("starting points only", text)
        self.assertIn("what applicants reported, not\n   confirmed", text)
        assets = {p.parent.name for p in (support.SKILL / "assets").rglob("*") if p.is_file()}
        self.assertFalse({"questions", "question-bank"} & assets)

if __name__ == "__main__":
    unittest.main()
