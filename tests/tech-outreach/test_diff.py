import unittest

import support  # puts scripts/ on sys.path; keep first
import diffcheck

SMALL = """diff --git a/src/profile.py b/src/profile.py
--- a/src/profile.py
+++ b/src/profile.py
@@ -1,3 +1,5 @@
 def compare(a, b):
-    return a - b
+    if a.config != b.config:
+        return None
+    return a - b
diff --git a/tests/test_profile.py b/tests/test_profile.py
--- a/tests/test_profile.py
+++ b/tests/test_profile.py
@@ -1,2 +1,4 @@
+def test_mismatch():
+    assert compare(A, B) is None
"""

MESSY = """diff --git a/src/app.js b/src/app.js
--- a/src/app.js
+++ b/src/app.js
@@ -1,3 +1,4 @@
-const x = 1;
+const x = 1;   
+console.log('here')
+// Added this function to fix the bug
diff --git a/package-lock.json b/package-lock.json
--- a/package-lock.json
+++ b/package-lock.json
@@ -1 +1 @@
-{}
+{"a": 1}
diff --git a/dist/app.min.js b/dist/app.min.js
--- a/dist/app.min.js
+++ b/dist/app.min.js
@@ -1 +1 @@
-a
+b
"""


class DiffTests(unittest.TestCase):
    def test_small_clean_diff(self):
        r = diffcheck.check(SMALL)
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["files"], r["added"], r["removed"]), (2, 5, 1))
        self.assertTrue(r["tests_touched"])
        self.assertEqual(r["warnings"], [])

    def test_messy_diff(self):
        r = diffcheck.check(MESSY)
        self.assertFalse(r["ok"])
        text = " | ".join(r["errors"] + r["warnings"])
        for needle in ("generated or vendored", "lockfile", "whitespace", "debug leftover", "narrates", "no test file"):
            self.assertIn(needle, text)

    def test_budget(self):
        big = "diff --git a/a.py b/a.py\n" + "".join(f"+line {i}\n" for i in range(200))
        r = diffcheck.check(big, max_lines=150)
        self.assertTrue(any("budget" in e for e in r["errors"]))
        self.assertTrue(diffcheck.check(big, max_lines=500)["ok"])

    def test_empty(self):
        self.assertFalse(diffcheck.check("")["ok"])

    def test_cli_exit_code(self):
        self.assertEqual(support.run("diff", "check", stdin=SMALL).returncode, 0)
        self.assertEqual(support.run("diff", "check", stdin=MESSY).returncode, 1)


if __name__ == "__main__":
    unittest.main()
