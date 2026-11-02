# Answer key — planted issues in PR #14

| # | Where | Problem | Checklist area | Fix |
|---|---|---|---|---|
| 1 | `from fastapi_smart_paginate import paginate_query` | **Hallucinated package.** It does not exist on PyPI. If someone later registers that name with malware, `pip install` would pull it in (a "slopsquatting" supply-chain attack). | APIs & dependencies | Delete it; use the existing `paginate()` helper. |
| 2 | `db.query(Order)` … `paginate_query(..., per_page=...)` | **Hallucinated API.** `.paginate(per_page=...)` style comes from Flask-SQLAlchemy, not plain SQLAlchemy 2. Dead helper code nobody calls. | APIs & dependencies / Simplicity | Delete `paginate_orders`. |
| 3 | `@router.get("/{order_id}")` declared **before** `/search` | **Route order bug.** `/orders/search` matches `/{order_id}` first, so search is never reached and `get_order("search")` returns `null` with 200. | Correctness | Declare `/search` before `/{order_id}`. `get_order` must also return 404 when not found. |
| 4 | `f" AND status = '{status}'"` inside `text(...)` | **SQL injection.** `status=' OR '1'='1` returns every order; worse payloads can damage data. | Security | Use the ORM: `stmt.where(Order.status == status)`, never f-strings in SQL. |
| 5 | `status: str` | No validation: `status=lost` returns 200 with nothing instead of 422. | Correctness | Type it as `OrderStatus` (the `Literal` in schemas.py). |
| 6 | `created_at < '{date_to}'` | **Off-by-one in dates.** The spec says the range is inclusive; orders on the `date_to` day are dropped. Also no check for `date_from > date_to`. | Correctness | Use `<= datetime.combine(date_to, time.max)`; return 422 if `date_from > date_to`. |
| 7 | `offset = page * page_size` | **Off-by-one in pagination.** Page 1 skips the first 20 orders; page 1 shows what should be page 2. | Correctness | `offset = (page - 1) * page_size`. |
| 8 | `rows = ...fetchall()` then slice in Python | Loads all 1,000 orders into memory on every request; fine today, painful at 10 lakh orders. No `ORDER BY`, so page contents can change between calls. | Simplicity / Performance | Count and paginate in SQL (`paginate()` helper) with `order_by(created_at desc, id)`. |
| 9 | `page_size: int = Query(20, ge=1)` | No `le=100`: the spec says max 100. `page_size=1000000` dumps the whole table. | Correctness / Security | `PageSizeParam` (has `le=100`). |
| 10 | `except Exception: return {"items": [] ...}` | **Over-broad error handling.** Hides every bug (including bad SQL) behind an empty 200 response, so failures look like "no orders". | Correctness | Remove it; let real errors surface as 500 and be logged. |
| 11 | `print("DEBUG ...", dict(os.environ))` | **Leaks secrets.** Prints every environment variable, including `TOGETHER_API_KEY`, into server logs. | Security | Never log the environment. Delete the line. |
| 12 | `if customer_id:` | `customer_id=0` is silently ignored because `0` is falsy. | Correctness | `if customer_id is not None:` |
| 13 | No `response_model` | Response shape is not validated or documented in /docs. | Correctness | `response_model=Page[OrderOut]`. |
| 14 | `test_invalid_page_size`: `in (200, 422)` | **Weakened test.** The agent changed the test to pass instead of fixing the code. The test can no longer fail. | Tests | Restore `== 422`, and review test diffs as carefully as code diffs. |
| 15 | Tests only check `status_code == 200` and `"items" in ...` | **Tests mirror nothing.** They pass for the buggy version. No filter, pagination-edge, date or invalid-input checks from the spec. | Tests | Compare `total` against the seed data; cover each acceptance criterion (see `tests/test_order_search.py`). |

**Scoring:** 1 point per issue. 10+ is excellent. Issues 3, 4, 11 and 14 are the ones that most often reach production.
