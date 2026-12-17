# Stage 1: balances

Each line is a JSON object like:

    {"id": "e1", "type": "deposit", "account": "A", "amount": 500, "ts": 1}

- `type` is `deposit` or `withdraw`. Amounts are positive integers in cents.
- `Replayer().load(lines)` reads the lines; `balances()` returns `{account: balance}`.
- Accounts start at 0 and appear once they have an event.
- A line that isn't valid JSON, or is missing a field, or has an unknown type or
  a non-positive amount, is skipped and counted. `malformed_count()` returns how
  many were skipped. Blank lines are ignored and not counted.
- `load` can be called more than once; events add up.
