# Stage 3: overdrafts and transfers

- A `withdraw` that would take an account below 0 is rejected: it changes
  nothing. `rejected()` returns a list of `(id, reason)` tuples in the order the
  events were applied, with reason `"insufficient_funds"`.
- New type `transfer`: `{"id", "type": "transfer", "account": FROM, "to": TO, "amount", "ts"}`.
  It moves money from `account` to `to`, and is rejected like a withdrawal when
  `account` can't cover it. A transfer without `to`, or to the same account, is malformed.
- Because the log can arrive out of order, a late-arriving earlier deposit can
  turn an earlier rejection into a success. Results must always match applying
  every event seen so far in (`ts`, `id`) order from scratch.
