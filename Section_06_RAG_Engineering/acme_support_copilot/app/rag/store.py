"""Embeddings and the Chroma vector store.

Chunk IDs are a hash of (source, page, text), so re-running ingestion is idempotent: unchanged chunks are
skipped, new ones are embedded, and chunks that disappeared from a changed file are deleted.
"""

import hashlib
from functools import cache

import chromadb

from app.rag import settings


@cache
def embedder():
    from sentence_transformers import SentenceTransformer  # imported here: loading torch takes seconds

    return SentenceTransformer(settings.EMBEDDING_MODEL)


def embed(texts: list[str]) -> list[list[float]]:
    """Embed documents in batches; vectors are normalized so dot product = cosine similarity."""
    vectors = embedder().encode(texts, batch_size=settings.EMBED_BATCH_SIZE, normalize_embeddings=True)
    return vectors.tolist()


def embed_query(query: str) -> list[float]:
    return embed([settings.QUERY_PREFIX + query])[0]


@cache
def collection():
    """The persistent Chroma collection on disk (created on first use)."""
    client = chromadb.PersistentClient(path=str(settings.INDEX_DIR))
    return client.get_or_create_collection(settings.COLLECTION, metadata={"hnsw:space": "cosine"})


def chunk_id(chunk: dict) -> str:
    key = f"{chunk['meta']['source']}|{chunk['meta'].get('page', 0)}|{chunk['text']}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def upsert_chunks(chunks: list[dict], col=None, keep_sources: set[str] | None = None) -> dict:
    """Add new chunks, skip unchanged ones, delete stale chunks of the sources being ingested.

    keep_sources: every source that still exists (e.g. the manifest). Chunks of any other source are deleted,
    so a document removed from the knowledge base disappears from the index too.
    """
    col = col or collection()
    new = {chunk_id(c): c for c in chunks}
    sources = sorted({c["meta"]["source"] for c in chunks})
    existing = set(col.get(where={"source": {"$in": sources}}, include=[])["ids"]) if sources else set()
    removed = set()
    if keep_sources is not None:
        where = {"source": {"$nin": sorted(keep_sources)}} if keep_sources else None
        removed = set(col.get(where=where, include=[])["ids"])

    to_add = [i for i in new if i not in existing]
    stale = sorted((existing - set(new)) | removed)
    if stale:
        col.delete(ids=stale)
    if to_add:
        texts = [new[i]["text"] for i in to_add]
        col.upsert(ids=to_add, documents=texts, metadatas=[new[i]["meta"] for i in to_add], embeddings=embed(texts))
    return {"added": len(to_add), "unchanged": len(new) - len(to_add), "deleted": len(stale), "total": col.count()}


def all_chunks(col=None) -> list[dict]:
    """Every chunk in the store (used to build the BM25 index)."""
    got = (col or collection()).get(include=["documents", "metadatas"])
    rows = zip(got["ids"], got["documents"], got["metadatas"], strict=True)
    return [{"id": i, "text": t, "meta": m} for i, t, m in rows]
