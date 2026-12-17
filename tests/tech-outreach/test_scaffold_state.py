import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import support  # puts scripts/ on sys.path; keep first
import scaffold


class ScaffoldTests(unittest.TestCase):
    def test_generated_project_passes_its_own_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "rate-index"
            r = support.run_json("scaffold", "rate-index", "--dest", str(dest), "--description",
                                 "Lane rates from sparse quotes", "--author", "Ada Lovelace")
            self.assertEqual(r["package"], "rateindex")
            for f in ("pyproject.toml", "README.md", "LICENSE", ".gitignore", ".github/workflows/test.yml",
                      "rateindex/cli.py", "tests/test_cli.py", "examples/README.md"):
                self.assertTrue((dest / f).is_file(), f)
            leftover = [p for p in dest.rglob("*") if p.is_file() and "{{" in p.read_text().replace("${{", "")]
            self.assertEqual(leftover, [])
            self.assertIn("Ada Lovelace", (dest / "LICENSE").read_text())
            proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                                  cwd=dest, capture_output=True, text=True, timeout=120)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = subprocess.run([sys.executable, "-m", "rateindex.cli", "--version"], cwd=dest,
                                  capture_output=True, text=True, timeout=60)
            self.assertIn("0.1.0", proc.stdout)

    def test_refuses_bad_names_and_non_empty_dest(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                scaffold.scaffold("Bad Name", Path(tmp) / "x", "d", "a")
            (Path(tmp) / "full").mkdir()
            (Path(tmp) / "full" / "keep.txt").write_text("x")
            with self.assertRaises(FileExistsError):
                scaffold.scaffold("ok-name", Path(tmp) / "full", "d", "a")
            self.assertEqual((Path(tmp) / "full" / "keep.txt").read_text(), "x")


class StateTests(unittest.TestCase):
    def test_init_export_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, other = Path(tmp) / "a", Path(tmp) / "b"
            support.run_json("state", "init", home=home)
            support.run_json("track", "add", "--company", "Jog", home=home)
            z = Path(tmp) / "s.zip"
            support.run_json("state", "export", "--file", str(z), home=home)
            r = support.run_json("state", "import", "--file", str(z), home=other)
            self.assertEqual(sorted(r["restored"]), ["profile.md", "targets.json"])
            self.assertEqual(support.run_json("track", "list", home=other)["targets"][0]["id"], "jog")
            proc = support.run("state", "import", "--file", str(z), home=other)
            self.assertIn("--overwrite", proc.stdout)

    def test_import_ignores_unknown_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = Path(tmp) / "evil.zip"
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("../escape.txt", "x")
                zf.writestr("profile.md", "# me")
            r = support.run_json("state", "import", "--file", str(z), home=Path(tmp) / "h")
            self.assertEqual(r["restored"], ["profile.md"])
            self.assertFalse((Path(tmp) / "escape.txt").exists())

    def test_env_home(self):
        import os
        import state_store
        old = os.environ.get("TECH_OUTREACH_HOME")
        os.environ["TECH_OUTREACH_HOME"] = "/tmp/x-outreach"
        try:
            self.assertEqual(state_store.resolve_home(None), Path("/tmp/x-outreach"))
            self.assertEqual(state_store.resolve_home("/y"), Path("/y"))
        finally:
            if old is None:
                os.environ.pop("TECH_OUTREACH_HOME")
            else:
                os.environ["TECH_OUTREACH_HOME"] = old

    def test_read_only_home_explains_fix(self):
        import contextlib
        import errno
        import io
        import json
        from unittest import mock
        import outreach
        err = OSError(errno.EROFS, "Read-only file system", "/root/.tech-outreach")
        buf = io.StringIO()
        with mock.patch.object(outreach.state_store, "init", side_effect=err), contextlib.redirect_stdout(buf):
            code = outreach.main(["--home", "/root/.tech-outreach", "state", "init"])
        self.assertEqual(code, 2)
        self.assertIn("--home .tech-outreach", json.loads(buf.getvalue())["error"])


class PackageTests(unittest.TestCase):
    def test_zip_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "t.zip"
            r = support.run_json("package", "--out", str(dest))
            self.assertGreater(r["files"], 20)
            with zipfile.ZipFile(dest) as zf:
                names = zf.namelist()
            self.assertTrue(all(n.startswith("tech-outreach/") for n in names))
            for needed in ("SKILL.md", "scripts/outreach.py", "references/outreach.md",
                           "assets/state-template/profile.md", "assets/project-template/pyproject.toml"):
                self.assertIn(f"tech-outreach/{needed}", names)
            self.assertFalse(any(n.endswith(".pyc") for n in names))


if __name__ == "__main__":
    unittest.main()
