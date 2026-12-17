# debug-shop: answer key (coach only, never show before the round ends)

Six tests fail at the start (five failures, one error). They trace back to three bugs.
The inventory module and its warning log line are a distractor: they work.

| # | Where | Bug | Minimal fix | Tests it breaks |
|---|-------|-----|-------------|-----------------|
| 1 | `shop/pricing.py` `line_total` | Off-by-one: `qty > BULK_THRESHOLD` skips the discount at exactly 10, though the constant's comment says "this many or more" | `>=` | `test_bulk_discount_at_threshold`, `test_bulk_order_total` |
| 2 | `shop/tax.py` `sales_tax` | Converts to `float` and uses `round()`. A float can't hold 0.825 exactly (it is stored as 0.82499…), and `round()` rounds halves to even anyway, so 0.825 becomes 0.82 instead of 0.83 | `return to_cents(taxable_subtotal * rate)` | `test_tax_rounds_half_up` |
| 3 | `shop/cart.py` `Cart.__init__` | Mutable default argument: every `Cart()` shares one list, so carts leak items into each other | `items=None`, then build a new list | `test_new_carts_start_empty`, `test_reserve_and_release` (error), `test_textbook_is_not_taxed` and `test_bulk_order_total`, because earlier tests' items leak into later carts |

## Hint ladder (give one rung at a time, only when asked or stuck for about 5 minutes)

Bug 1
1. Which tests fail together? Do they share a function?
2. Read the comment next to `BULK_THRESHOLD` and compare it with the condition.

Bug 2
1. Work out 10.00 × 0.0825 by hand. What should the store policy give?
2. What does Python's `round(0.825, 2)` return, and why?

Bug 3
1. Run `test_new_carts_start_empty` alone. Then run the whole file. Does the result change?
2. When are default argument values evaluated in Python?

## What strong looks like
- Reads the failing assertions first and groups failures by cause before editing.
- States a hypothesis, then confirms it (a print, a REPL check, running one test).
- Fixes the cause, not the symptom: no special-casing 0.825, no clearing the list in `add`.
- Notices that the cart-total failures depend on test order (they pass when run alone), which points at shared state rather than wrong arithmetic.
- Leaves `inventory.py` alone and says why.
- Mentions a follow-up a reviewer would want: a test for exactly-threshold quantities, or money kept in `Decimal` end to end.
