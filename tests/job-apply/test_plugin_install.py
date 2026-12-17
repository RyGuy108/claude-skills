"""A plugin install lives in a cache that is replaced on every update, so the
profile must be created and found outside it."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import SKILL


class PluginInstallTests(unittest.TestCase):
    def test_init_outside_a_git_checkout_writes_to_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp, "cache", "job-apply", "abc123")
            shutil.copytree(SKILL, cache / "skills" / "job-apply", ignore=shutil.ignore_patterns("__pycache__"))
            home_profile = Path(tmp, "home", ".job-apply", "profile")
            env = {k: v for k, v in os.environ.items() if k != "JOB_APPLY_PROFILE"} | {"HOME": str(Path(tmp, "home"))}
            script = cache / "skills" / "job-apply" / "scripts" / "jobkit.py"

            def run(*args):
                return subprocess.run([sys.executable, str(script), *args], env=env, capture_output=True, text=True)

            result = run("profile", "init")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((home_profile / "profile.toml").is_file())
            self.assertFalse((cache / "profile").exists())
            self.assertIn(str(home_profile), run("profile", "check").stdout)


if __name__ == "__main__":
    unittest.main()
