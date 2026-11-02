# Section 9 — Inference (Concepts) & Deployment

| Start here | |
|---|---|
| `deployment.ipynb` | The lesson: inference concepts with calculators (KV cache, GPU sizing, API vs self-hosting), then Docker, CI/CD, Render and Azure |
| `smoke_test.py` | Checks a running copilot — local Docker or your public URL: health (and the running commit), orders, RAG chat, triage |
| `acme_support_copilot/` | Project: live — `app/config.py`, `Dockerfile`, `docker-compose.yml`, pinned requirements and `.github/workflows/` |

## Topics
1. How LLM inference works — prefill vs decode, KV cache, continuous batching (concept)
2. Serving engines — vLLM, SGLang, TensorRT-LLM (concept)
3. Quantization, multi-GPU parallelism & GPU sizing (concept)
4. API vs self-hosting — cost, privacy & latency trade-offs (concept)
5. Docker — containerizing AI applications
6. CI/CD pipelines with GitHub Actions — lint, test, build, deploy
7. Container registries (GHCR) & secrets management
8. Deploying to Render and Azure Container Apps
9. Health checks, smoke tests, branch protection & rollback

**Project: Acme Support Copilot (live)** — the copilot in a slim container (no PyTorch: embeddings come from an API),
tested on every pull request, built and pushed to GHCR on every merge, deployed to Render (and Azure Container Apps in
the demo) with a smoke test that waits for the new commit, and a rollback you have practised.

## Before class
- Docker Desktop, running
- A GitHub account and a free Render account; optional: Azure (Azure for Students) and the Azure CLI
- Together AI key (the production index is built with API embeddings)

## Run it
```bash
cd Section_09_Deployment/acme_support_copilot
EMBEDDINGS_BACKEND=api python -m app.rag.ingest --rebuild     # index with the production embedding model
docker build -t acme-copilot .
docker run --env-file ../../.env -p 8000:8000 acme-copilot
python ../smoke_test.py http://localhost:8000
docker compose up --build                                     # API + Redis + worker
```
Then follow the notebook (topic 8) to put the project in its own GitHub repository and deploy it.

**Measured on the reference build:** the image uses about **260 MB of RAM** running (fits Render's free 512 MB) and
contains no PyTorch; 162 tests pass in a clean environment with only `requirements.dev.txt`, as in CI.
