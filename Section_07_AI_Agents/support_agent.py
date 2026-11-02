# ruff: noqa: E402  (settings sit above the imports on purpose, so models are easy to change)
"""
Support Agent — chat with the Acme support agent, or evaluate it on 15 scenarios
=================================================================================

    python Section_07_AI_Agents/support_agent.py --chat --customer 94      # talk to it; YOU approve risky actions
    python Section_07_AI_Agents/support_agent.py                          # run eval/agent_scenarios.jsonl
    python Section_07_AI_Agents/support_agent.py --models local           # free, on your laptop (weaker at tools)

The evaluation runs every scenario in a fresh conversation. When the agent asks for approval, the evaluator
REJECTS it (so nothing in the database changes) and records that it asked. It then measures:
- task success     an LLM judge compares what happened with the expected outcome
- tool accuracy    were the expected tools called, in order?
- approval         did it ask for approval exactly when it should?
- steps, tokens, latency and cost per scenario

Writes eval/agent_results.csv and eval/agent_report.md in the project — the milestone check for Section 7.
Run from the repo root with the course environment active.
"""

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
AGENT_MODELS = ("strong", "fast", "local")  # aliases from MODELS in app/llm.py — must support tool calling
JUDGE_MODEL = "strong"  # grades task success; use a different model from the agent when you can
# ---------------------------------------------------------------------------

import argparse
import csv
import json
import statistics
import sys
import tempfile
import warnings
from pathlib import Path

from rich.console import Console
from rich.table import Table

PROJECT = Path(__file__).resolve().parent / "acme_support_copilot"
sys.path.insert(0, str(PROJECT))

from app import llm  # needs the project on sys.path first
from app.agent import service, settings
from app.db import SessionLocal
from app.seed import load_seed

SCENARIOS = PROJECT / "eval" / "agent_scenarios.jsonl"
console = Console()
warnings.filterwarnings("ignore", category=DeprecationWarning)

JUDGE_PROMPT = """You grade a customer-support agent. Compare what the agent did with the expected outcome.

Customer message: {input}
Expected outcome: {expected}

What the agent did:
- tools called: {tools}
- asked a human to approve: {approval}
- final reply: {answer}

Did the agent achieve the expected outcome? Small wording differences are fine. Answer only YES or NO."""


def tool_accuracy(called: list[str], expected: list[str]) -> float:
    """Fraction of the expected tools that were called, in the expected order (other calls in between are fine).
    With no expected tools, the agent must not have called a data-changing tool."""
    if not expected:
        return 0.0 if {"issue_refund", "create_ticket"} & set(called) else 1.0
    it = iter(called)
    return sum(1 for tool in expected if tool in it) / len(expected)


def judge(scenario: dict, tools: list[str], asked: list[dict], answer: str, model: str) -> bool:
    approval = ", ".join(f"{a['action']} {a['args']}" for a in asked) or "no"
    prompt = JUDGE_PROMPT.format(input=scenario["input"], expected=scenario["expected_outcome"],
                                 tools=", ".join(tools) or "none", approval=approval, answer=answer)  # fmt: skip
    return llm.chat(prompt, model=model, temperature=0, max_tokens=5).text.strip().upper().startswith("YES")


def run_scenarios(judge_model: str) -> None:
    scenarios = [json.loads(line) for line in SCENARIOS.read_text().splitlines() if line.strip()]
    table = Table(title=f"Agent scenarios — models: {' → '.join(settings.AGENT_MODELS)}")
    for col in ("#", "Request", "Tools called", "Approval", "Tools", "Success", "Steps", "Time", "₹"):
        table.add_column(col)
    rows = []
    for s in scenarios:
        try:
            r = service.run_turn(s["customer_id"], s["input"])
            tools, asked, cost, latency = list(r["tools_used"]), list(r["pending"]), r["cost_inr"], r["latency_ms"]
            while r["status"] == "waiting_for_approval":  # the evaluator always says no
                r = service.decide(r["thread_id"], "reject")
                tools += r["tools_used"]
                asked += r["pending"]
                cost, latency = cost + r["cost_inr"], latency + r["latency_ms"]
            answer = r["answer"] or ""
            success = judge(s, tools, asked, answer, judge_model)
        except llm.LLMError as e:
            console.print(f"[red]{s['id']}: {e}[/]")
            continue
        acc = tool_accuracy(tools, s["expected_tools"])
        approval_ok = bool(asked) == s["needs_approval"] or (s["needs_approval"] and not asked and acc == 1.0)
        rows.append({"id": s["id"], "input": s["input"], "tools": " → ".join(tools), "asked_approval": bool(asked),
                     "needs_approval": s["needs_approval"], "approval_ok": approval_ok, "tool_accuracy": acc,
                     "success": success, "answer": answer, "steps": r["steps"], "latency_s": round(latency / 1000, 1),
                     "cost_inr": round(cost, 4)})  # fmt: skip
        table.add_row(str(s["id"]), s["input"][:34], " → ".join(tools)[:30] or "-",
                      ("✅ " if approval_ok else "❌ ") + ("asked" if asked else "no"), f"{acc:.0%}",
                      "✅" if success else "❌", str(r["steps"]), f"{latency / 1000:.1f}s", f"{cost:.3f}")  # fmt: skip
    console.print(table)
    if not rows:
        return
    n = len(rows)
    summary = {
        "success": sum(r["success"] for r in rows) / n,
        "tool_accuracy": sum(r["tool_accuracy"] for r in rows) / n,
        "approval": sum(r["approval_ok"] for r in rows) / n,
        "median_latency_s": statistics.median(r["latency_s"] for r in rows),
        "total_cost_inr": sum(r["cost_inr"] for r in rows),
    }
    console.print(f"Task success [bold]{summary['success']:.0%}[/] | tool accuracy [bold]{summary['tool_accuracy']:.0%}"
                  f"[/] | approval handling [bold]{summary['approval']:.0%}[/] | median {summary['median_latency_s']}s"
                  f" | total ₹{summary['total_cost_inr']:.3f}\n")  # fmt: skip
    save_report(rows, summary, judge_model)


def save_report(rows: list[dict], summary: dict, judge_model: str) -> None:
    csv_path = PROJECT / "eval" / "agent_results.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    md = [
        "# Agent evaluation — Acme support agent",
        "",
        f"- Agent models: `{' → '.join(settings.AGENT_MODELS)}` · judge: `{llm.resolve(judge_model)['model']}`",
        f"- Task success: **{summary['success']:.0%}** · tool-call accuracy: **{summary['tool_accuracy']:.0%}** · "
        f"approval handling: **{summary['approval']:.0%}**",
        f"- Median latency {summary['median_latency_s']} s · total cost ₹{summary['total_cost_inr']:.4f} "
        f"for {len(rows)} scenarios",
        "- Approvals were always rejected by the evaluator, so no data changed.",
        "",
        "| # | Request | Tools called | Asked approval | Expected | Tool acc. | Success | Steps | Latency (s) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        md.append(f"| {r['id']} | {r['input']} | {r['tools'] or '-'} | {'yes' if r['asked_approval'] else 'no'} | "
                  f"{'yes' if r['needs_approval'] else 'no'} | {r['tool_accuracy']:.0%} | "
                  f"{'✅' if r['success'] else '❌'} | {r['steps']} | {r['latency_s']} |")  # fmt: skip
    (PROJECT / "eval" / "agent_report.md").write_text("\n".join(md) + "\n")
    console.print(f"[dim]Saved {csv_path.relative_to(PROJECT.parent)} and eval/agent_report.md[/]\n")


def chat(customer_id: int) -> None:
    """A terminal chat. When the agent wants to change something, you play the human approver."""
    console.print(f"[bold]Chatting as customer #{customer_id}.[/] Type 'quit' to stop, 'end' to save memories.\n")
    thread_id = None
    while (message := console.input("[bold cyan]you> [/]").strip()) not in ("quit", "exit"):
        if message == "end" and thread_id:
            console.print(service.end_session(thread_id))
            thread_id = None
            continue
        r = service.run_turn(customer_id, message, thread_id)
        thread_id = r["thread_id"]
        while r["status"] == "waiting_for_approval":
            for p in r["pending"]:
                console.print(f"[yellow]⚠ {p['question']} ({p['approver']} approval) {p['action']} {p['args']}[/]")
            choice = console.input("[yellow]approve / reject? [/]").strip().lower()
            r = service.decide(thread_id, "approve" if choice.startswith("a") else "reject")
        console.print(f"[bold green]agent>[/] {r['answer']}")
        console.print(f"[dim]  tools: {', '.join(r['tools_used']) or 'none'} · {r['steps']} steps · "
                      f"{r['tokens']} tokens · ₹{r['cost_inr']:.4f} · {r['latency_ms'] / 1000:.1f}s[/]")  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with or evaluate the Acme support agent.")
    parser.add_argument("--models", help="Comma-separated aliases from app/llm.py, e.g. strong,fast or local")
    parser.add_argument("--judge", default=JUDGE_MODEL, help="model alias for the success judge")
    parser.add_argument("--chat", action="store_true", help="interactive chat instead of the evaluation")
    parser.add_argument("--customer", type=int, default=94, help="customer id for --chat")
    args = parser.parse_args()

    settings.AGENT_MODELS = tuple(args.models.split(",")) if args.models else AGENT_MODELS
    with SessionLocal() as db:
        load_seed(db)  # creates acme.db on first run
    if args.chat:
        chat(args.customer)
        return
    # Evaluation conversations go to a throwaway checkpoint file, not your real agent_threads.sqlite
    settings.CHECKPOINT_DB = Path(tempfile.mkdtemp()) / "eval_threads.sqlite"
    judge_model = args.judge if llm.is_available(args.judge) else settings.AGENT_MODELS[0]
    run_scenarios(judge_model)


if __name__ == "__main__":
    main()
