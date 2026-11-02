from app.config import settings


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["version"] == settings.version
    assert body["triage"] in ("llm", "finetuned") and body["embeddings"] in ("local", "api")
