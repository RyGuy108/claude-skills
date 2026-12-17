# Stage 4: history

Support questions from the support team:

- `balance_at(account, ts)` returns the account's balance after applying every
  event with timestamp `<= ts`. An account with no events by then has 0.
- `statement(account)` returns a list of `(ts, id, change, balance_after)` for
  every applied event that touched the account, in applied order. Rejected
  events don't appear. A transfer shows a negative change for the sender and a
  positive one for the receiver.

Follow-up to discuss (no tests): the log grows to 50 million events and
`balance_at` is called often. What would you change?
