# Spaced review of weak spots

The original coach revisits weaknesses at the end of a session. This skill
schedules them: every miss becomes a card that comes back after 1, 3, 7, 14 and
30 days, until the candidate solves it cleanly from the last box.

## Adding cards

Add a card for every miss in any round, with a title someone could act on and
a one-line note on what went wrong:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py review add --kind coding \
  --title "Merge intervals: touching intervals" --note "used < instead of <= when merging" \
  --source "drill 2026-12-12" --tags intervals,sorting
```

Kinds: coding, debugging, practical, design, decomposition, learning, quant,
behavioral, product, concept, other. Adding a title that already has an active
card sends it back to box 1 instead of duplicating it.

What counts as a miss: a failed hidden case, a hint past rung 2, a wrong
complexity claim, a probability question answered wrong or skipped when it
should have been answered, a behavioral answer scoring 2 or below on any
dimension, a design trade-off they couldn't explain.

## review

1. `coach.py review due --limit 5` (more if they have time).
2. For each card, give a fresh version of the item, not the same text: a new
   problem with the same pattern, a new number set with the same trick, the
   same story asked from a different angle. The goal is the skill, not
   remembering one answer.
3. Grade it: `clean` (solved without hints in reasonable time), `shaky`
   (solved with one hint or slowly; keeps its box), `miss` (back to box 1).

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/coach.py review grade --id R004 --grade clean
   ```

4. When nothing is due, say when the next card is due and suggest new material.

Cards retire after a clean solve from box 5. Mention it when one does; it's
real progress and worth a line.
