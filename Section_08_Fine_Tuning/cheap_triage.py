# ruff: noqa: E402  (settings sit above the imports on purpose, so models are easy to change)
"""
Cheap Triage — does your fine-tuned 0.6B model beat the LLM prompt?
====================================================================

Compares the two triage backends of the Acme Support Copilot:
- llm        the Section 5 prompt (27 labels, rules, few-shot examples) on a large model, with a cascade
- finetuned  your LoRA-tuned Qwen3-0.6B served by Ollama as "acme-intent", with a 12-word prompt

on (a) the 200 held-out Bitext test messages (intent accuracy) and (b) the 20 Acme sample tickets
(intent + priority), measuring latency, prompt tokens and cost per 1,000 tickets.
Writes eval/finetune_results.csv and eval/finetune_report.md — the milestone check for Section 8.

    python Section_08_Fine_Tuning/cheap_triage.py --prepare            # create the seeded data splits (once)
    python Section_08_Fine_Tuning/cheap_triage.py                      # llm (fast → strong) vs finetuned
    python Section_08_Fine_Tuning/cheap_triage.py --llm-models local   # compare against the free local model
    python Section_08_Fine_Tuning/cheap_triage.py --limit 50           # quicker run

The fine-tuned model must be in Ollama first: see the notebook, or the project README ("Serve the fine-tuned model").
"""

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
LLM_MODELS = ("fast", "strong")  # aliases from MODELS in app/llm.py for the LLM backend (cascade)
FINETUNED_MODEL = "finetuned"  # alias for the fine-tuned model ("finetuned" = Ollama, "finetuned_vllm" = vLLM)
# ---------------------------------------------------------------------------

import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path

import tiktoken
from rich.console import Console
from rich.table import Table

PROJECT = Path(__file__).resolve().parent / "acme_support_copilot"
sys.path.insert(0, str(PROJECT))

from app import intent_model, llm, triage  # needs the project on sys.path first
from finetune import data

console = Console()


def run_backend(name: str, rows: list[dict], fn) -> dict:
    """fn(row) -> (intent, priority or None, cost in ₹). Errors count as wrong answers."""
    results = []
    for row in rows:
        start = time.perf_counter()
        try:
            intent, priority, cost = fn(row)
        except llm.LLMError as e:
            intent, priority, cost = "ERROR", None, 0.0
            if "ERROR" not in [r["intent"] for r in results]:
                console.print(f"[yellow]{name}: {e}[/]")
        results.append({"backend": name, "text": row["text"][:80], "expected": row["intent"], "intent": intent,
                        "expected_priority": row.get("priority"), "priority": priority,
                        "latency_s": round(time.perf_counter() - start, 3), "cost_inr": cost})  # fmt: skip
    return {"name": name, "rows": results}


def llm_backend(models):
    def fn(row):
        out = triage.triage(row.get("subject", ""), row["text"], models=models, backend="llm")
        return out.result.intent, out.result.priority, out.cost_inr

    return fn


def finetuned_backend(row):
    if row.get("subject") is not None:  # Acme ticket: full triage (fine-tuned intent + rule-based priority)
        out = triage.triage(row["subject"], row["text"], backend="finetuned")
        if out.model != llm.resolve(FINETUNED_MODEL)["model"]:
            raise llm.LLMError("fine-tuned model unavailable (triage fell back to the LLM)")
        return out.result.intent, out.result.priority, out.cost_inr
    intent, r = intent_model.classify(row["text"], model=FINETUNED_MODEL)
    return intent, None, r.cost_inr


def prompt_tokens(system_prompt: str, rows: list[dict]) -> float:
    """Average input tokens per call: the system prompt is re-sent with every message."""
    enc = tiktoken.get_encoding("o200k_base")
    return len(enc.encode(system_prompt)) + statistics.mean(len(enc.encode(r["text"])) for r in rows)


def summarize(backend: dict, bitext: int, tokens: float) -> dict:
    rows = backend["rows"]
    test, acme = rows[:bitext], rows[bitext:]
    return {
        "backend": backend["name"],
        "bitext_intent_acc": sum(r["intent"] == r["expected"] for r in test) / max(len(test), 1),
        "invalid_or_error": sum(r["intent"] not in triage.INTENTS for r in rows) / max(len(rows), 1),
        "acme_intent_acc": sum(r["intent"] == r["expected"] for r in acme) / max(len(acme), 1),
        "acme_priority_acc": sum(r["priority"] == r["expected_priority"] for r in acme) / max(len(acme), 1),
        "median_latency_s": statistics.median(r["latency_s"] for r in rows),
        "prompt_tokens": tokens,
        "cost_per_1000_inr": sum(r["cost_inr"] for r in rows) / len(rows) * 1000,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare LLM triage with the fine-tuned intent model.")
    parser.add_argument("--prepare", action="store_true", help="create data/finetune splits and stop")
    parser.add_argument("--llm-models", help="Comma-separated aliases for the LLM backend, e.g. fast,strong or local")
    parser.add_argument("--limit", type=int, default=200, help="how many Bitext test messages to use (max 200)")
    args = parser.parse_args()
    if args.prepare:
        console.print(data.prepare())
        return

    llm_models = tuple(args.llm_models.split(",")) if args.llm_models else LLM_MODELS
    test = data.load_split("test")[: args.limit]
    samples = [json.loads(line) for line in (PROJECT / "eval" / "triage_samples.jsonl").read_text().splitlines()]
    acme = [{"subject": s["subject"], "text": s["message"], "intent": s["expected_intent"],
             "priority": s["expected_priority"]} for s in samples]  # fmt: skip
    rows = test + acme

    backends = [
        run_backend(f"llm ({' → '.join(llm_models)})", rows, llm_backend(llm_models)),
        run_backend(f"finetuned ({llm.resolve(FINETUNED_MODEL)['model']})", rows, finetuned_backend),
    ]
    tokens = [prompt_tokens(triage.TRIAGE_SYSTEM, rows), prompt_tokens(intent_model.SYSTEM_PROMPT, rows)]
    summaries = [summarize(b, len(test), t) for b, t in zip(backends, tokens, strict=True)]

    table = Table(title=f"Triage backends — {len(test)} Bitext test messages + {len(acme)} Acme tickets")
    for col in ("Backend", "Intent acc. (Bitext)", "Intent acc. (Acme)", "Priority acc. (Acme)", "Invalid/err",
                "Median latency", "Prompt tokens", "₹ per 1,000"):  # fmt: skip
        table.add_column(col)
    for s in summaries:
        table.add_row(s["backend"], f"{s['bitext_intent_acc']:.0%}", f"{s['acme_intent_acc']:.0%}",
                      f"{s['acme_priority_acc']:.0%}", f"{s['invalid_or_error']:.0%}", f"{s['median_latency_s']:.2f}s",
                      f"~{s['prompt_tokens']:.0f}", f"{s['cost_per_1000_inr']:.2f}")  # fmt: skip
    console.print(table)
    save_report(backends, summaries, len(test))


def save_report(backends: list[dict], summaries: list[dict], n_test: int) -> None:
    all_rows = [r for b in backends for r in b["rows"]]
    with (PROJECT / "eval" / "finetune_results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    md = ["# Cheap triage — LLM prompt vs fine-tuned Qwen3-0.6B", "",
          f"Evaluated on {n_test} held-out Bitext test messages (intent) and the 20 Acme sample tickets "
          "(intent + priority). The fine-tuned model predicts the intent; its priority comes from rules "
          "(`rule_priority` in app/triage.py).", "",
          "| Backend | Intent acc. (Bitext) | Intent acc. (Acme) | Priority acc. (Acme) | Invalid/errors | "
          "Median latency (s) | Prompt tokens | ₹ per 1,000 tickets |",
          "|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for s in summaries:
        md.append(f"| {s['backend']} | {s['bitext_intent_acc']:.0%} | {s['acme_intent_acc']:.0%} | "
                  f"{s['acme_priority_acc']:.0%} | {s['invalid_or_error']:.0%} | {s['median_latency_s']:.2f} | "
                  f"~{s['prompt_tokens']:.0f} | {s['cost_per_1000_inr']:.2f} |")  # fmt: skip
    md += ["", "Self-hosted models have no per-token price; their cost is the machine (see Section 9 for sizing)."]
    (PROJECT / "eval" / "finetune_report.md").write_text("\n".join(md) + "\n")
    console.print("[dim]Saved eval/finetune_results.csv and eval/finetune_report.md[/]\n")


if __name__ == "__main__":
    main()
