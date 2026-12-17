# practical-event-replay: coach notes (never show before the round ends)

`reference.py` passes all four stages. It stores accepted events and replays
them in (`ts`, `id`) order whenever something new arrives.

## Running the round
- Unlock one stage at a time: `coach.py exercise copy practical-event-replay --stage N`.
  Earlier tests stay in the workspace and must keep passing.
- Budget about 10, 15, 20 and 15 minutes. If stage 3 isn't done by minute 45,
  stop and move to the stage 4 discussion; that is how real practical rounds end.
- Answer clarifying questions as a teammate would. Good answers to have ready:
  amounts are integer cents; `ts` is an integer; ids are unique per event but
  can repeat as duplicates; a rejected event still counts as "seen" for duplicates.

## Where candidates usually trip
- Stage 1: counting blank lines as malformed; accepting `true` or `2.5` as an amount.
- Stage 2: de-duplicating only within one `load` call.
- Stage 3: applying events as they arrive, so a late deposit never fixes the
  earlier rejection (`test_late_deposit_fixes_an_earlier_rejection`). The clean
  fix is to replay from the sorted event set, not to patch the rejection list.
- Stage 4: computing `balance_at` by scanning every event on each call without
  saying why that's acceptable for now.

## Stage 4 discussion: what a strong answer covers
- Periodic snapshots of balances (every N events or per time bucket), so a late
  event only replays from the snapshot before it.
- An index from account to its history, with binary search on `ts` for `balance_at`.
- Where late events can arrive (a watermark or allowed lateness window) and what
  happens after it closes.
- Storage: append-only log in a database or stream, balances as a derived table.
- Testing: property test that incremental results always equal a full replay.

## Scoring notes
Use the practical-round rubric in `references/scoring.md`. Weight correctness
on hidden edge cases and how the code was extended between stages (did stage 3
force a rewrite, and did the candidate say so and choose it on purpose?).
