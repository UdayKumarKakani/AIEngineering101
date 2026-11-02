# ruff: noqa: E402  (settings sit above the imports on purpose, so models are easy to change)
"""
Knowledge Answers — run and evaluate the Acme Support Copilot's RAG pipeline
==============================================================================

1. Index the knowledge base (load → clean → chunk → embed → store), idempotently.
2. Retrieval eval: recall@1, recall@5 and MRR for dense, BM25, hybrid and hybrid + re-rank.
3. Answer eval on the 25 questions in eval/questions.jsonl: correct answers vs correct refusals,
   right source cited, latency and cost.
4. RAGAS (--ragas): faithfulness, answer relevancy, context precision and context recall.

Writes eval/rag_results.csv and eval/rag_report.md in the project — the milestone check for Section 6.
Run from the repo root with the course environment active:

    python Section_06_RAG_Engineering/knowledge_answers.py --ingest                 # build the index first
    python Section_06_RAG_Engineering/knowledge_answers.py                          # retrieval + answers
    python Section_06_RAG_Engineering/knowledge_answers.py --models local --ragas   # free, on your laptop
    python Section_06_RAG_Engineering/knowledge_answers.py --ask "Do you ship to Nepal?"
"""

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
ANSWER_MODELS = ("fast", "strong", "local")  # aliases from MODELS in app/llm.py, tried in order
JUDGE_MODEL = "strong"  # RAGAS evaluator — use a different model from the one answering when you can
# ---------------------------------------------------------------------------

import argparse
import asyncio
import csv
import json
import os
import statistics
import sys
import time
import warnings
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT = Path(__file__).resolve().parent / "acme_support_copilot"
sys.path.insert(0, str(PROJECT))

from app import llm  # needs the project on sys.path first
from app.rag import answer, ingest, retrieve, settings

QUESTIONS = PROJECT / "eval" / "questions.jsonl"
console = Console()
warnings.filterwarnings("ignore", category=DeprecationWarning)


def load_questions() -> list[dict]:
    return [json.loads(line) for line in QUESTIONS.read_text().splitlines() if line.strip()]


def run_ingest(rebuild: bool) -> None:
    if rebuild:
        import shutil

        shutil.rmtree(settings.INDEX_DIR, ignore_errors=True)
    stats = ingest.ingest(ocr=llm.is_available(settings.OCR_MODEL))
    console.print(f"Indexed: added {stats['added']}, unchanged {stats['unchanged']}, deleted {stats['deleted']} "
                  f"→ {stats['total']} chunks ({stats['seconds']}s)\n")  # fmt: skip


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
def run_retrieval_eval() -> list[dict]:
    """Which retriever puts the right document at the top? Answerable questions only."""
    questions = [q for q in load_questions() if q["answerable"]]
    where = retrieve.access_filter("customer")
    methods = {
        "dense": lambda q: retrieve.dense(q, 10, where),
        "bm25": lambda q: retrieve.bm25(q, 10, where),
        "hybrid (RRF)": lambda q: retrieve.hybrid(q, 10, where),
        "hybrid + re-rank": lambda q: retrieve.retrieve(q, k=10, use_reranker=True),
    }
    methods["hybrid + re-rank"]("warm up")  # load the cross-encoder before timing
    table = Table(title=f"Retrieval on {len(questions)} answerable questions")
    for col in ("Method", "Recall@1", "Recall@5", "MRR", "Latency"):
        table.add_column(col)
    rows = []
    for name, search in methods.items():
        start, ranks = time.perf_counter(), []
        for q in questions:
            sources = [c["meta"]["source"] for c in search(q["question"])]
            ranks.append(sources.index(q["source"]) + 1 if q["source"] in sources else None)
        n = len(questions)
        row = {
            "method": name,
            "recall@1": sum(r == 1 for r in ranks) / n,
            "recall@5": sum(r is not None and r <= 5 for r in ranks) / n,
            "mrr": sum(1 / r for r in ranks if r) / n,
            "latency_ms": (time.perf_counter() - start) / n * 1000,
        }
        rows.append(row)
        table.add_row(name, f"{row['recall@1']:.2f}", f"{row['recall@5']:.2f}", f"{row['mrr']:.2f}",
                      f"{row['latency_ms']:.0f} ms")  # fmt: skip
    console.print(table)
    return rows


# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------
def run_answer_eval(models: tuple[str, ...]) -> tuple[list[dict], dict]:
    table = Table(title=f"Answers — models: {' → '.join(models)}")
    for col in ("#", "Question", "Expected", "Got", "Cited", "Time", "Cost ₹"):
        table.add_column(col)
    rows = []
    for i, q in enumerate(load_questions(), start=1):
        try:
            r = answer.answer(q["question"], models=models)
        except llm.LLMError as e:
            console.print(f"[red]{i}: {e}[/]")
            continue
        cited = sorted({c["source"] for c in r.citations})
        refusal_ok = r.refused != q["answerable"]
        source_ok = (not q["answerable"]) or q["source"] in cited
        rows.append({
            "question": q["question"], "answerable": q["answerable"], "expected_source": q["source"],
            "reference": q["reference"], "answer": r.answer, "refused": r.refused, "refusal_ok": refusal_ok,
            "cited": ";".join(cited), "source_ok": source_ok, "guardrail": r.guardrail or "",
            "contexts": [c["text"] for c in r.chunks], "model": r.model,
            "latency_s": round(r.latency_s, 2), "cost_inr": round(r.cost_inr, 5),
        })  # fmt: skip
        mark = "✅" if refusal_ok and source_ok else "❌"
        table.add_row(str(i), q["question"][:42], "answer" if q["answerable"] else "refuse",
                      f"{mark} {'refused' if r.refused else 'answered'}", ", ".join(cited)[:28],
                      f"{r.latency_s:.1f}s", f"{r.cost_inr:.4f}")  # fmt: skip
    console.print(table)
    answerable = [r for r in rows if r["answerable"]]
    summary = {
        "models": " → ".join(models),
        "answered_correctly": sum(r["refusal_ok"] for r in answerable) / max(len(answerable), 1),
        "refused_correctly": sum(r["refusal_ok"] for r in rows if not r["answerable"])
        / max(sum(not r["answerable"] for r in rows), 1),
        "right_source_cited": sum(r["source_ok"] for r in answerable) / max(len(answerable), 1),
        "median_latency_s": statistics.median(r["latency_s"] for r in rows) if rows else 0,
        "total_cost_inr": sum(r["cost_inr"] for r in rows),
    }
    console.print(
        f"Answered when it should [bold]{summary['answered_correctly']:.0%}[/] | refused when it should "
        f"[bold]{summary['refused_correctly']:.0%}[/] | right source cited [bold]{summary['right_source_cited']:.0%}[/]"
        f" | median {summary['median_latency_s']:.1f}s | total ₹{summary['total_cost_inr']:.4f}\n"
    )
    return rows, summary


# ---------------------------------------------------------------------------
# RAGAS
# ---------------------------------------------------------------------------
def run_ragas(rows: list[dict], judge: str) -> dict:
    """Score each answerable question with four RAGAS metrics; the judge is an LLM (several calls per metric)."""
    from openai import AsyncOpenAI
    from ragas.embeddings import HuggingFaceEmbeddings
    from ragas.llms import llm_factory
    from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness

    cfg = llm.resolve(judge)
    base_url, key_env = llm.PROVIDERS[cfg["provider"]]
    client = AsyncOpenAI(base_url=base_url, api_key=os.getenv(key_env) if key_env else "ollama")
    judge_llm = llm_factory(cfg["model"], client=client, max_tokens=4000)
    embeddings = HuggingFaceEmbeddings(model=settings.EMBEDDING_MODEL)
    metrics = {
        "faithfulness": (Faithfulness(llm=judge_llm), ("user_input", "response", "retrieved_contexts")),
        "answer_relevancy": (AnswerRelevancy(llm=judge_llm, embeddings=embeddings), ("user_input", "response")),
        "context_precision": (ContextPrecision(llm=judge_llm), ("user_input", "reference", "retrieved_contexts")),
        "context_recall": (ContextRecall(llm=judge_llm), ("user_input", "retrieved_contexts", "reference")),
    }

    async def score_all():
        for row in rows:
            if not row["answerable"] or not row["contexts"]:
                continue
            sample = {"user_input": row["question"], "response": row["answer"],
                      "retrieved_contexts": row["contexts"], "reference": row["reference"]}  # fmt: skip
            for name, (metric, fields) in metrics.items():
                try:
                    result = await metric.ascore(**{f: sample[f] for f in fields})
                    row[name] = round(float(result.value), 3)
                except Exception as e:  # one failed judge call should not stop the whole run
                    console.print(f"[yellow]{name} failed on {row['question'][:40]!r}: {type(e).__name__}[/]")
            console.print(f"[dim]  scored: {row['question'][:60]}[/]")

    console.rule(f"RAGAS — judge: {cfg['model']}")
    asyncio.run(score_all())
    means = {}
    for name in metrics:
        values = [r[name] for r in rows if name in r]
        means[name] = sum(values) / len(values) if values else float("nan")
    console.print("  ".join(f"{k} [bold]{v:.2f}[/]" for k, v in means.items()) + "\n")
    return means


def save_report(retrieval: list[dict], rows: list[dict], summary: dict, ragas: dict | None, judge: str) -> None:
    fields = ["question", "answerable", "expected_source", "answer", "refused", "refusal_ok", "cited", "source_ok",
              "guardrail", "model", "latency_s", "cost_inr", "faithfulness", "answer_relevancy",
              "context_precision", "context_recall"]  # fmt: skip
    csv_path = PROJECT / "eval" / "rag_results.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    md = [
        "# RAG evaluation — Acme knowledge answers",
        "",
        f"- Answer models: `{summary['models']}` · embeddings `{settings.EMBEDDING_MODEL}` · "
        f"re-ranker `{settings.RERANK_MODEL}` · chunks {settings.CHUNK_SIZE}/{settings.CHUNK_OVERLAP} · top-k "
        f"{settings.TOP_K}",
        f"- Answered when it should: **{summary['answered_correctly']:.0%}** · refused when it should: "
        f"**{summary['refused_correctly']:.0%}** · right source cited: **{summary['right_source_cited']:.0%}**",
        f"- Median latency {summary['median_latency_s']:.2f} s · total cost ₹{summary['total_cost_inr']:.4f} "
        f"for {len(rows)} questions",
        "",
        "## Retrieval (20 answerable questions)",
        "",
        "| Method | Recall@1 | Recall@5 | MRR | Latency (ms) |",
        "|---|---|---|---|---|",
        *(f"| {r['method']} | {r['recall@1']:.2f} | {r['recall@5']:.2f} | {r['mrr']:.2f} | {r['latency_ms']:.0f} |"
          for r in retrieval),
    ]  # fmt: skip
    if ragas:
        md += ["", f"## RAGAS (judge: `{llm.resolve(judge)['model']}`)", "",
               "| Faithfulness | Answer relevancy | Context precision | Context recall |", "|---|---|---|---|",
               "| " + " | ".join(f"{ragas[k]:.2f}" for k in ragas) + " |"]  # fmt: skip
    md += ["", "## Answers", "", "| # | Question | Expected | Result | Cited | Model | Latency (s) |",
           "|---|---|---|---|---|---|---|"]  # fmt: skip
    for i, r in enumerate(rows, start=1):
        result = ("✅ " if r["refusal_ok"] and r["source_ok"] else "❌ ") + ("refused" if r["refused"] else "answered")
        md.append(f"| {i} | {r['question']} | {'answer' if r['answerable'] else 'refuse'} | {result} | "
                  f"{r['cited'] or '-'} | {r['model'] or '-'} | {r['latency_s']} |")  # fmt: skip
    (PROJECT / "eval" / "rag_report.md").write_text("\n".join(md) + "\n")
    console.print(f"[dim]Saved {csv_path.relative_to(PROJECT.parent)} and eval/rag_report.md[/]\n")


def ask(question: str, models: tuple[str, ...]) -> None:
    console.print(f"[bold]Q:[/] {question}\n")
    for piece in answer.stream_answer(question, models=models):
        print(piece, end="", flush=True)
    print("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run and evaluate Acme knowledge answers (RAG).")
    parser.add_argument("--models", help="Comma-separated aliases from app/llm.py, e.g. fast,strong or local")
    parser.add_argument("--ingest", action="store_true", help="index the knowledge base, then stop")
    parser.add_argument("--rebuild", action="store_true", help="with --ingest: delete the index first")
    parser.add_argument("--ask", help="answer one question (streamed) and stop")
    parser.add_argument("--ragas", action="store_true", help="also score answers with RAGAS (slower, more calls)")
    parser.add_argument("--judge", default=JUDGE_MODEL, help="model alias for the RAGAS judge")
    args = parser.parse_args()
    models = tuple(args.models.split(",")) if args.models else ANSWER_MODELS

    if args.ingest:
        run_ingest(args.rebuild)
        return
    if not answer.index_ready():
        console.print("[red]The index is empty. Run with --ingest first.[/]")
        return
    if args.ask:
        ask(args.ask, models)
        return
    retrieval = run_retrieval_eval()
    rows, summary = run_answer_eval(models)
    judge = "local" if models == ("local",) and args.judge == JUDGE_MODEL else args.judge
    ragas = run_ragas(rows, judge) if args.ragas else None
    save_report(retrieval, rows, summary, ragas, judge)


if __name__ == "__main__":
    main()
