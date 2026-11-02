"""Production configuration and deployment files."""

import re
from pathlib import Path

import pytest
import yaml

from app import llm
from app.config import Settings
from app.rag import settings as rag_settings
from app.rag import store

PROJECT = Path(__file__).resolve().parent.parent


def test_settings_come_from_environment_variables(monkeypatch, tmp_path):
    monkeypatch.setenv("TRIAGE_BACKEND", "finetuned")
    monkeypatch.setenv("EMBEDDINGS_BACKEND", "api")
    monkeypatch.setenv("USE_RERANKER", "false")
    monkeypatch.setenv("STATE_DIR", str(tmp_path))
    monkeypatch.setenv("GIT_SHA", "abc123")
    s = Settings()
    assert (s.triage_backend, s.embeddings_backend, s.use_reranker) == ("finetuned", "api", False)
    assert s.state_dir == tmp_path and s.git_sha == "abc123"


def test_invalid_settings_fail_fast(monkeypatch):
    monkeypatch.setenv("TRIAGE_BACKEND", "magic")
    with pytest.raises(ValueError):
        Settings()


def test_health_reports_the_running_commit(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "git_sha", "abc123")
    assert client.get("/health").json()["commit"] == "abc123"


def test_api_embeddings_need_no_pytorch(monkeypatch):
    calls = []

    def fake_embed(texts, model, provider="together", batch_size=64):
        calls.append((len(texts), model, provider))
        return [[1.0, 0.0]] * len(texts)

    monkeypatch.setattr(rag_settings, "EMBEDDINGS_BACKEND", "api")
    monkeypatch.setattr(rag_settings, "EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")
    monkeypatch.setattr(llm, "embed", fake_embed)
    assert store.embed(["a", "b"]) == [[1.0, 0.0], [1.0, 0.0]]
    assert calls == [(2, "BAAI/bge-base-en-v1.5", "together")]


def test_llm_embed_batches_and_keeps_order(monkeypatch):
    class Item:
        def __init__(self, index, embedding):
            self.index, self.embedding = index, embedding

    class FakeClient:
        class embeddings:  # noqa: N801  (mimics client.embeddings.create)
            @staticmethod
            def create(model, input):
                return type("R", (), {"data": [Item(i, [float(len(t))]) for i, t in reversed(list(enumerate(input)))]})

    monkeypatch.setattr(llm, "_openai_client", lambda provider: FakeClient)
    assert llm.embed(["a", "bb", "ccc"], "m", batch_size=2) == [[1.0], [2.0], [3.0]]


# ---- Deployment files -------------------------------------------------------------------
def test_dockerignore_keeps_secrets_out_of_the_image():
    ignored = (PROJECT / ".dockerignore").read_text().split()
    for pattern in (".env", ".env.*", "models/", "*.sqlite*", ".git"):
        assert pattern in ignored
    assert "index/" not in ignored  # the prebuilt knowledge-base index ships in the image


def test_dockerfile_runs_as_non_root_and_binds_all_interfaces():
    dockerfile = (PROJECT / "Dockerfile").read_text()
    assert "USER appuser" in dockerfile and "--host 0.0.0.0" in dockerfile
    assert "requirements.prod.txt" in dockerfile
    assert not re.search(r"^COPY .*\.env|^COPY \. ", dockerfile, re.MULTILINE)  # never copy secrets or everything


def test_prod_requirements_have_no_pytorch():
    reqs = (PROJECT / "requirements.prod.txt").read_text().lower()
    assert not re.search(r"^(torch|sentence-transformers|transformers)\b", reqs, re.MULTILINE)
    assert all("==" in line for line in reqs.splitlines() if line and not line.startswith("#"))  # pinned


@pytest.mark.parametrize("workflow", ["ci.yml", "deploy.yml"])
def test_workflows_are_valid_yaml_and_run_the_tests(workflow):
    wf = yaml.safe_load((PROJECT / ".github" / "workflows" / workflow).read_text())
    steps = [s.get("run", "") for job in wf["jobs"].values() for s in job.get("steps", [])]
    assert any("pytest" in s for s in steps) and any("ruff check" in s for s in steps)


def test_deploy_needs_tests_and_never_prints_secrets():
    text = (PROJECT / ".github" / "workflows" / "deploy.yml").read_text()
    wf = yaml.safe_load(text)
    assert wf["jobs"]["build"]["needs"] == "test"
    assert not re.search(r"echo .*secrets\.", text)
