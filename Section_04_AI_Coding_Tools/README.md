# Section 4 — AI Coding Tools

Use **Claude Code** and **GitHub Copilot** to build a real web app — a **FastAPI** backend, a **SQLite**
database and a **Streamlit** front end — and stay in control of what they write.

| Start here | |
|---|---|
| `ai_coding_tools.ipynb` | The lesson: every topic explained with examples, plus runnable cells |
| `build_prompts.md` | Copy-paste prompts that build the whole app phase by phase, with Claude Code and Copilot |
| `review_exercise/` | Review an AI-written pull request with planted bugs (answer key included) |
| `acme_support_copilot/` | Reference app: FastAPI + SQLAlchemy + SQLite API, Streamlit support desk, 41 tests |

## Topics
1. How AI coding tools work — autocomplete, chat, agents, context & permissions
2. The app we're building — FastAPI + Streamlit + SQLite
3. Claude Code — CLAUDE.md project memory, plan mode, skills, hooks & subagents
4. GitHub Copilot — inline completions, Copilot Chat, agent mode, coding agent & code review
5. Writing specs for coding tools — goals, acceptance criteria & boundaries
6. Reviewing AI-generated code — hallucinated APIs and packages, subtle bugs & security issues
7. Testing with AI — test-first workflows
8. Git workflows with AI tools — branches, worktrees, PRs & code review
9. Safe usage — permissions, secrets handling, usage & cost limits
10. Choosing the right tool — Claude Code vs Copilot for different tasks

**Project: Acme Support Copilot (v0)** — customers, orders and tickets API plus the *Acme Support Desk* Streamlit UI,
built with Claude Code and Copilot, with a tool comparison on order search and the Orders page
(`acme_support_copilot/docs/tool_comparison.md`).

```
Streamlit (ui/, :8501) ──HTTP──► FastAPI (app/, :8000) ──SQLAlchemy──► SQLite (acme.db)
```

## Run the reference app
```bash
cd Section_04_AI_Coding_Tools/acme_support_copilot
uvicorn app.main:app --reload          # terminal 1 — API + /docs on :8000
streamlit run ui/streamlit_app.py      # terminal 2 — support desk on :8501
pytest -q && ruff check .
```

## Tools to install (not Python packages)
- VS Code + the GitHub Copilot extension (students: apply for Copilot Student via GitHub Education early)
- Claude Code (needs a Claude plan or API credits)
- `jq` (used by the Claude Code format hook): `brew install jq` / `sudo apt install jq`
