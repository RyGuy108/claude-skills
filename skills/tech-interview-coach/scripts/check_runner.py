"""Child process for code_check.py. Loads solution files and runs one job.

Run as: python3 -I check_runner.py JOB.json
Prints a single JSON object as the last line of stdout. Comparing results is
left to the parent, so a solution can't tamper with its own verdict.
"""
from __future__ import annotations

import importlib.util
import json
import random
import sys
import time
import traceback


def load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def target(module, job):
    """Return a callable taking an args list. Supports plain functions,
    LeetCode's `class Solution` methods, and design problems given as ops."""
    if job.get("class"):
        cls = getattr(module, job["class"])

        def run_ops(ops):
            out, obj = [], None
            for name, *a in ops:
                if obj is None:
                    obj = cls(*a)
                    out.append(None)
                else:
                    out.append(getattr(obj, name)(*a))
            return out
        return lambda args: run_ops(args)
    name = job["function"]
    fn = getattr(module, name, None)
    if fn is None and hasattr(module, "Solution"):
        fn = getattr(module.Solution(), name)
    if fn is None:
        raise AttributeError(f"no function or Solution method named {name!r}")
    return lambda args: fn(*args)


def fresh(args):
    return json.loads(json.dumps(args))


def main() -> None:
    job = json.load(open(sys.argv[1]))
    result: dict = {"ok": True}
    try:
        sol = target(load(job["solution"], "candidate_solution"), job)
        mode = job["mode"]
        if mode == "cases":
            rows = []
            for case in job["cases"]:
                start = time.perf_counter()
                try:
                    got = sol(fresh(case["args"]))
                    rows.append({"got": got, "ms": round((time.perf_counter() - start) * 1000, 3)})
                except Exception as exc:  # the candidate's code raised
                    rows.append({"error": f"{type(exc).__name__}: {exc}"})
            result["rows"] = rows
        elif mode == "stress":
            ref = target(load(job["reference"], "reference_solution"), job)
            gen = load(job["generator"], "case_generator")
            rng = random.Random(job["seed"])
            pairs = []
            for _ in range(job["trials"]):
                args = gen.generate(rng)
                want = ref(fresh(args))
                try:
                    got = sol(fresh(args))
                except Exception as exc:
                    got = {"__error__": f"{type(exc).__name__}: {exc}"}
                pairs.append({"args": args, "got": got, "expected": want})
            result["pairs"] = pairs
        elif mode == "scale":
            gen = load(job["generator"], "case_generator")
            rng = random.Random(job["seed"])
            timings = []
            for n in job["sizes"]:
                args = gen.generate(rng, n)
                best = None
                for _ in range(job.get("repeats", 3)):
                    start = time.perf_counter()
                    sol(fresh(args))
                    took = time.perf_counter() - start
                    best = took if best is None else min(best, took)
                timings.append({"n": n, "seconds": best})
                if best > job.get("budget_seconds", 4):
                    break
            result["timings"] = timings
        else:
            raise ValueError(f"unknown mode {mode}")
    except Exception as exc:
        result = {"ok": False, "error": f"{type(exc).__name__}: {exc}",
                  "trace": traceback.format_exc(limit=4)}
    sys.stdout.write("\n" + json.dumps(result, default=repr) + "\n")


if __name__ == "__main__":
    main()
