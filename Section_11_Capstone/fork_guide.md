# Fork guide — your product on the Acme Support Copilot architecture

Start from `Section_09_Deployment/acme_support_copilot` (the final version). Work in this order; deploy after step 3
and keep deploying.

```bash
cp -r Section_09_Deployment/acme_support_copilot ~/my-capstone && cd ~/my-capstone
git init -b main && git add . && git commit -m "Start from Acme Support Copilot v5"
gh repo create my-capstone --private --source . --push
```

Use your coding agent (Section 4) for the mechanical renames: the `CLAUDE.md` / `AGENTS.md` files in the project
already explain the conventions, and the tests tell you when something broke.

## 1. Rename and re-describe (30 min)
- `README.md`, `CLAUDE.md`, `AGENTS.md`, `.github/copilot-instructions.md`, the FastAPI `title`/`description`
  in `app/main.py`
- Keep the folder layout: reviewers know where to look

## 2. Your data model and seed data (half a day)
| Acme | HR helpdesk example | Clinic example |
|---|---|---|
| customers | employees | patients |
| orders (status flow) | leave requests (requested → approved → taken) | appointments (booked → confirmed → completed → cancelled) |
| tickets | HR tickets | patient queries |
- Edit `app/models.py`, `app/schemas.py` and the routers in `app/api/`
- Replace `scripts/generate_seed.py` with your own generator (fixed random seed!) → `data/seed.json`
- Fix the tests in `tests/` for the new endpoints (keep the structure: one test file per router)

## 3. Your knowledge base (half a day) — then deploy
- Put 10–20 real or realistic documents in `data/kb/` in **at least three formats**; write `data/kb/manifest.json`
  (title, category, audience, status, updated_at) — or adapt `scripts/make_kb.py`
- Include at least one **internal-only** document (to show access control) and one **outdated** version (to show
  freshness)
- `python -m app.rag.ingest --rebuild`; change the assistant's name and domain in `SYSTEM_PROMPT` (`app/rag/answer.py`)
- Write `eval/questions.jsonl` (20+ questions, 4–5 unanswerable) — see `templates/eval_sets.md`
- **Deploy now** (Section 9 workflow): a working `/chat` on a public URL by Thursday

## 4. Your agent and its approval step (1 day)
- Rewrite `app/agent/tools.py`: 3–6 tools, scoped to the signed-in user via `InjectedState`, errors returned as text
- At least one **risky** tool with `interrupt()` before its side effects, idempotent, with an approver rule
  (e.g. leave longer than 5 days → manager; refund above ₹X → finance)
- Update `SYSTEM_PROMPT` in `app/agent/graph.py`; update the budgets in `app/agent/settings.py`
- Write `eval/agent_scenarios.jsonl` (10–15 scenarios, including refusals and approvals); run your version of
  `support_agent.py`

## 5. Triage / routing for your domain (2 hours)
- Replace the 27 intents in `app/intents.py` with your own labels, the triage prompt in `app/triage.py`, and the
  samples in `eval/triage_samples.jsonl`
- Keep the cascade (cheap model first) — that's the model-routing requirement
- Optional: fine-tune a classifier for your labels (Section 8)

## 6. Authentication (2 hours) — required
The copilot's endpoints are open. Add an API-key (or JWT, as in Section 2) dependency to every router except `/health`:

```python
# app/auth.py
import secrets

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from app.config import settings          # add `api_keys: list[str] = []` to Settings (env: API_KEYS='["key1"]')

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: str | None = Security(api_key_header)) -> str:
    if not key or not any(secrets.compare_digest(key, k) for k in settings.api_keys):
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    return key

# app/main.py:  app.include_router(chat.router, dependencies=[Depends(require_api_key)])  ... for every router
```
In a real product the **user id** (customer, employee, patient) comes from the login (a JWT claim), never from the
request body, and that id is what the agent's tools are scoped to. Add tests: no key → 401, wrong key → 401.

## 7. Tracing, evaluation and the cost note (1 day)
- Langfuse keys in `.env` locally and in the platform's environment → traces for every agent run
- Run your RAG and agent evaluations; commit the reports; put the headline numbers in the README
- Fill in `templates/architecture_and_cost_note.md` → `docs/architecture_and_cost.md`

## 8. Polish (last evening)
- README from `templates/project_readme.md`; screenshot of a trace; architecture diagram
- Smoke test against the live URL; record the 2-minute backup video
- Remove anything you didn't finish from the demo path. **A small product that works beats a big one that crashes.**

## Track 2 ideas — extending the copilot
| Extension | Where it plugs in |
|---|---|
| WhatsApp / Telegram channel | A webhook router that maps incoming messages to `service.run_turn` and sends replies; approvals stay in the dashboard |
| Voice assistant | Speech-to-text → `/agent/chat` → text-to-speech; a latency budget under ~1.5 s to first audio |
| Support manager dashboard | Pending approvals (`state.interrupts`), cost per day, eval trends; Streamlit or a small React app |
| Multilingual support | Multilingual embeddings (`bge-m3`), language detection, replies in the customer's language, eval in each language |
