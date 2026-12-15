# Section 7 — AI Agents & Agentic Workflows

| Start here | |
|---|---|
| `agents.ipynb` | The lesson: every topic explained with examples, plus runnable cells |
| `support_agent.py` | Chat with the support agent in the terminal (you approve its actions), or evaluate it on 15 scenarios |
| `acme_support_copilot/` | Project: the support agent — `app/agent/`, an MCP server, a Celery worker, the agent endpoints and a Support Agent page in the Streamlit desk |
| `build_prompts.md` | Build it yourself: phase-by-phase Claude Code / Copilot prompts that add the agent (and its Streamlit page) to your Section 6 project |

## Topics
1. Agent architecture — perception, planning, action, memory
2. Workflows vs agents — prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer
3. Function calling & tool use (OpenAI and Claude) — building an agent loop from scratch
4. Building custom tools — APIs, web search, SQL, code execution; agentic RAG
5. ReAct, Plan-and-Execute, Reflexion patterns
6. Model Context Protocol (MCP) — your own MCP server, connected to Claude Code, Claude Desktop & your own agents
7. LangGraph — stateful, multi-step workflows with persistence & streaming
8. Human-in-the-loop agent design — approvals before risky actions
9. Multi-agent systems (concepts) — supervisor, handoffs & hierarchies; CrewAI, OpenAI Agents SDK, Claude Agent SDK; A2A
10. Agent memory — short-term, long-term, episodic
11. Agent reliability — error recovery, retries, fallbacks
12. Async task queues with Celery & Redis
13. Cost governance in agentic systems — step & token budgets
14. Tracing & observability with Langfuse
15. Agent evaluation — task success rate & tool-call accuracy
16. Agent security — least-privilege tools, sandboxing, prompt injection through tools

**Project: Acme Support Copilot (support agent)** — a LangGraph agent that looks up orders, searches the knowledge
base, triages and raises tickets and issues refunds — only after a human approves. It remembers customers across
conversations, runs in the background with Celery, is traced in Langfuse, exposes its tools to Claude Code through an
MCP server, and is evaluated on 15 scenarios (including ones it must refuse).

## Before class
- **A tool-calling model.** The agent uses the `strong` Together AI model. Small local models (4B) often skip tools or
  answer without asking for approval — try `--models local` to see it, but demo with the strong model.
- **Node.js** for the MCP Inspector: `npx @modelcontextprotocol/inspector ...`
- **Docker** for Redis (background jobs): `docker run -d -p 6379:6379 redis`
- **Langfuse** (optional): free project at https://cloud.langfuse.com; add `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`
  and `LANGFUSE_HOST` to `.env`
- Build the knowledge-base index once: `cd acme_support_copilot && python -m app.rag.ingest`

## Run it (from the repo root)
```bash
python Section_07_AI_Agents/support_agent.py --chat --customer 94   # talk to the agent; you approve refunds/tickets
python Section_07_AI_Agents/support_agent.py                       # 15 scenarios → eval/agent_report.md
python Section_07_AI_Agents/support_agent.py --models local        # same, with the free local model
```

Connect the MCP server to Claude Code (absolute paths):
```bash
claude mcp add acme -- $(pwd)/.venv/bin/python $(pwd)/Section_07_AI_Agents/acme_support_copilot/mcp_servers/acme_server.py
```

Try it in the browser (from `acme_support_copilot/`): `uvicorn app.main:app --reload`, then in a second terminal
`streamlit run ui/streamlit_app.py` → **Support Agent**. Chat as customer 69 and ask for a refund of order A-1006 to
see the approval card.

Background runs:
```bash
cd Section_07_AI_Agents/acme_support_copilot
celery -A worker worker --loglevel=info        # Windows: add --pool=solo
# then POST /runs and poll GET /runs/{run_id}
```

**The committed `eval/agent_report.md` was produced with the local 4B model** (no API key on the machine that built it),
so its numbers show what a small model does — re-run `support_agent.py` with your Together AI key and compare.
