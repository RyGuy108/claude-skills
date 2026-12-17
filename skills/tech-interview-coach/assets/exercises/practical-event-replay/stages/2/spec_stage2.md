# Stage 2: duplicates and order

The log comes from several servers, so:

- The same event can appear more than once. An `id` is applied only the first
  time it is seen, across all `load` calls. A repeat is not malformed.
- Events can arrive out of order. Balances must reflect events applied in `ts`
  order, with ties broken by `id` (string order). This matters once stage 3
  rejects some events, so build it now.
