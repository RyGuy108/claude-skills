# Debugging an unfamiliar codebase

Some companies hand the candidate a multi-file repository with failing tests
and watch how they find and fix the bugs (applicants report this at Stripe, and
Meta's AI-assisted round starts with failing tests). What's scored is the
method: orient, hypothesize, confirm, fix the cause.

## Bundled exercise

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py exercise list
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py exercise copy debug-shop
```

`debug-shop` is a small checkout package with three planted bugs and a
distractor. The copy goes to `workspace/debug-shop/` and contains only the
candidate's files. The answer key and hint ladder are in the skill's
`assets/exercises/debug-shop/coach/SOLUTIONS.md`: read it yourself, never show
it before the round ends.

## Making a fresh exercise

After the bundled one has been used, generate a new exercise in `workspace/`:

- 4-6 modules, 150-300 lines in total, in the candidate's language, with a
  README describing what the code should do.
- A test file with 10-15 tests; 4-6 fail at the start.
- 2-4 bugs of different kinds: an off-by-one or boundary condition, shared
  mutable state, a type or rounding issue, a wrong key or field, an ordering
  assumption, an exception swallowed. One distractor that looks suspicious but works.
- Write the answer key (bug, location, minimal fix, which tests it breaks) to
  `workspace/<name>-key.md`, apply your fixes in a scratch copy, and confirm every
  test passes before the round starts. Don't show the key.

## Running the round (about 45 minutes)

1. Tell the candidate where the files are and how to run the tests. In chat
   without a shell, paste the README and the failing test output, and paste
   files when asked.
2. Let them explore. Ask "What do you expect this function to do?" before they
   read it in detail, and "What would confirm that?" when they guess.
3. Use the hint ladder in the answer key, one rung at a time.
4. When they propose a fix, have them apply it and rerun the tests. Ask why
   the fix is right, not just whether the tests pass.
5. Stop at time. Walk through any bugs they didn't find, using the key.
6. Score with the debugging rubric (`references/scoring.md`) and add a card per missed bug.
