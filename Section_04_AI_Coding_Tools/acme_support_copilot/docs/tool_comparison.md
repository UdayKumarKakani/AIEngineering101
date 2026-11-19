# Tool comparison — Claude Code vs GitHub Copilot

Build the same feature once with each tool, each on its own branch, starting from the same commit:

1. **Backend:** GET /orders/search from `specs/order_search.md`, against the same tests in
   `tests/test_order_search.py` (`feature/order-search-claude`, `feature/order-search-copilot`).
2. **UI:** the Orders page from `specs/support_desk_ui.md` (`feature/orders-ui-claude`,
   `feature/orders-ui-copilot`).

| | Claude Code (search) | Copilot agent mode (search) | Claude Code (UI) | Copilot agent mode (UI) |
|---|---|---|---|---|
| Time to green tests (minutes) | | | | |
| Prompts / follow-ups needed | | | | |
| Fixes I had to make by hand | | | | |
| Did it change any test? | | | | |
| New dependencies added | | | | |
| Bugs found in review | | | | |
| Lines changed | | | | |
| Would I merge this diff? Why? | | | | |

## What each tool did well

## Where each tool struggled

## Which versions I merged, and why
