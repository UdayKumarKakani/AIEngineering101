# ruff: noqa: E402  (settings sit above the imports on purpose, so models are easy to change)
"""
Smart Inbox — run the Acme Support Copilot's AI features end to end
====================================================================

1. Triage the 20 labelled sample tickets (intent, priority, summary) and log
   accuracy, latency and cost for every ticket — the milestone check for this section.
2. Read the sample attachments (invoice photo, UPI error screenshot) with a vision model.
3. Stream a draft reply to a real ticket, token by token.

Model IDs live at the top of acme_support_copilot/app/llm.py (MODELS). Choose which of them
to use here with --models. Run from the repo root with the course environment active:

    python Section_05_LLM_Engineering/smart_inbox.py                      # everything, Together AI cascade
    python Section_05_LLM_Engineering/smart_inbox.py --models local       # free, on your laptop (Ollama)
    python Section_05_LLM_Engineering/smart_inbox.py --compare            # fast vs strong vs cascade
    python Section_05_LLM_Engineering/smart_inbox.py --only reply --ticket 17
"""

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
TRIAGE_MODELS = ("fast", "strong")  # aliases from MODELS in app/llm.py — cheap first, then escalate
VISION_MODELS = ("vision",)
REPLY_MODEL = "fast"
DEFAULT_TICKET_ID = 1
# ---------------------------------------------------------------------------

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT = Path(__file__).resolve().parent / "acme_support_copilot"
sys.path.insert(0, str(PROJECT))

from app import llm, triage  # needs the project on sys.path first

SAMPLES = PROJECT / "eval" / "triage_samples.jsonl"
ATTACHMENTS = PROJECT / "data" / "attachments"
console = Console()


def run_triage(models: tuple[str, ...], save: bool = True) -> dict:
    samples = [json.loads(line) for line in SAMPLES.read_text().splitlines() if line.strip()]
    table = Table(title=f"Ticket triage — models: {' → '.join(models)}")
    for col in ("#", "Subject", "Intent (expected)", "Priority", "Answered by", "Time", "Cost ₹"):
        table.add_column(col)

    rows = []
    for s in samples:
        try:
            out = triage.triage(s["subject"], s["message"], models=models)
            r = out.result
            row = {
                "id": s["id"], "subject": s["subject"],
                "intent": r.intent, "expected_intent": s["expected_intent"],
                "priority": r.priority, "expected_priority": s["expected_priority"],
                "summary": r.summary, "model": out.model, "escalated": len(out.tried) > 1,
                "latency_s": round(out.latency_s, 2), "cost_inr": round(out.cost_inr, 5),
            }  # fmt: skip
        except llm.LLMError as e:
            row = {"id": s["id"], "subject": s["subject"], "intent": "ERROR", "expected_intent": s["expected_intent"],
                   "priority": "-", "expected_priority": s["expected_priority"], "summary": str(e)[:80],
                   "model": "-", "escalated": False, "latency_s": 0.0, "cost_inr": 0.0}  # fmt: skip
        rows.append(row)
        ok_i = "✅" if row["intent"] == row["expected_intent"] else "❌"
        ok_p = "✅" if row["priority"] == row["expected_priority"] else "❌"
        table.add_row(
            str(row["id"]), row["subject"][:28],
            f"{ok_i} {row['intent']} ({row['expected_intent']})" if ok_i == "❌" else f"{ok_i} {row['intent']}",
            f"{ok_p} {row['priority']}", row["model"].split("/")[-1] + (" ↑" if row["escalated"] else ""),
            f"{row['latency_s']:.1f}s", f"{row['cost_inr']:.4f}",
        )  # fmt: skip

    console.print(table)
    summary = {
        "models": " → ".join(models),
        "intent_accuracy": sum(r["intent"] == r["expected_intent"] for r in rows) / len(rows),
        "priority_accuracy": sum(r["priority"] == r["expected_priority"] for r in rows) / len(rows),
        "escalations": sum(r["escalated"] for r in rows),
        "errors": sum(r["intent"] == "ERROR" for r in rows),
        "median_latency_s": statistics.median(r["latency_s"] for r in rows),
        "total_cost_inr": sum(r["cost_inr"] for r in rows),
    }
    per_1000 = summary["total_cost_inr"] / len(rows) * 1000
    console.print(
        f"Intent accuracy [bold]{summary['intent_accuracy']:.0%}[/] | priority accuracy "
        f"[bold]{summary['priority_accuracy']:.0%}[/] | escalated {summary['escalations']} | "
        f"errors {summary['errors']} | median {summary['median_latency_s']:.1f}s | "
        f"total ₹{summary['total_cost_inr']:.4f} (≈ ₹{per_1000:.2f} per 1,000 tickets)\n"
    )
    if save:
        save_report(rows, summary)
    return summary


def save_report(rows: list[dict], summary: dict) -> None:
    csv_path = PROJECT / "eval" / "triage_results.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    md = [
        "# Triage evaluation",
        "",
        f"- Models: `{summary['models']}`",
        f"- Intent accuracy: **{summary['intent_accuracy']:.0%}**",
        f"- Priority accuracy: **{summary['priority_accuracy']:.0%}**",
        f"- Escalations to a stronger model: {summary['escalations']} / {len(rows)}",
        f"- Median latency: {summary['median_latency_s']:.2f} s",
        f"- Total cost for {len(rows)} tickets: ₹{summary['total_cost_inr']:.4f}",
        "",
        "| # | Subject | Intent | Expected | Priority | Expected | Model | Latency (s) | Cost (₹) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        md.append(
            f"| {r['id']} | {r['subject']} | {r['intent']} | {r['expected_intent']} | {r['priority']} | "
            f"{r['expected_priority']} | {r['model']} | {r['latency_s']} | {r['cost_inr']} |"
        )
    (PROJECT / "eval" / "triage_report.md").write_text("\n".join(md) + "\n")
    console.print(f"[dim]Saved {csv_path.relative_to(PROJECT.parent)} and eval/triage_report.md[/]\n")


def run_compare() -> None:
    """The quality / latency / cost triangle on the same 20 tickets."""
    results = [run_triage(models, save=False) for models in (("fast",), ("strong",), TRIAGE_MODELS)]
    table = Table(title="Routing comparison")
    for col in ("Models", "Intent acc.", "Priority acc.", "Escalated", "Median time", "Cost (20 tickets)"):
        table.add_column(col)
    for r in results:
        table.add_row(
            r["models"], f"{r['intent_accuracy']:.0%}", f"{r['priority_accuracy']:.0%}", str(r["escalations"]),
            f"{r['median_latency_s']:.1f}s", f"₹{r['total_cost_inr']:.4f}",
        )  # fmt: skip
    console.print(table)


def run_attachments(models: tuple[str, ...]) -> None:
    console.rule("Attachments (vision)")
    for name in ("invoice_A-1042.png", "upi_payment_failed.png"):
        path = ATTACHMENTS / name
        try:
            out = triage.read_attachment(path.read_bytes(), "image/png", models=models)
        except llm.LLMError as e:
            console.print(f"[red]{name}: {e}[/]")
            continue
        console.print(f"[bold]{name}[/] → {out.result.model_dump()}")
        console.print(f"[dim]  {out.model} · {out.latency_s:.1f}s · ₹{out.cost_inr:.4f}[/]")
    console.print()


def run_reply(ticket_id: int, model: str) -> None:
    console.rule(f"Draft reply for ticket #{ticket_id} (streaming)")
    seed = json.loads((PROJECT / "data" / "seed.json").read_text())
    ticket = next(t for t in seed["tickets"] if t["id"] == ticket_id)
    customer = next(c for c in seed["customers"] if c["id"] == ticket["customer_id"])
    order = next((o for o in seed["orders"] if o["id"] == ticket["order_id"]), None)
    console.print(f"[dim]Customer wrote: {ticket['message']}[/]\n")
    for piece in triage.stream_draft_reply(ticket, customer, order, model=model):
        print(piece, end="", flush=True)
    print("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Smart Inbox AI features.")
    parser.add_argument("--models", help="Comma-separated aliases from app/llm.py, e.g. fast,strong or local")
    parser.add_argument("--only", choices=["triage", "attachments", "reply"], help="Run just one part")
    parser.add_argument("--compare", action="store_true", help="Compare fast vs strong vs cascade on triage")
    parser.add_argument("--ticket", type=int, default=DEFAULT_TICKET_ID, help="Ticket id for the draft reply")
    args = parser.parse_args()

    chosen = tuple(args.models.split(",")) if args.models else None
    if args.compare:
        run_compare()
        return
    if args.only in (None, "triage"):
        run_triage(chosen or TRIAGE_MODELS)
    if args.only in (None, "attachments"):
        run_attachments(VISION_MODELS)  # needs a model that can see images
    if args.only in (None, "reply"):
        run_reply(args.ticket, chosen[0] if chosen else REPLY_MODEL)


if __name__ == "__main__":
    main()
