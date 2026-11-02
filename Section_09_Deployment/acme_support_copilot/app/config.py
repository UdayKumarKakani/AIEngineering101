"""Production configuration: every switch comes from an environment variable (the "12-factor" way).

Locally the defaults just work. In a container, set the variables on the platform (Render, Azure) — never bake them
into the image. API keys (TOGETHER_API_KEY, ...) are not here: app/llm.py reads them from the environment.

    TRIAGE_BACKEND=finetuned  EMBEDDINGS_BACKEND=api  USE_RERANKER=false  STATE_DIR=/app/var  uvicorn app.main:app
"""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings

PROJECT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    version: str = "0.6.0"
    environment: Literal["local", "production"] = "local"
    git_sha: str = "dev"  # set at build time, so /health shows exactly which commit is running

    triage_backend: Literal["llm", "finetuned"] = "llm"

    # Embeddings: "local" = sentence-transformers (needs PyTorch, ~1 GB RAM); "api" = an embeddings API (tiny image).
    # The index must be built with the SAME backend and model that answers queries.
    embeddings_backend: Literal["local", "api"] = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"  # local
    api_embedding_provider: str = "together"  # a provider from app/llm.py PROVIDERS
    api_embedding_model: str = "BAAI/bge-base-en-v1.5"  # check the provider's current embedding models
    use_reranker: bool = True  # the cross-encoder needs PyTorch: switch off in the slim production image

    state_dir: Path = PROJECT_DIR  # must be writable: acme.db, agent_threads.sqlite, chroma_data/
    index_dir: Path = PROJECT_DIR / "index" / "chroma"  # the knowledge-base index (built at deploy time)
    redis_url: str = "redis://localhost:6379/0"


settings = Settings()
