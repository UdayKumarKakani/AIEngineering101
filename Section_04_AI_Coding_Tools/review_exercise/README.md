# Review exercise: find the bugs in an AI-written pull request

An AI coding agent was asked to build `GET /orders/search` from `../acme_support_copilot/specs/order_search.md`.
It said: *"Done! Implemented order search with filters and pagination. All tests pass ✅"*

Here is what it changed:

- `pr_orders_search.py`: the new route it added to `app/api/orders.py`
- `pr_test_order_search.py`: the tests it wrote, plus one existing test it "fixed"

Do **not** run it. Read it, the way you would review a teammate's pull request, using the review checklist
in the notebook (correctness, tests, APIs and dependencies, security, simplicity).

Write down every problem you find, with the line number and how you would fix it.
There are **at least 8** planted issues. Compare with `answer_key.md` only after you are done.
