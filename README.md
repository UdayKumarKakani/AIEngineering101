# AI Engineering Bootcamp

Course material, one folder per syllabus section. Sections 1–3 teach Python, backends and databases, each with its own
project. From Section 4 onwards you build one real product step by step: the **Acme Support Copilot**, a
customer-support copilot for a fictional Indian online store.

**[Your road to AI Engineer](https://ai-engineering-visually.onrender.com/roadmap/)**: every section and topic of
this course as a skill tree, with the figures that explain each topic, links to the code here and a checklist to track
your progress. The figures themselves are at [AI Engineering, visually](https://ai-engineering-visually.onrender.com/).

```
AIEngineering01/
├── .venv/                        # ONE environment for the whole course (not in Git)
├── requirements.txt              # ONE requirements file — every library, installed once
├── .env                          # your API keys (not in Git — never commit it)
├── .env.example                  # key names only; copy to .env
├── ruff.toml                     # lint/format settings for all code
├── Section_01_Python_for_Engineers/  # python_basics/ (lessons + Student Management Tool), python_extra_practice/
├── Section_02_Backend_Engineering/   # Days 1–8 — REST, FastAPI, Pydantic, middleware & DI, JWT auth, rate limiting & docs, pytest, Git & GitHub
├── Section_03_Databases_and_Deploy/   # Days 9–17 — SQL, SQLAlchemy, migrations, Redis, clean architecture, background jobs, Docker, CI/CD, deployment, Notes API capstone
├── Section_04_AI_Coding_Tools/   # v0 app — ai_coding_tools.ipynb, build_prompts.md, review_exercise/
├── Section_05_LLM_Engineering/   # v1 smart inbox — llm_engineering.ipynb, smart_inbox.py
├── Section_06_RAG_Engineering/   # v2 knowledge answers — rag_engineering.ipynb, knowledge_answers.py
├── Section_07_AI_Agents/         # v3 support agent — agents.ipynb, support_agent.py (+ MCP server, Celery worker)
├── Section_08_Fine_Tuning/       # v4 cheap triage — fine_tuning.ipynb (Colab T4), cheap_triage.py
├── Section_09_Deployment/        # v5 live — deployment.ipynb, smoke_test.py (+ Dockerfile, GitHub Actions)
├── Section_10_System_Design/     # design review — system_design.md, whiteboard exercises, rubric, handouts
└── Section_11_Capstone/          # capstone — tracks, requirements, fork guide, templates
```

| Section | Project |
|---|---|
| 1 · Python for Engineers | Student Management Tool (`python_basics/21 - Project - Student Management Tool.ipynb`) |
| 2 · Backend Engineering | a small FastAPI app per day (`main.py`), building up to the Section 3 capstone |
| 3 · Databases & Deploy | Notes API — JWT auth, notes CRUD, tags, rate limiting, SQLAlchemy 2.0 on SQLite, pytest suite, Docker image, CI |

| Version | Section | What the project gains | Tests |
|---|---|---|---|
| v0 Backend + UI | 4 · AI Coding Tools | customers, orders, tickets API (FastAPI + SQLite) and a Streamlit support desk, built with Claude Code and Copilot | 41 |
| v1 Smart inbox | 5 · LLM Engineering | triage (27 intents), model routing, streamed replies | 55 |
| v2 Knowledge answers | 6 · RAG | cited answers from an 18-document knowledge base, guardrails, refusals, RAGAS report | 108 |
| v3 Support agent | 7 · Agents | LangGraph agent with tools and human approval, MCP server, memory, Celery, Langfuse, evals | 147 |
| v4 Cheap triage | 8 · Fine-Tuning | LoRA-tuned Qwen3-0.6B intent model behind `TRIAGE_BACKEND=finetuned` | 147 |
| v5 Live | 9 · Deployment | env-based config, slim Docker image, CI/CD to Render / Azure, smoke tests | 158 |

Each section folder holds that section's notebook, its script and **that section's version of the project**. The
project grows section by section: each copy starts from the previous section's finished project.

## One-time setup

### 1. Install uv
```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. Create the environment and install everything
From this folder:
```bash
uv python install 3.12
uv venv --python 3.12 .venv
source .venv/bin/activate              # Windows: .venv\Scripts\Activate.ps1
uv pip install -r requirements.txt     # every library for the whole course, downloaded once
```
Python 3.12 is used on purpose: some ML libraries ship wheels for the newest Python later, and 3.12 avoids install problems.

### 3. Add your API key
```bash
cp .env.example .env                   # Windows: copy .env.example .env
```
Open `.env` and paste your Together AI key (from https://api.together.ai) after `TOGETHER_API_KEY=`.
`.env` is listed in `.gitignore`. **Never commit it, and never paste a key into code.** If a key ever reaches GitHub,
delete it in the provider dashboard and create a new one.

### 4. Use the environment in notebooks
In VS Code, open a notebook → **Select Kernel** → choose `.venv (Python 3.12)`.
For Jupyter in the browser: `jupyter lab` (from the activated environment).

### 5. Download the local models (once, on home Wi-Fi)
Install Ollama from https://ollama.com, then:
```bash
ollama pull qwen3:4b-instruct     # fast local model, ~2.5 GB
ollama pull qwen3:4b              # local thinking model, ~2.5 GB
```
Hugging Face models (Qwen3-0.6B, the embedding and re-ranking models) download on first use, about 2 GB in total.

### Extra tools by section
| Section | Install |
|---|---|
| 2 | Git, a GitHub account |
| 3 | Docker Desktop (Redis on Days 11, 13 and 15; Docker on Days 14–16), a Render account (Day 16) |
| 4 | VS Code + GitHub Copilot, Claude Code, `jq` |
| 7 | Node.js (MCP Inspector), Docker (Redis), optional Langfuse account |
| 8 | Google account for Colab (T4 GPU); optional Weights & Biases and Hugging Face accounts |
| 9 | Docker Desktop, GitHub account, Render account; optional Azure subscription + Azure CLI |

### 6. Check it works
```bash
cd Section_09_Deployment/acme_support_copilot
pytest -q        # 162 passed (no API key needed — tests use fake models)
```

## AI provider and model

We use **Together AI** as the course AI provider. Every notebook and script sets its models **once, at the top of the file**, for example:

```python
MODEL_ID = "openai/gpt-oss-120b"                                   # Section 4
TOGETHER_FAST = "Qwen/Qwen3.5-9B"                                  # Section 5 notebook
MODELS = {"fast": {...}, "strong": {...}, "local": {...}}         # the project's app/llm.py (Sections 5–9)
```

To try another model, change it there. Pick models from https://docs.together.ai/docs/serverless-models.
For agents, use one marked as supporting function calling.

## Everyday commands
| Task | Command |
|---|---|
| Activate the environment | `source .venv/bin/activate` (Windows: `.venv\Scripts\Activate.ps1`) |
| Run the project API | `cd Section_09_Deployment/acme_support_copilot && uvicorn app.main:app --reload` (any section's copy works the same way) |
| Run a Section 2–3 app | `cd Section_03_Databases_and_Deploy/Day_17_Capstone_Notes_API && uvicorn main:app --reload` |
| Build a knowledge-base index (Sections 6+) | `python -m app.rag.ingest` (inside the project folder) |
| Run tests | `pytest -q` (inside the project folder) |
| Lint / format | `ruff check .` / `ruff format .` |
| See installed libraries | `uv pip list` |
