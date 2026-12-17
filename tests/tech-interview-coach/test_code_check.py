import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
import code_check as cc

GOOD = '''
def merge(intervals):
    out = []
    for s, e in sorted(intervals):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out
'''
BUGGY = GOOD.replace("s <= out[-1][1]", "s < out[-1][1]")  # misses touching intervals
SLOW = '''
def merge(intervals):
    pts = sorted(intervals)
    changed = True
    while changed:
        changed = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                a, b = pts[i], pts[j]
                if b[0] <= a[1] and a[0] <= b[1]:
                    pts[i] = [min(a[0], b[0]), max(a[1], b[1])]
                    del pts[j]
                    changed = True
                    break
            if changed:
                break
    return sorted(pts)
'''
GEN = '''
def generate(rng, n=None):
    if n:
        return [[[i * 3, i * 3 + 1] for i in range(n)]]
    k = rng.randint(0, 6)
    out = []
    for _ in range(k):
        s = rng.randint(0, 10)
        out.append([s, s + rng.randint(0, 4)])
    return [out]
'''
LRU = '''
from collections import OrderedDict
class LRUCache:
    def __init__(self, capacity):
        self.cap, self.d = capacity, OrderedDict()
    def get(self, key):
        if key not in self.d:
            return -1
        self.d.move_to_end(key)
        return self.d[key]
    def put(self, key, value):
        self.d[key] = value
        self.d.move_to_end(key)
        if len(self.d) > self.cap:
            self.d.popitem(last=False)
'''
TESTS = {
    "function": "merge",
    "cases": [
        {"name": "example", "args": [[[1, 3], [2, 6], [8, 10]]], "expected": [[1, 6], [8, 10]]},
        {"name": "empty", "args": [[]], "expected": [], "hidden": True},
        {"name": "touching", "args": [[[1, 4], [4, 5]]], "expected": [[1, 5]], "hidden": True},
    ],
}


class CodeCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for name, src in {"good.py": GOOD, "buggy.py": BUGGY, "slow.py": SLOW, "gen.py": GEN, "lru.py": LRU}.items():
            (self.dir / name).write_text(src)

    def tearDown(self):
        self.tmp.cleanup()

    def test_equal_modes(self):
        self.assertTrue(cc.equal([[1, 2], [3]], [[3], [1, 2]], "unordered"))
        self.assertFalse(cc.equal([[2, 1]], [[1, 2]], "unordered"))
        self.assertTrue(cc.equal([[2, 1]], [[1, 2]], "unordered_deep"))
        self.assertTrue(cc.equal(0.1 + 0.2, 0.3, "float"))
        self.assertTrue(cc.equal([1, 0], [[0, 1], [1, 0]], "any_of"))
        self.assertTrue(cc.equal((1, 2), [1, 2]))

    def test_cases_hide_hidden_inputs(self):
        good = cc.run_cases(self.dir / "good.py", TESTS)
        self.assertEqual((good["passed"], good["total"]), (3, 3))
        bad = cc.run_cases(self.dir / "buggy.py", TESTS)
        self.assertEqual(bad["passed"], 2)
        failed = [r for r in bad["results"] if not r["passed"]][0]
        self.assertEqual(failed["name"], "touching")
        self.assertNotIn("args", failed)
        self.assertNotIn("expected", failed)

    def test_visible_failure_shows_input_and_error(self):
        tests = {"function": "merge", "cases": [{"name": "boom", "args": [None], "expected": []}]}
        res = cc.run_cases(self.dir / "good.py", tests)
        self.assertEqual(res["passed"], 0)
        self.assertIn("TypeError", json.dumps(res))

    def test_class_ops(self):
        tests = {"class": "LRUCache", "cases": [{"name": "lru", "args": [
            ["LRUCache", 2], ["put", 1, 1], ["put", 2, 2], ["get", 1], ["put", 3, 3], ["get", 2]],
            "expected": [None, None, None, 1, None, -1]}]}
        self.assertEqual(cc.run_cases(self.dir / "lru.py", tests)["passed"], 1)

    def test_timeout(self):
        (self.dir / "loop.py").write_text("def merge(x):\n    while True:\n        pass\n")
        res = cc.run_cases(self.dir / "loop.py", {"function": "merge", "cases": TESTS["cases"][:1]}, timeout=2)
        self.assertEqual(res["passed"], 0)
        self.assertIn("timed out", json.dumps(res))

    def test_stress_finds_small_counterexample(self):
        res = cc.stress(self.dir / "buggy.py", self.dir / "slow.py", self.dir / "gen.py", "merge", trials=300)
        self.assertGreater(res["failures"], 0)
        self.assertLessEqual(len(res["smallest_failing"]["args"][0]), 3)
        ok = cc.stress(self.dir / "good.py", self.dir / "slow.py", self.dir / "gen.py", "merge", trials=300)
        self.assertEqual(ok["failures"], 0)

    def test_scale_tells_linear_from_quadratic(self):
        fast = cc.scale(self.dir / "good.py", self.dir / "gen.py", "merge", sizes=[20000, 40000, 80000, 160000])
        self.assertLess(fast["exponent"], 1.5)
        slow = cc.scale(self.dir / "slow.py", self.dir / "gen.py", "merge", sizes=[300, 600, 1200, 2400])
        self.assertGreater(slow["exponent"], 1.6)

    def test_growth_exponent(self):
        timings = [{"n": n, "seconds": 1e-6 * n * n} for n in (1000, 2000, 4000, 8000)]
        self.assertAlmostEqual(cc.growth_exponent(timings), 2.0, places=2)
        self.assertIsNone(cc.growth_exponent([{"n": 10, "seconds": 1e-5}]))

    def test_stdin_command_cases(self):
        (self.dir / "echo_sum.py").write_text("import sys\nprint(sum(map(int, sys.stdin.read().split())))\n")
        tests = {"cases": [{"stdin": "1 2 3\n", "stdout": "6"}, {"stdin": "5\n", "stdout": "4", "hidden": True}]}
        res = cc.run_cmd_cases([sys.executable, str(self.dir / "echo_sum.py")], tests)
        self.assertEqual(res["passed"], 1)

    def test_cli_cmd_takes_one_quoted_string(self):
        (self.dir / "echo_sum.py").write_text("import sys\nprint(sum(map(int, sys.stdin.read().split())))\n")
        (self.dir / "io.json").write_text(json.dumps({"cases": [{"stdin": "2 2", "stdout": "4"}]}))
        res = support.coach_json("check", "cases", "--tests", str(self.dir / "io.json"),
                                 "--cmd", f"{shutil.which('python3') or sys.executable} -I {self.dir / 'echo_sum.py'}")
        self.assertEqual(res["passed"], 1)


if __name__ == "__main__":
    unittest.main()
