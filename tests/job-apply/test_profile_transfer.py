"""Moving a profile between surfaces: export a zip, import it in a fresh place
(chat on claude.ai has no disk of its own), and never write outside the profile."""
import tempfile
import unittest
import zipfile
from pathlib import Path

from support import FIXTURE, jobkit


class ProfileTransferTests(unittest.TestCase):
    def test_export_then_import_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp, "mine.zip")
            result = jobkit("profile", "export", "--out", str(archive))
            self.assertEqual(result.returncode, 0, result.stderr)
            with zipfile.ZipFile(archive) as z:
                self.assertIn("profile/profile.toml", z.namelist())
            dest = Path(tmp, "loaded")
            result = jobkit("profile", "import", str(archive), "--dest", str(dest), profile=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("profile.toml", "answers.toml", "hooks.md"):
                self.assertEqual((dest / name).read_bytes(), (FIXTURE / name).read_bytes())
            self.assertEqual(jobkit("profile", "check", profile=dest).returncode, 0)

    def test_import_takes_loose_attached_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp, "loaded")
            files = [str(FIXTURE / n) for n in ("profile.toml", "answers.toml", "hooks.md")]
            result = jobkit("profile", "import", *files, "--dest", str(dest), profile=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((dest / "hooks.md").is_file())

    def test_import_ignores_unknown_and_escaping_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp, "bad.zip")
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("profile/profile.toml", (FIXTURE / "profile.toml").read_text())
                z.writestr("../../escape.txt", "x")
                z.writestr("../resumes/../../hooks.md.sh", "x")
                z.writestr("profile/notes.txt", "x")
            dest = Path(tmp, "a", "b", "loaded")
            result = jobkit("profile", "import", str(archive), "--dest", str(dest), profile=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            written = sorted(p.relative_to(Path(tmp)).as_posix() for p in Path(tmp).rglob("*") if p.is_file())
            self.assertEqual(written, ["a/b/loaded/profile.toml", "bad.zip"])

    def test_import_refuses_to_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp, "loaded")
            jobkit("profile", "import", str(FIXTURE / "profile.toml"), "--dest", str(dest), profile=None)
            again = jobkit("profile", "import", str(FIXTURE / "profile.toml"), "--dest", str(dest), profile=None)
            self.assertEqual(again.returncode, 1)
            forced = jobkit("profile", "import", str(FIXTURE / "profile.toml"), "--dest", str(dest), "--force", profile=None)
            self.assertEqual(forced.returncode, 0, forced.stderr)

    def test_import_without_profile_toml_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = jobkit("profile", "import", str(FIXTURE / "hooks.md"), "--dest", str(Path(tmp, "x")), profile=None)
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
