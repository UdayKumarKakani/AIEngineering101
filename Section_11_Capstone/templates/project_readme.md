# <Project name>

<One paragraph: the problem, who it's for, what it does.>

**Live demo:** https://… · **Demo video:** … · ![CI](https://github.com/<you>/<repo>/actions/workflows/ci.yml/badge.svg)

## What it does
- <main flow 1, e.g. answers HR policy questions with citations>
- <main flow 2, e.g. files leave requests; requests over 5 days wait for manager approval>
- <triage / routing>

## Architecture
<diagram + 4–6 lines of request flow> — details in `docs/architecture_and_cost.md`

## Results
| Evaluation | Result |
|---|---|
| RAG: recall@5 / faithfulness / correct refusals | |
| Agent: task success / tool accuracy / approval handling | |
| Cost per request | |
| p50 latency (first token) | |

![A Langfuse trace](docs/trace.png)

## Run it
```bash
cp .env.example .env            # add your keys
python -m app.rag.ingest
uvicorn app.main:app --reload   # http://127.0.0.1:8000/docs
pytest -q
```

## Deploy and roll back
<how CI/CD works; where secrets live; how to roll back>

## Limitations
<honest list>
