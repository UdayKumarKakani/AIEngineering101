# Section 5 — LLM Engineering & AI Integration

| Start here | |
|---|---|
| `llm_engineering.ipynb` | The lesson: every topic explained with examples, plus runnable cells |
| `smart_inbox.py` | Runs the project's AI features: triages 20 labelled tickets (accuracy, latency, cost), reads attachments, streams a reply |
| `acme_support_copilot/` | Project: the smart inbox, with `app/llm.py`, `app/triage.py`, 3 AI endpoints and 59 tests |

## Topics
1. LLM internals — transformers, attention, tokenization, next-token prediction
2. Embeddings — how text becomes vectors, and measuring similarity
3. Tokens, context windows & cost — counting tokens and estimating what a call costs
4. Hugging Face Hub — finding models, reading model cards and loading open models
5. Running open-weight models locally with Ollama — quantization & hardware needs
6. AI providers — Together AI, OpenAI, Claude & Groq through OpenAI-compatible APIs
7. Rate limits, retries, timeouts & API key safety
8. Advanced prompt engineering — system prompts, few-shot, chain-of-thought, ReAct
9. Structured outputs — JSON mode, schemas, Pydantic validation with retries
10. Streaming responses & async LLM calls
11. Multi-model routing, cascades & provider failover
12. Reasoning models — reasoning effort and the reasoning vs standard trade-off
13. Multimodal inputs — images and document understanding (invoices, charts, screenshots)

**Project: Acme Support Copilot (smart inbox)** — ticket triage with the 27 Bitext intent labels, reading invoice and
screenshot attachments, model routing (cheap model first, escalate on failure) and streamed draft replies.

## Before class (at home — these are large downloads)
```bash
ollama pull qwen3:4b-instruct     # fast local model (~2.5 GB)
ollama pull qwen3:4b              # local thinking model (~2.5 GB)
```
The Hugging Face models (`Qwen/Qwen3-0.6B`, `all-MiniLM-L6-v2`) download automatically the first time the notebook uses them.

No Together AI key yet? Set `PRACTICE = "local"` in the notebook's first code cell. The prompt-engineering, structured
output, streaming, async and routing exercises then all run free on your laptop.

## Run the smart inbox (from the repo root)
```bash
python Section_05_LLM_Engineering/smart_inbox.py                  # Together AI: fast → strong cascade
python Section_05_LLM_Engineering/smart_inbox.py --models local   # free, local (attachments still need the vision model)
python Section_05_LLM_Engineering/smart_inbox.py --compare        # fast vs strong vs cascade
python Section_05_LLM_Engineering/smart_inbox.py --only reply --ticket 17
```
