# shop

A small checkout service. A customer fills a cart, the cart is priced with bulk
discounts, sales tax is added, and stock is reserved in the warehouse.

Some tests are failing after a recent change. Your job: find the bugs, fix them
with the smallest change that makes sense, and explain each one.

Run the tests from this folder:

    python3 -m unittest discover -s tests -v

Rules of the round
- Read the failing test and the code it touches before changing anything.
- Talk through what you expect a function to do before you check it.
- Don't rewrite modules that work. Small, explained fixes score best.
