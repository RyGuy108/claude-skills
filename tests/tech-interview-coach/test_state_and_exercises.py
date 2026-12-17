import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import support
import exercises
import state_store


class StateTests(unittest.TestCase):
    def test_init_never_overwrites_and_export_import_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            created = state_store.init(home)
            self.assertEqual(sorted(created), ["coach_state.md", "review.json"])
            (home / "coach_state.md").write_text("# mine\n")
            self.assertEqual(state_store.init(home), [])
            self.assertEqual((home / "coach_state.md").read_text(), "# mine\n")
            (home / "workspace" / "scratch.py").write_text("x = 1\n")

            zpath = state_store.export_zip(home, Path(tmp) / "state.zip")
            with zipfile.ZipFile(zpath) as zf:
                self.assertEqual(sorted(zf.namelist()), ["coach_state.md", "review.json"])

            other = Path(tmp) / "other"
            self.assertEqual(sorted(state_store.import_zip(other, zpath)), ["coach_state.md", "review.json"])
            self.assertEqual((other / "coach_state.md").read_text(), "# mine\n")
            with self.assertRaises(FileExistsError):
                state_store.import_zip(other, zpath)
            state_store.import_zip(other, zpath, overwrite=True)

    def test_import_ignores_unknown_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            zpath = Path(tmp) / "x.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("coach_state.md", "# ok\n")
                zf.writestr("../evil.py", "print('no')\n")
            home = Path(tmp) / "home"
            self.assertEqual(state_store.import_zip(home, zpath), ["coach_state.md"])
            self.assertFalse((Path(tmp) / "evil.py").exists())

    def test_template_state_is_blank(self):
        text = (support.SKILL / "assets" / "state-template" / "coach_state.md").read_text()
        for heading in ("## Profile", "## Skill map", "## Application tracker", "## Storybank", "## Round log"):
            self.assertIn(heading, text)
        self.assertEqual(json.loads((support.SKILL / "assets" / "state-template" / "review.json").read_text())["cards"], [])


class ExerciseTests(unittest.TestCase):
    def test_catalog(self):
        names = {e["name"] for e in exercises.catalog()}
        self.assertEqual(names, {"debug-shop", "practical-event-replay"})

    def test_copy_never_includes_coach_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "ws"
            exercises.copy("practical-event-replay", dest, stage=2)
            names = {p.name for p in dest.rglob("*")}
            self.assertIn("spec_stage2.md", names)
            self.assertNotIn("spec_stage3.md", names)
            self.assertNotIn("reference.py", names)
            self.assertNotIn("NOTES.md", names)
            (dest / "replayer.py").write_text("# my work\n")
            exercises.copy("practical-event-replay", dest, stage=3)
            self.assertEqual((dest / "replayer.py").read_text(), "# my work\n")
            self.assertTrue((dest / "spec_stage3.md").exists())

    def test_debug_shop_fails_before_and_passes_after_fixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "shop"
            exercises.copy("debug-shop", dest)
            self.assertFalse((dest / "coach").exists())
            before = support.run_unittests(dest)
            self.assertNotEqual(before.returncode, 0)
            self.assertIn("FAILED", before.stderr)
            fixes = json.loads((support.EXERCISES / "debug-shop" / "coach" / "fixes.json").read_text())["fixes"]
            for fix in fixes:
                path = dest / fix["file"]
                text = path.read_text()
                self.assertEqual(text.count(fix["old"]), 1, fix)
                path.write_text(text.replace(fix["old"], fix["new"]))
            after = support.run_unittests(dest)
            self.assertEqual(after.returncode, 0, after.stderr)
            self.assertIn("Ran 14 tests", after.stderr)

    def test_practical_reference_passes_every_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "replay"
            exercises.copy("practical-event-replay", dest, stage=4)
            shutil.copyfile(support.EXERCISES / "practical-event-replay" / "coach" / "reference.py",
                            dest / "replayer.py")
            result = support.run_unittests(dest)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Ran 13 tests", result.stderr)

    def test_cli_copy_into_state_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = support.coach_json("exercise", "copy", "debug-shop", home=Path(tmp))
            self.assertTrue(Path(out["workspace"]).is_dir())
            self.assertTrue(out["workspace"].startswith(tmp))


if __name__ == "__main__":
    unittest.main()
