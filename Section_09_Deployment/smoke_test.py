"""
Smoke test — is the deployed Acme Support Copilot really working?
=================================================================

Calls the endpoints a user would hit and checks the answers make sense. Run it after every deploy
(locally against Docker, or against your Render / Azure URL). Exit code 0 = healthy, 1 = something is broken.

    python Section_09_Deployment/smoke_test.py                                   # http://localhost:8000
    python Section_09_Deployment/smoke_test.py https://acme-copilot.onrender.com
    python Section_09_Deployment/smoke_test.py https://... --expect-commit 3f2a1bc --skip-ai
"""

import argparse
import sys
import time

import httpx
from rich.console import Console

console = Console()


def check(name: str, fn) -> bool:
    start = time.perf_counter()
    try:
        detail = fn()
        console.print(f"✅ {name:28} {(time.perf_counter() - start) * 1000:6.0f} ms  {detail}")
        return True
    except Exception as e:  # report every failure, then keep going
        console.print(f"❌ {name:28} {type(e).__name__}: {str(e)[:120]}")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test a running Acme Support Copilot")
    parser.add_argument("url", nargs="?", default="http://localhost:8000")
    parser.add_argument("--expect-commit", help="fail unless /health reports this git commit (new deploy is live)")
    parser.add_argument("--skip-ai", action="store_true", help="skip endpoints that call an LLM")
    args = parser.parse_args()
    api = httpx.Client(base_url=args.url.rstrip("/"), timeout=90)  # a sleeping free Render service wakes slowly

    def health():
        body = api.get("/health").raise_for_status().json()
        assert body["status"] == "ok"
        if args.expect_commit:
            assert body["commit"].startswith(args.expect_commit), f"running {body['commit']}, not {args.expect_commit}"
        return f"version {body['version']}, commit {body['commit']}, triage {body['triage']}"

    def order():
        body = api.get("/orders/A-1042").raise_for_status().json()
        assert body["product"] == "Silk Saree"
        return f"A-1042 → {body['status']}"

    def chat():
        body = api.post("/chat", json={"message": "Do you ship to Nepal?"}).raise_for_status().json()
        assert body["citations"] and not body["refused"], body["answer"]
        return f"{body['answer'][:60]!r} [{body['citations'][0]['source']}]"

    def triage():
        body = api.post("/tickets/triage", json={"subject": "Charged twice", "message": "UPI debited twice for A-1090"})
        body = body.raise_for_status().json()
        return f"{body['intent']} / {body['priority']} via {body['model']}"

    checks = [("GET /health", health), ("GET /orders/A-1042", order)]
    if not args.skip_ai:
        checks += [("POST /chat (RAG)", chat), ("POST /tickets/triage", triage)]
    console.print(f"[bold]Smoke test: {args.url}[/]")
    ok = all([check(name, fn) for name, fn in checks])  # a list, so every check runs
    console.print("[bold green]Healthy[/]" if ok else "[bold red]Broken — consider rolling back[/]")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
