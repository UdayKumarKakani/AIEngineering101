"""Long-term memory per customer, stored in a Chroma collection.

- facts    durable things about the customer ("prefers Hindi", "lives in Pune"), extracted by an LLM
- episodes one-paragraph summaries of past sessions ("last week you asked about...")

Short-term memory is the thread itself (the LangGraph checkpointer). Customers can list and delete what
is stored about them — memory is a privacy feature as much as a technical one.
"""

import hashlib
import time
from functools import cache

import chromadb
from pydantic import BaseModel, Field

from app import llm
from app.agent import settings
from app.rag import store

SAME_TOPIC = 0.75  # a new fact this similar to an old one replaces it ("moved from Pune to Hyderabad")


class Facts(BaseModel):
    facts: list[str] = Field(description="Short third-person facts, e.g. 'Prefers replies in Hindi'")


FACTS_PROMPT = """Extract durable facts about the CUSTOMER from this support conversation: preferences, where they
live, ongoing problems, products they own. Skip small talk, one-off questions and anything about Acme's policies.
Write each fact as a short third-person sentence. Return an empty list if there is nothing worth remembering.

Conversation:
{conversation}"""

EPISODE_PROMPT = """Summarise this support session in at most 2 sentences for the next agent: what the customer
wanted and how it ended (include order ids and ticket numbers).

Conversation:
{conversation}"""


@cache
def collection():
    client = chromadb.PersistentClient(path=str(settings.MEMORY_DIR))
    return client.get_or_create_collection(settings.MEMORY_COLLECTION, metadata={"hnsw:space": "cosine"})


def _add(customer_id: int, text: str, kind: str, col) -> str:
    memory_id = f"{customer_id}-{kind}-" + hashlib.sha256(text.encode()).hexdigest()[:12]
    col.upsert(ids=[memory_id], documents=[text], embeddings=store.embed([text]),
               metadatas=[{"customer_id": customer_id, "kind": kind, "ts": time.time()}])  # fmt: skip
    return memory_id


def save_fact(customer_id: int, fact: str, col=None) -> str:
    """Store a fact; if an existing fact is about the same thing, the new one replaces it."""
    col = col or collection()
    where = {"$and": [{"customer_id": customer_id}, {"kind": "fact"}]}
    if col.count():
        near = col.query(query_embeddings=store.embed([fact]), n_results=1, where=where, include=["distances"])
        if near["ids"][0] and 1 - near["distances"][0][0] >= SAME_TOPIC:
            col.delete(ids=near["ids"][0])
    return _add(customer_id, fact, "fact", col)


def remember(customer_id: int, conversation: str, col=None) -> list[str]:
    """Extract facts from a finished conversation and store them. Returns the facts saved."""
    facts, _ = llm.chat_json(FACTS_PROMPT.format(conversation=conversation), Facts, model=settings.MEMORY_MODEL,
                             temperature=0)  # fmt: skip
    for fact in facts.facts:
        save_fact(customer_id, fact, col)
    return facts.facts


def save_episode(customer_id: int, conversation: str, col=None) -> str:
    summary = llm.chat(EPISODE_PROMPT.format(conversation=conversation), model=settings.MEMORY_MODEL,
                       temperature=0, max_tokens=150).text.strip()  # fmt: skip
    _add(customer_id, summary, "episode", col or collection())
    return summary


def recall(customer_id: int, query: str, k: int = 5, col=None) -> list[str]:
    """The facts most relevant to the current question — not everything we know."""
    col = col or collection()
    where = {"$and": [{"customer_id": customer_id}, {"kind": "fact"}]}
    if not col.get(where=where, limit=1)["ids"]:
        return []
    r = col.query(query_embeddings=[store.embed_query(query)], n_results=k, where=where)
    return r["documents"][0]


def recent_episodes(customer_id: int, n: int = 2, col=None) -> list[str]:
    got = (col or collection()).get(where={"$and": [{"customer_id": customer_id}, {"kind": "episode"}]},
                                    include=["documents", "metadatas"])  # fmt: skip
    pairs = sorted(zip(got["metadatas"], got["documents"], strict=True), key=lambda p: p[0]["ts"], reverse=True)
    return [doc for _, doc in pairs[:n]]


def list_memories(customer_id: int, col=None) -> list[dict]:
    got = (col or collection()).get(where={"customer_id": customer_id}, include=["documents", "metadatas"])
    rows = zip(got["ids"], got["documents"], got["metadatas"], strict=True)
    return sorted(({"id": i, "text": d, "kind": m["kind"], "ts": m["ts"]} for i, d, m in rows), key=lambda r: r["ts"])


def forget(customer_id: int, memory_id: str | None = None, col=None) -> int:
    """Delete one memory, or all memories of a customer. Returns how many were deleted."""
    col = col or collection()
    ids = [m["id"] for m in list_memories(customer_id, col) if memory_id in (None, m["id"])]
    if ids:
        col.delete(ids=ids)
    return len(ids)
