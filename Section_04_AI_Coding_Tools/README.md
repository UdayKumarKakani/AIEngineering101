# Section 4 — AI Coding Tools

| Start here | |
|---|---|
| `ai_coding_tools.ipynb` | The lesson: every topic explained with examples, plus runnable cells |
| `mini_coding_agent.py` | A small coding agent on Together AI: agent loop, tools, permissions, plan mode, cost limits |
| `review_exercise/` | Review an AI-written pull request with planted bugs (answer key included) |
| `acme_support_copilot/` | Project: the Acme Support Copilot backend (FastAPI, SQLAlchemy, SQLite, 33 tests) |

## Topics
1. How AI coding agents work — the agent loop, tools, context & permissions
2. Claude Code — CLAUDE.md project memory, plan mode, skills, hooks & subagents
3. GitHub Copilot — inline completions, Copilot Chat, agent mode, coding agent & code review
4. OpenAI Codex — Codex CLI, sandbox & approval settings, AGENTS.md, codex exec
5. Writing specs for coding agents — goals, acceptance criteria & boundaries
6. Reviewing AI-generated code — hallucinated APIs and packages, subtle bugs & security issues
7. Testing with AI — test-first workflows with agents
8. Git workflows with agents — branches, worktrees, PRs & code review
9. Safe usage — permissions, secrets handling, usage & cost limits
10. Choosing the right tool — Claude Code vs Copilot vs Codex for different tasks

**Project: Acme Support Copilot (backend)** — customers, orders and tickets, built with Claude Code, Copilot and Codex,
plus a tool comparison on the order-search feature (`acme_support_copilot/docs/tool_comparison.md`).

## Tools to install (not Python packages)
- VS Code + the GitHub Copilot extension (students: apply for Copilot Student via GitHub Education early)
- Claude Code (needs a Claude plan or API credits)
- Codex CLI: `npm i -g @openai/codex` (needs a ChatGPT plan or OpenAI API key; on Windows use WSL2)
- `jq` (used by the Claude Code format hook): `brew install jq` / `sudo apt install jq`

## Try the mini agent (from the repo root)
```bash
python Section_04_AI_Coding_Tools/mini_coding_agent.py "How many API endpoints does this project have? List them."
python Section_04_AI_Coding_Tools/mini_coding_agent.py --plan "Plan how to add GET /tickets/{id}/order"
python Section_04_AI_Coding_Tools/mini_coding_agent.py "Add GET /tickets/{id}/order with a test, then run pytest -q"
```
