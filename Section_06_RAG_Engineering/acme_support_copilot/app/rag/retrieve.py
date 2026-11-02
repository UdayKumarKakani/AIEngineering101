"""Retrieval: dense (meaning), BM25 (exact words), hybrid with reciprocal rank fusion, and re-ranking.

Every function returns chunks as dicts: {"id", "text", "meta", "score"}, best first.
"""

import operator
import re
from functools import cache

from rank_bm25 import BM25Okapi

from app.rag import settings, store


# ---------------------------------------------------------------------------
# Metadata filters (access control and freshness)
# ---------------------------------------------------------------------------
def access_filter(audience: str = "customer", include_superseded: bool = False) -> dict:
    """Customers see only customer documents; support agents also see internal SOPs. Old versions are hidden."""
    audiences = ["customer"] if audience == "customer" else ["customer", "internal"]
    conditions = [{"audience": {"$in": audiences}}]
    if not include_superseded:
        conditions.append({"status": "current"})
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def combine(*filters: dict | None) -> dict | None:
    parts = [f for f in filters if f]
    return None if not parts else parts[0] if len(parts) == 1 else {"$and": parts}


OPERATORS = {
    "$eq": operator.eq,
    "$ne": operator.ne,
    "$in": lambda value, options: value in options,
    "$nin": lambda value, options: value not in options,
}


def matches(meta: dict, where: dict | None) -> bool:
    """Evaluate a Chroma-style filter in Python (for BM25, which runs outside Chroma)."""
    if not where:
        return True
    if "$and" in where:
        return all(matches(meta, w) for w in where["$and"])
    if "$or" in where:
        return any(matches(meta, w) for w in where["$or"])
    for field, cond in where.items():
        op, expected = next(iter(cond.items())) if isinstance(cond, dict) else ("$eq", cond)
        if not OPERATORS[op](meta.get(field), expected):
            return False
    return True


# ---------------------------------------------------------------------------
# Retrievers
# ---------------------------------------------------------------------------
def dense(query: str, k: int = settings.CANDIDATES, where: dict | None = None, col=None) -> list[dict]:
    """Nearest chunks by embedding similarity (meaning)."""
    col = col or store.collection()
    if col.count() == 0:
        return []
    r = col.query(
        query_embeddings=[store.embed_query(query)],
        n_results=min(k, col.count()),
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    return [
        {"id": i, "text": t, "meta": m, "score": 1 - d}  # cosine distance → similarity
        for i, t, m, d in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0], strict=True)
    ]


def tokenize(text: str) -> list[str]:
    """Lowercase words; keeps codes like a-1042 and 20000mah together."""
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


_bm25_cache: dict = {}


def _bm25_index(col):
    """BM25 over all chunks in the store, rebuilt when the collection changes size."""
    key = (id(col), col.count())
    if key not in _bm25_cache:
        chunks = store.all_chunks(col)
        _bm25_cache.clear()
        _bm25_cache[key] = (BM25Okapi([tokenize(c["text"]) for c in chunks]), chunks)
    return _bm25_cache[key]


def bm25(query: str, k: int = settings.CANDIDATES, where: dict | None = None, col=None) -> list[dict]:
    """Keyword search: great for exact terms, product names, codes and numbers."""
    col = col or store.collection()
    if col.count() == 0:
        return []
    index, chunks = _bm25_index(col)
    scores = index.get_scores(tokenize(query))
    ranked = sorted(zip(scores, range(len(chunks)), strict=True), reverse=True)
    results = [{**chunks[i], "score": float(s)} for s, i in ranked if s > 0 and matches(chunks[i]["meta"], where)]
    return results[:k]


def rrf(rankings: list[list[dict]], k: int = 60) -> list[dict]:
    """Reciprocal rank fusion: a chunk ranked high by any retriever ends up high. Scores are ignored."""
    scores, by_id = {}, {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking):
            scores[chunk["id"]] = scores.get(chunk["id"], 0) + 1 / (k + rank + 1)
            by_id.setdefault(chunk["id"], chunk)
    return [{**by_id[i], "score": scores[i]} for i in sorted(scores, key=scores.get, reverse=True)]


def hybrid(query: str, k: int = settings.CANDIDATES, where: dict | None = None, col=None) -> list[dict]:
    return rrf([dense(query, k, where, col), bm25(query, k, where, col)])[:k]


@cache
def reranker():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(settings.RERANK_MODEL)


def rerank(query: str, chunks: list[dict], top_n: int = settings.TOP_K) -> list[dict]:
    """A cross-encoder reads query and chunk TOGETHER — slower, much more accurate than embeddings."""
    if not chunks:
        return []
    scores = reranker().predict([(query, c["text"]) for c in chunks])
    ranked = sorted(zip(scores, range(len(chunks)), strict=True), reverse=True)[:top_n]
    return [{**chunks[i], "score": float(s)} for s, i in ranked]


def retrieve(
    query: str,
    k: int = settings.TOP_K,
    audience: str = "customer",
    where: dict | None = None,
    mode: str = "hybrid",
    use_reranker: bool | None = None,
    col=None,
) -> list[dict]:
    """The production retriever: access filter → hybrid search → cross-encoder re-rank → top k."""
    use_reranker = settings.USE_RERANKER if use_reranker is None else use_reranker
    where = combine(access_filter(audience), where)
    search = {"dense": dense, "bm25": bm25, "hybrid": hybrid}[mode]
    candidates = search(query, settings.CANDIDATES if use_reranker else k, where, col)
    return rerank(query, candidates, k) if use_reranker else candidates[:k]
