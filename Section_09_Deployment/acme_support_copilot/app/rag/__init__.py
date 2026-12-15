"""Retrieval-augmented generation (RAG) over the Acme knowledge base.

    settings.py    every knob: embedding model, chunk size, top-k, re-ranker, token budget
    loaders.py     read PDF (scanned pages skipped), DOCX, HTML, TXT/Markdown and SQLite into documents
    chunking.py    clean text and split it into chunks that keep their metadata
    store.py       embeddings + the Chroma vector store, with idempotent upserts
    ingest.py      load → clean → chunk → embed → store       (python -m app.rag.ingest)
    retrieve.py    dense, BM25, hybrid with rank fusion, metadata filters, cross-encoder re-ranking
    guardrails.py  prompt-injection checks, citation checks, access control
    answer.py      grounded answers with citations, refusals, streaming and follow-up questions

A document or chunk is a plain dict: {"text": "...", "meta": {"source": ..., "page": ..., ...}}.
"""
