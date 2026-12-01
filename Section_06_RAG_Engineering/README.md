# Section 6 — RAG Engineering

| Start here | |
|---|---|
| `rag_engineering.ipynb` | The lesson: every topic explained with examples, plus runnable cells |
| `knowledge_answers.py` | Indexes the knowledge base and evaluates the pipeline: retrieval table, 25 questions, refusals, RAGAS |
| `acme_support_copilot/` | Project: knowledge answers, with `app/rag/`, an 18-document knowledge base, `POST /chat` and an Ask Acme page in the Streamlit desk |
| `build_prompts.md` | Build it yourself: phase-by-phase Claude Code / Copilot prompts that add RAG (and an Ask Acme Streamlit page) to your Section 4 project |

## Topics
1. RAG architecture — ingestion, retrieval, augmentation, generation; RAG vs long context vs fine-tuning
2. Document loaders — PDF, DOCX, web pages, databases; cleaning & metadata design
3. Chunking strategies — fixed, recursive, semantic
4. Embeddings & vector search — choosing an embedding model, ANN indexes, pgvector / ChromaDB / Qdrant
5. Embedding generation at scale — batch processing & idempotent re-indexing
6. Retrieval strategies — dense, sparse (BM25), hybrid with rank fusion, metadata filtering
7. Re-ranking with cross-encoders (open source and Cohere)
8. Query expansion & HyDE (Hypothetical Document Embeddings)
9. Measuring retrieval — recall@k & MRR
10. Grounded generation — citations, refusals, streaming answers & follow-up questions
11. Context window management & stuffing strategies
12. Context engineering — selecting, ordering & compressing what the model sees
13. Cost-optimized RAG — fully open-source stack (Qwen 3 / Gemma 4 + ChromaDB)
14. Prompt injection prevention, output guardrails & access control
15. Hallucination detection & mitigation — groundedness checks & citation verification
16. RAG evaluation — RAGAS (faithfulness, relevancy, context precision & recall)

**Project: Acme Support Copilot (knowledge answers)** — `POST /chat` answers policy and FAQ questions from the Acme
knowledge base with `[1]`-style citations, refuses when the documents don't cover the question, keeps internal SOPs away
from customers and resists the prompt injection planted in the product FAQ. Evaluated with recall@k, MRR and RAGAS.

## Before class (at home — downloads)
The first run downloads three small models from Hugging Face: `BAAI/bge-small-en-v1.5` (~130 MB),
`sentence-transformers/all-MiniLM-L6-v2` (~90 MB) and `cross-encoder/ms-marco-MiniLM-L-6-v2` (~90 MB). Build the index
once at home so they are cached:
```bash
cd Section_06_RAG_Engineering/acme_support_copilot
python -m app.rag.ingest          # ~10 s after the downloads; re-running adds nothing
```
No Together AI key yet? Set `PRACTICE = "local"` in the notebook's first code cell (needs `qwen3:4b-instruct` in
Ollama). Without a vision model, the scanned warranty card is skipped during ingestion — that is one of the lessons.

## Run it (from the repo root)
```bash
python Section_06_RAG_Engineering/knowledge_answers.py --ingest                 # build or update the index
python Section_06_RAG_Engineering/knowledge_answers.py                          # retrieval + 25-question eval
python Section_06_RAG_Engineering/knowledge_answers.py --ragas                  # + RAGAS (judge: "strong")
python Section_06_RAG_Engineering/knowledge_answers.py --models local --ragas   # free, on your laptop
python Section_06_RAG_Engineering/knowledge_answers.py --ask "Do you ship to Nepal?"
```
Results go to `acme_support_copilot/eval/rag_report.md` and `rag_results.csv`.

Try it in the browser (from `acme_support_copilot/`): `uvicorn app.main:app --reload`, then in a second terminal
`streamlit run ui/streamlit_app.py` → **Ask Acme**.

**RAGAS version note:** the notebook and script use RAGAS 0.4 (`ragas.metrics.collections`). RAGAS 0.4 imports a module
that `langchain-community` 0.4.2 removed, so `requirements.txt` pins `langchain-community<0.4.2`.
