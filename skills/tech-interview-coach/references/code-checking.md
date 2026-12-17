# Running the candidate's code

Judging code by reading it is where coaching goes wrong most often: a solution
that looks right fails on an empty input, or one that looks slow is fine. Run it.

## Where code runs

- Wherever a shell or code execution is available (Claude Code, Codex, claude.ai
  or ChatGPT with code execution on): write the candidate's code to `workspace/`
  and run the checks below.
- If code can't run here, trace two inputs by hand (one normal, one edge case),
  and label the verdict "not run, traced by hand, medium confidence".

## Tests

Before the candidate codes, write a tests file in `workspace/` (they see the
visible cases, never the hidden ones):

```json
{
  "function": "merge_intervals",
  "compare": "exact",
  "cases": [
    {"name": "example", "args": [[[1, 3], [2, 6], [8, 10]]], "expected": [[1, 6], [8, 10]]},
    {"name": "empty", "args": [[]], "expected": [], "hidden": true},
    {"name": "touching", "args": [[[1, 4], [4, 5]]], "expected": [[1, 5]], "hidden": true}
  ]
}
```

- `function` is a top-level function or a method of LeetCode's `class Solution`.
- Design problems use `"class": "LRUCache"` and LeetCode-style ops as the args:
  `{"args": [["LRUCache", 2], ["put", 1, 1], ["get", 1]], "expected": [null, null, 1]}`.
- `compare`: `exact`, `unordered` (outer list order doesn't matter), `unordered_deep`, `float`, or `any_of` (expected is a list of acceptable answers).
- Hidden cases should cover: empty and single-element input, duplicates,
  negatives and zero, already-sorted and reverse-sorted input, the largest
  allowed size, and the problem's own trap (overflow, ties, cycles).
  Aim for 3 visible and 6-10 hidden.

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py check cases --solution workspace/sol.py --tests workspace/tests.json
```

Failed visible cases show the input, expected and actual output. Failed hidden
cases show only that they failed, so you can hint at the category ("think about
inputs where two intervals only touch") without leaking the case.

## Stress test against a reference

When all cases pass, find what the cases missed. Write your own brute-force
reference (`workspace/ref.py`, obviously correct, can be slow) and a generator
(`workspace/gen.py` with `def generate(rng): return [args...]` using small random
inputs), then:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py check stress --solution workspace/sol.py \
  --reference workspace/ref.py --generator workspace/gen.py --function merge_intervals --trials 300
```

When a problem has several valid answers (any pair that sums to the target),
make the reference return the same one the problem asks for, or compare with
`unordered`; otherwise a correct solution shows up as a failure.

It reports how many trials disagree and the smallest failing input. Show that
input as the next follow-up question: "What does your code return for this?"

## Complexity check

To check a complexity claim, give the generator a size argument,
`def generate(rng, n=None)`, that builds an input of size `n` when `n` is set
(the same function serves the stress test with `n` left out), then:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py check scale --solution workspace/sol.py \
  --generator workspace/gen.py --function merge_intervals --sizes 2000,4000,8000,16000,32000
```

It times growing inputs and estimates the growth (about linear, about
quadratic, ...). Compare it with what the candidate said. Timing is noisy: treat
it as a prompt for discussion ("your claim was n log n; doubling n roughly
quadrupled the time. Where's the nested work?"), not as proof.

## Other languages

For Java, C++, JavaScript or others, have the solution read stdin and print the
answer, compile it if needed, and use `--cmd` with cases that give `stdin` and
`stdout`:

```bash
javac -d workspace workspace/Main.java
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py check cases --tests workspace/io-tests.json --cmd "java -cp workspace Main"
```

If the compiler isn't installed, say so and fall back to tracing by hand.

## Reporting results

- Report pass counts and what failed, then ask the candidate why before
  explaining. Debugging their own failure is part of the practice.
- A timeout on a case usually means an infinite loop or a much slower
  algorithm than claimed; say which you suspect and why.
- Record the result in the round's score (`references/scoring.md`): correctness
  comes from these runs, not from reading.
