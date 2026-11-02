# Resume template — AI Engineer / GenAI Engineer

One page. Projects first (they are your experience). Every bullet: **what you built + how + a number**.
Mirror the job description's words **only where they are true** for you.

```
YOUR NAME
City · email · phone · github.com/you · linkedin.com/in/you · live demo: https://your-capstone.onrender.com

SUMMARY (2 lines, tailored to each job)
AI engineer who builds and deploys LLM applications end to end: RAG with evaluation, agents with human approval,
fine-tuned small models, CI/CD. Python, FastAPI, LangGraph, Docker.

PROJECTS
Acme Support Copilot — customer-support copilot for an online store          github.com/you/acme-support-copilot
• Built RAG over 18 policy documents (PDF, DOCX, HTML, SQL) with hybrid search + re-ranking; recall@5 0.95,
  RAGAS faithfulness 0.93; refuses 100% of out-of-scope questions
• Built a LangGraph support agent (6 tools) with human approval before refunds; 15-scenario eval suite;
  exposed the tools to Claude Code through an MCP server
• Fine-tuned Qwen3-0.6B with LoRA for 27-intent triage: X% accuracy vs Y% for the prompted LLM at ~Z% of the cost
• Shipped with Docker (260 MB RAM), GitHub Actions CI/CD to Render, smoke tests and rollback; 160+ tests

<Capstone project> — one line on the problem                                   live link · repo
• 3–4 bullets in the same style, with your real numbers

EXPERIENCE (if any — even non-AI work: show ownership and numbers)
Role, Company — dates
• Reduced X by Y% by …

SKILLS (group them; only what you can discuss in an interview)
LLM & AI: RAG, embeddings, vector search (Chroma, pgvector), re-ranking, RAGAS, LangGraph, MCP, LoRA/PEFT, Ollama, vLLM
Backend: Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL/SQLite, Celery, Redis
Delivery: Docker, GitHub Actions, Render, Azure Container Apps, Langfuse, pytest

EDUCATION
Degree, College — year        ·        AI Engineering Bootcamp — year
```

## Checklist
- [ ] Every project bullet has a number you can defend (where did it come from? your eval report)
- [ ] Links work (GitHub public, live demo awake — Render free tier sleeps: open it before the interview)
- [ ] No buzzword you can't explain for two minutes ("vLLM" → be ready to explain PagedAttention)
- [ ] Tailored summary and keyword order for each application; saved as `Firstname_Lastname_AI_Engineer.pdf`
- [ ] Spell-checked; consistent dates and tense; one page
