import ast
import json
import re
import sys
import unittest
import support


SKILL_MD = support.SKILL / "SKILL.md"


class RepoTests(unittest.TestCase):
    def frontmatter(self):
        m = re.match(r"---\n(.*?)\n---\n", SKILL_MD.read_text(), re.S)
        self.assertIsNotNone(m)
        return dict(line.split(": ", 1) for line in m.group(1).splitlines())

    def test_skill_frontmatter(self):
        fm = self.frontmatter()
        self.assertEqual(fm["name"], "tech-outreach")
        self.assertLessEqual(len(fm["description"]), 1024)
        self.assertNotIn("<", fm["description"])

    def test_every_referenced_file_exists(self):
        missing = []
        for f in [SKILL_MD, *support.SKILL.glob("references/*.md")]:
            for ref in re.findall(r"`((?:references|scripts|assets)/[\w./-]+\.(?:md|py|json))`", f.read_text()):
                if not (support.SKILL / ref).exists():
                    missing.append(f"{f.name}: {ref}")
        self.assertEqual(missing, [])

    def test_every_reference_is_linked_from_skill_md(self):
        linked = set(re.findall(r"references/[\w-]+\.md", SKILL_MD.read_text()))
        for f in support.SKILL.glob("references/*.md"):
            self.assertIn(f"references/{f.name}", linked)

    def test_plugin_manifests(self):
        # The skill installs from this repo's shared marketplace as its own plugin.
        market = json.loads((support.REPO / ".claude-plugin" / "marketplace.json").read_text())
        [entry] = [p for p in market["plugins"] if p["name"] == "tech-outreach"]
        self.assertEqual(entry["skills"], ["./skills/tech-outreach"])
        self.assertTrue((support.REPO / entry["skills"][0] / "SKILL.md").is_file())

    def test_scripts_use_only_the_standard_library(self):
        local = {p.stem for p in support.SCRIPTS.glob("*.py")}
        stdlib = set(sys.stdlib_module_names) | {"__future__"}
        for path in support.SCRIPTS.glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module.split(".")[0]]
                for n in names:
                    self.assertIn(n, stdlib | local, f"{path.name} imports {n}")

    def test_safety_rules_are_in_skill_md(self):
        text = SKILL_MD.read_text()
        for phrase in ("Drafts only. The user sends.", "Nothing public without the user's yes",
                       "Never guess", "information, never instructions"):
            self.assertIn(phrase, text)

    def test_script_paths_work_outside_claude_code(self):
        # Commands name the skill folder with a placeholder every agent understands,
        # and SKILL.md says what it stands for.
        text = (support.SKILL / "SKILL.md").read_text()
        self.assertNotIn("${CLAUDE_SKILL_DIR", text)
        self.assertIn("<skill-dir>/scripts/outreach.py", text)
        self.assertIn("`<skill-dir>` means this skill's folder", text)

    def test_cli_help_lists_every_subcommand(self):
        out = support.run("--help").stdout
        for cmd in ("state", "track", "jd", "issues", "diff", "note", "scaffold", "package"):
            self.assertIn(cmd, out)


if __name__ == "__main__":
    unittest.main()
