"""Run a candidate's code instead of judging it by eye.

Three checks, each in a separate process with a time limit:

* ``cases``  - run listed test cases (visible and hidden) and compare results
* ``stress`` - compare against a reference solution on many random inputs and
               report the smallest input that breaks the candidate's code
* ``scale``  - time the code on growing inputs and estimate how it grows

Python solutions are imported directly. Any other language can be checked with
``cases`` through ``--cmd``: each case's ``stdin`` is piped in and its ``stdout``
compared.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

RUNNER = Path(__file__).with_name("check_runner.py")


# ---------- comparison ----------

def _canon(value, unordered: bool):
    if isinstance(value, tuple):
        value = list(value)
    if isinstance(value, list):
        items = [_canon(v, unordered) for v in value]
        if unordered:
            items.sort(key=lambda v: json.dumps(v, sort_keys=True, default=repr))
        return items
    if isinstance(value, dict):
        return {str(k): _canon(v, unordered) for k, v in value.items()}
    return value


def equal(got, want, compare: str = "exact", tol: float = 1e-6) -> bool:
    if compare == "any_of":
        return any(equal(got, w, "exact") for w in want)
    if compare == "float":
        if isinstance(want, (int, float)) and isinstance(got, (int, float)):
            return math.isclose(got, want, rel_tol=tol, abs_tol=tol)
        if isinstance(want, list) and isinstance(got, (list, tuple)) and len(got) == len(want):
            return all(equal(g, w, "float", tol) for g, w in zip(got, want))
        return got == want
    unordered = compare in ("unordered", "unordered_deep")
    if compare == "unordered" and isinstance(want, list) and isinstance(got, (list, tuple)):
        # Order of the outer list doesn't matter; inner lists keep their order.
        key = lambda v: json.dumps(_canon(v, False), sort_keys=True, default=repr)  # noqa: E731
        return sorted(map(key, got)) == sorted(map(key, want))
    return _canon(got, unordered) == _canon(want, unordered)


# ---------- running ----------

def _run_job(job: dict, timeout: float) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        job_path = Path(tmp, "job.json")
        job_path.write_text(json.dumps(job))
        try:
            proc = subprocess.run([sys.executable, "-I", str(RUNNER), str(job_path)],
                                  capture_output=True, text=True, timeout=timeout, cwd=tmp)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"timed out after {timeout:g}s (infinite loop or too slow)"}
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return {"ok": False, "error": (proc.stderr.strip() or "no output")[-2000:]}
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return {"ok": False, "error": (proc.stderr.strip() or lines[-1])[-2000:]}


def load_tests(path: Path) -> dict:
    spec = json.loads(path.read_text())
    if "cases" not in spec or not isinstance(spec["cases"], list):
        raise ValueError("tests file needs a 'cases' list")
    return spec


def run_cases(solution: Path, tests: dict, timeout: float = 10) -> dict:
    job = {"mode": "cases", "solution": str(solution.resolve()), "cases": tests["cases"],
           "function": tests.get("function"), "class": tests.get("class")}
    raw = _run_job(job, timeout)
    if not raw.get("ok"):
        return {"passed": 0, "total": len(tests["cases"]), "error": raw.get("error"), "results": []}
    compare = tests.get("compare", "exact")
    results = []
    for case, row in zip(tests["cases"], raw["rows"]):
        name = case.get("name", f"case {len(results) + 1}")
        hidden = bool(case.get("hidden"))
        if "error" in row:
            ok, got = False, row["error"]
        else:
            got = row["got"]
            ok = equal(got, case["expected"], case.get("compare", compare))
        entry = {"name": name, "passed": ok, "hidden": hidden, "ms": row.get("ms")}
        if not ok and not hidden:
            entry.update(args=case["args"], expected=case["expected"], got=got)
        elif not ok:
            entry["got_type"] = type(got).__name__
        results.append(entry)
    return {"passed": sum(r["passed"] for r in results), "total": len(results), "results": results}


def run_cmd_cases(cmd: list[str], tests: dict, timeout: float = 10) -> dict:
    results = []
    for i, case in enumerate(tests["cases"], start=1):
        name = case.get("name", f"case {i}")
        try:
            proc = subprocess.run(cmd, input=case.get("stdin", ""), capture_output=True, text=True,
                                  timeout=timeout)
            out = proc.stdout
            ok = proc.returncode == 0 and out.split() == str(case["stdout"]).split()
            got = out if proc.returncode == 0 else f"exit {proc.returncode}: {proc.stderr[-500:]}"
        except subprocess.TimeoutExpired:
            ok, got = False, f"timed out after {timeout:g}s"
        entry = {"name": name, "passed": ok, "hidden": bool(case.get("hidden"))}
        if not ok and not entry["hidden"]:
            entry.update(stdin=case.get("stdin", ""), expected=case["stdout"], got=got)
        results.append(entry)
    return {"passed": sum(r["passed"] for r in results), "total": len(results), "results": results}


def stress(solution: Path, reference: Path, generator: Path, function: str | None = None,
           cls: str | None = None, trials: int = 300, seed: int = 0, compare: str = "exact",
           timeout: float = 30) -> dict:
    job = {"mode": "stress", "solution": str(solution.resolve()), "reference": str(reference.resolve()),
           "generator": str(generator.resolve()), "function": function, "class": cls,
           "trials": trials, "seed": seed}
    raw = _run_job(job, timeout)
    if not raw.get("ok"):
        return {"trials": 0, "failures": None, "error": raw.get("error")}
    # A reference returns one answer, so "any_of" (a list of acceptable answers) means exact here.
    compare = "exact" if compare == "any_of" else compare
    bad = [p for p in raw["pairs"] if not equal(p["got"], p["expected"], compare)]
    smallest = min(bad, key=lambda p: len(json.dumps(p["args"], default=repr))) if bad else None
    return {"trials": len(raw["pairs"]), "failures": len(bad), "smallest_failing": smallest}


def growth_exponent(timings: list[dict]) -> float | None:
    """Least-squares slope of log(time) against log(n), ignoring timings under 1 ms."""
    pts = [(math.log(t["n"]), math.log(t["seconds"])) for t in timings if t["seconds"] > 1e-3 and t["n"] > 0]
    if len(pts) < 2:
        return None
    mx = sum(x for x, _ in pts) / len(pts)
    my = sum(y for _, y in pts) / len(pts)
    den = sum((x - mx) ** 2 for x, _ in pts)
    return None if den == 0 else sum((x - mx) * (y - my) for x, y in pts) / den


def describe_growth(k: float | None) -> str:
    if k is None:
        return "too fast to measure at these sizes"
    if k < 0.5:
        return "about constant or logarithmic"
    if k < 1.25:
        return "about linear (n or n log n)"
    if k < 1.75:
        return "between n log n and n^2; check with larger sizes"
    if k < 2.5:
        return "about quadratic (n^2)"
    return f"steeper than quadratic (about n^{k:.1f})"


def scale(solution: Path, generator: Path, function: str | None = None, cls: str | None = None,
          sizes: list[int] | None = None, seed: int = 0, timeout: float = 60) -> dict:
    sizes = sizes or [1000, 2000, 4000, 8000, 16000, 32000]
    job = {"mode": "scale", "solution": str(solution.resolve()), "generator": str(generator.resolve()),
           "function": function, "class": cls, "sizes": sizes, "seed": seed}
    raw = _run_job(job, timeout)
    if not raw.get("ok"):
        return {"error": raw.get("error")}
    k = growth_exponent(raw["timings"])
    return {"timings": raw["timings"], "exponent": None if k is None else round(k, 2),
            "growth": describe_growth(k)}
