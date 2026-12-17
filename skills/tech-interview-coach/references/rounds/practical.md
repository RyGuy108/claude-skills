# Practical coding in stages

A practical round asks for working code on a realistic task (parse requests,
replay a log, build a small API client) and adds requirements as the candidate
finishes each part. Applicants describe this at Stripe; it rewards clean,
extensible code and steady progress more than clever algorithms.

## Bundled exercise

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py exercise copy practical-event-replay --stage 1
```

Four stages: balances from JSON lines, then duplicates and ordering, then
overdrafts and transfers, then history queries. Unlock the next stage only when
the current tests pass:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py exercise copy practical-event-replay --stage 2
```

The candidate's own `replayer.py` is never overwritten; stage specs and tests are
added. Coach notes, timings and the stage 4 discussion answer are in
`assets/exercises/practical-event-replay/coach/NOTES.md` (don't show them).

## Making a fresh one

Write a task with 3-4 stages in `workspace/`:
- Stage 1 is small and clearly specified with a JSON or text input.
- Each later stage adds one real-world wrinkle: bad input, duplicates,
  out-of-order data, a new record type, a query over history, rate limits, retries.
- Each stage has a short spec and its own tests; earlier tests keep running.
- One stage ends with a design question without tests (scale, storage, failure).
- Write a reference solution and confirm every stage's tests pass on it before starting.

## Running it (about 60 minutes)

1. Give stage 1's spec and tests. Start the clock.
2. Answer clarifying questions as a teammate would.
3. When the tests pass, ask for a one-line summary of their design, then unlock the next stage.
4. If they rewrite earlier code, ask whether it was planned. A deliberate,
   explained rewrite is fine; a forced one is a design note.
5. Stop at time, and use the last minutes for the design question even if a
   coding stage is unfinished, as real rounds do.
6. Score with the practical rubric (`references/scoring.md`).
