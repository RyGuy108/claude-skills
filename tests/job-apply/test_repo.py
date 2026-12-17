"""Repository guarantees: the private profile can't be committed, the
template works, the skill files are well-formed, packaging is correct."""
import json
import re
import subprocess
import tempfile
import tomllib
import unittest
import zipfile
from pathlib import Path

from support import FIXTURE, REPO, SKILL, jobkit
from profile_store import PLACEHOLDER, TEMPLATE_DIR, Profile


def ignored(path: str) -> bool:
    return subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", "--no-index", path]).returncode == 0


class GitignoreTests(unittest.TestCase):
    def test_private_profile_and_outputs_are_ignored(self):
        for path in ("profile/profile.toml", "profile/answers.toml", "profile/hooks.md", "profile/resumes/cv.pdf",
                     "profile/applications.csv", "profile/output/2026-12-07-mockco/resume.pdf",
                     "skills/job-apply/profile/profile.toml", "dist/job-apply.zip"):
            self.assertTrue(ignored(path), f"{path} must be git-ignored")

    def test_template_and_fixtures_are_not_ignored(self):
        for path in ("skills/job-apply/assets/profile-template/profile.toml", "tests/fixtures/jordan/profile.toml",
                     "skills/job-apply/SKILL.md"):
            self.assertFalse(ignored(path), f"{path} must be committable")


class NoPersonalDataTests(unittest.TestCase):
    """Whoever installs the plugin gets a blank slate: the only profiles in the
    repo are the empty template and the fictional test persona."""

    def tracked(self) -> list[str]:
        out = subprocess.run(["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True, check=True)
        return out.stdout.split()

    def test_only_template_and_fictional_profiles_are_tracked(self):
        for path in self.tracked():
            if Path(path).name == "profile.toml" and "profile-template" not in path:
                first = (REPO / path).read_text().splitlines()[0]
                self.assertTrue(first.startswith("# Fictional test persona"), f"{path} looks like a real profile")

    def test_no_resumes_logs_or_bundles_are_tracked(self):
        for path in self.tracked():
            self.assertFalse(path.startswith(("profile/", "skills/job-apply/profile/")), path)
            self.assertNotIn(Path(path).suffix.lower(), {".pdf", ".docx", ".doc", ".zip", ".csv"}, path)

    def test_template_contact_details_are_blank(self):
        contact = tomllib.loads((TEMPLATE_DIR / "profile.toml").read_text())["contact"]
        for key, value in contact.items():
            self.assertTrue(not value or PLACEHOLDER.fullmatch(str(value)), f"template contact.{key} = {value!r}")


class TemplateTests(unittest.TestCase):
    def test_template_parses_and_flags_its_placeholders(self):
        errors, warnings, _ = Profile.load(TEMPLATE_DIR).check()
        self.assertEqual(errors, [])
        self.assertTrue(any("contact.name still has a placeholder" in w for w in warnings))

    def test_every_template_placeholder_is_detected(self):
        # A missed placeholder is neither warned about nor blocked, and could be printed on a resume.
        text = "".join(path.read_text() for path in TEMPLATE_DIR.glob("*.toml"))
        tokens = set(re.findall(r"<[^<>\n]+>", text))
        self.assertIn("<CITY, STATE>", tokens)
        self.assertEqual(sorted(t for t in tokens if not PLACEHOLDER.fullmatch(t)), [])

    def test_fixture_profile_is_complete(self):
        errors, warnings, _ = Profile.load(FIXTURE).check()
        self.assertEqual((errors, warnings), ([], []))

    def test_init_copies_the_template_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp, "profile")
            first = jobkit("profile", "init", "--dest", str(dest), profile=None)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertTrue((dest / "hooks.md").is_file() and (dest / "resumes").is_dir())
            again = jobkit("profile", "init", "--dest", str(dest), profile=None)
            self.assertEqual(again.returncode, 1)

    def test_profile_flag_works_after_the_subcommand_too(self):
        # Agents naturally write `jobkit.py trace draft.md --profile DIR`; that must not be rejected.
        for args in (("profile", "check", "--profile", str(FIXTURE)),
                     ("log", "list", "--profile", str(FIXTURE)),
                     ("resume", "build", "--profile", str(FIXTURE), "missing-plan.json", "--out-dir", "x")):
            result = jobkit(*args, profile=None)
            self.assertNotIn("unrecognized arguments", result.stderr, args)
        self.assertEqual(jobkit("profile", "check", "--profile", str(FIXTURE), profile=None).returncode, 0)

    def test_check_reports_missing_contact_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "profile.toml").write_text('[contact]\nname = "A"\n[[projects]]\nid = "x"\nname = "X"\n')
            result = jobkit("profile", "check", profile=Path(tmp))
        self.assertEqual(result.returncode, 1)
        self.assertIn("contact.email is empty", result.stdout)


class SkillFileTests(unittest.TestCase):
    def test_frontmatter_and_references(self):
        text = (SKILL / "SKILL.md").read_text()
        front = re.match(r"^---\n(.*?)\n---\n", text, re.S)[1]
        fields = dict(line.split(": ", 1) for line in front.splitlines())
        self.assertEqual(fields["name"], "job-apply")
        self.assertLessEqual(len(fields["description"]), 1024)
        self.assertNotIn("<", fields["description"])
        self.assertLess(len(text.splitlines()), 500)
        pointed_to = set(re.findall(r"`(references/[^`]+)`", text))
        on_disk = {f"references/{ref.name}" for ref in (SKILL / "references").glob("*.md")}
        self.assertEqual(pointed_to, on_disk)

    def test_eval_cases_are_loadable(self):
        cases = [p for p in (SKILL / "evals").iterdir() if p.is_dir()]
        self.assertGreaterEqual(len(cases), 3)
        for case in cases:
            self.assertTrue((case / "prompt.md").read_text().startswith("---\n"), case.name)
            meta = dict(line.split(":", 1) for line in (case / "case.yaml").read_text().splitlines()
                        if re.match(r"[a-z_]+:", line))
            meta = {key: value.strip().strip('"') for key, value in meta.items()}
            self.assertEqual(meta["name"], case.name)
            self.assertEqual(meta["schema_version"], "1.1")
            self.assertTrue(list((case / "graders").glob("*.md")), case.name)
            for toml_file in (case / "files").rglob("*.toml"):
                tomllib.loads(toml_file.read_text())


class PackageTests(unittest.TestCase):
    def test_package_excludes_evals_and_includes_profile_only_on_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp, "plain.zip")
            jobkit("package", "--out", str(plain), profile=None)
            with zipfile.ZipFile(plain) as archive:
                names = archive.namelist()
            self.assertIn("job-apply/SKILL.md", names)
            self.assertIn("job-apply/scripts/jobkit.py", names)
            self.assertFalse(any("/evals/" in n or "__pycache__" in n or "/profile/" in n for n in names))

            bundled = Path(tmp, "bundled.zip")
            result = jobkit("package", "--with-profile", "--out", str(bundled))
            self.assertEqual(result.returncode, 0, result.stderr)
            with zipfile.ZipFile(bundled) as archive:
                names = archive.namelist()
            self.assertIn("job-apply/profile/profile.toml", names)
            self.assertIn("job-apply/profile/hooks.md", names)


class PluginManifestTests(unittest.TestCase):
    def test_skill_is_listed_in_the_shared_marketplace(self):
        # Customize > Plugins (claude.ai, desktop, Chrome) and `/plugin` list the skill from this repo's marketplace.
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
        self.assertTrue(market["name"] and market["owner"]["name"])
        [entry] = [p for p in market["plugins"] if p["name"] == "job-apply"]
        self.assertEqual((entry["source"], entry["skills"]), ("./", ["./skills/job-apply"]))
        self.assertTrue((SKILL / "SKILL.md").is_file())
        self.assertFalse((REPO / "bin").exists(), "a top-level bin/ stops claude.ai and Cowork installing the plugin")


if __name__ == "__main__":
    unittest.main()
