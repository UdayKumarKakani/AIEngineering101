"""Test setup: every test gets a fresh in-memory database loaded with the seed data."""

import json
import uuid

import chromadb
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import llm
from app.agent import memory, service
from app.agent import tools as agent_tools
from app.agent.graph import build_graph
from app.db import Base, get_db
from app.main import app
from app.rag import ingest, settings, store
from app.seed import SEED_FILE, load_seed
from tests.fake_chat_model import FakeChatModel
from tests.fake_embed import fake_embed
from tests.fake_llm import FakeLLM


@pytest.fixture
def session_factory(monkeypatch):
    """A fresh in-memory database with the seed data; the agent's tools use it too."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    with TestingSession() as db:
        load_seed(db)
    monkeypatch.setattr(agent_tools, "SessionFactory", TestingSession)
    return TestingSession


@pytest.fixture
def client(session_factory):
    TestingSession = session_factory

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so the app's startup hook (real acme.db) does not run.
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def seed():
    return json.loads(SEED_FILE.read_text())


def new_collection():
    """A fresh in-memory Chroma collection with a unique name."""
    name = f"test-{uuid.uuid4().hex[:8]}"
    return chromadb.EphemeralClient().create_collection(name, metadata={"hnsw:space": "cosine"})


@pytest.fixture(scope="session")
def kb_collection():
    """The real knowledge base, indexed once per test run with the fake embedder (no OCR, no downloads)."""
    mp = pytest.MonkeyPatch()
    mp.setattr(store, "embed", fake_embed)
    col = new_collection()
    ingest.ingest(ocr=False, col=col)
    mp.undo()
    return col


@pytest.fixture
def rag_env(monkeypatch, kb_collection):
    """Point the RAG pipeline at the test index, with the fake embedder and no re-ranker model."""
    monkeypatch.setattr(store, "embed", fake_embed)
    monkeypatch.setattr(store, "collection", lambda: kb_collection)
    monkeypatch.setattr(settings, "USE_RERANKER", False)
    return kb_collection


@pytest.fixture
def memory_col(monkeypatch):
    """An empty in-memory collection for long-term memories (fake embedder)."""
    monkeypatch.setattr(store, "embed", fake_embed)
    col = new_collection()
    monkeypatch.setattr(memory, "collection", lambda: col)
    return col


@pytest.fixture
def agent(monkeypatch, session_factory, rag_env, memory_col):
    """The real agent graph with a scripted model and an in-memory checkpointer. Script it via agent.responses."""
    model = FakeChatModel()
    graph = build_graph(checkpointer=InMemorySaver(), model=model)
    monkeypatch.setattr(service, "graph", lambda: graph)
    return model


@pytest.fixture
def fake(monkeypatch, rag_env):
    """/chat against the test index, with a scripted LLM (set fake.replies) and a dummy key."""
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake = FakeLLM([])
    monkeypatch.setattr(llm, "chat", fake.chat)
    monkeypatch.setattr(llm, "stream_chat", fake.stream_chat)
    return fake
