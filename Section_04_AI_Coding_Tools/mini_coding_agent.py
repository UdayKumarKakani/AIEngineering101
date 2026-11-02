# ruff: noqa: E402  (settings sit above the imports on purpose, so the model is easy to change)
"""
Mini Coding Agent — a tiny Claude Code / Codex you can read in one sitting
==========================================================================

Claude Code, Copilot agent mode and Codex all work the same way underneath:

    1. Send the LLM your task + a list of tools it may use
    2. The LLM replies either with a final answer, or with "please call tool X"
    3. Your program runs the tool (read a file, run tests...) and sends the result back
    4. Repeat until the LLM gives a final answer, or a limit is hit

This file builds exactly that loop on Together AI, with the same safety ideas the
real tools use:

    * Project memory  — CLAUDE.md / AGENTS.md is loaded into the system prompt
    * Permissions     — the agent cannot read .env, cannot leave the project folder,
                        cannot edit data/seed.json, and may only run allow-listed commands
    * Human approval  — every file write shows a diff and waits for your "y"
    * Plan mode       — --plan gives the agent read-only tools, so it can only explore and plan
    * Limits          — a maximum number of steps and a token budget, with the cost shown in rupees

Run from the repo root with the course environment active:

    python Section_04_AI_Coding_Tools/mini_coding_agent.py "How many API endpoints does this project have?"
    python Section_04_AI_Coding_Tools/mini_coding_agent.py --plan "Plan how to add GET /tickets/{id}/order"
    python Section_04_AI_Coding_Tools/mini_coding_agent.py "Add GET /tickets/{id}/order with a test, then run pytest"
"""

# ---------------------------------------------------------------------------
# Settings — change the model here
# ---------------------------------------------------------------------------
MODEL_ID = "openai/gpt-oss-120b"  # any Together AI model that supports tool calling

PRICE_INPUT_USD_PER_1M = 0.15  # check https://www.together.ai/pricing for current prices
PRICE_OUTPUT_USD_PER_1M = 0.60
USD_TO_INR = 88.0  # approximate rate; update when you teach

MAX_STEPS = 15  # stop after this many LLM calls
MAX_TOTAL_TOKENS = 80_000  # stop if a single task uses more tokens than this

ALLOWED_COMMANDS = ("pytest", "ruff check", "ruff format", "git status", "git diff", "git log")
# ---------------------------------------------------------------------------

import argparse
import difflib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from together import Together

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = Path(__file__).resolve().parent / "acme_support_copilot"
SKIP_DIRS = {".venv", "__pycache__", ".git", ".pytest_cache", ".ruff_cache", "node_modules"}
MEMORY_FILES = ("CLAUDE.md", "AGENTS.md")


# ===========================================================================
# Permissions — the agent's "rules of the house"
# ===========================================================================
class PermissionDenied(Exception):
    pass


class Workspace:
    """Everything the agent can touch lives inside this folder, and nowhere else."""

    def __init__(self, root: Path, plan_mode: bool):
        self.root = root.resolve()
        self.plan_mode = plan_mode

    def resolve(self, path: str) -> Path:
        full = (self.root / path).resolve()
        if not full.is_relative_to(self.root):
            raise PermissionDenied(f"'{path}' is outside the project folder")
        if full.name == ".env" or full.name.startswith(".env."):
            raise PermissionDenied("reading or writing .env files is not allowed (secrets live there)")
        return full

    def check_write(self, full: Path) -> None:
        if self.plan_mode:
            raise PermissionDenied("plan mode is read-only — no edits allowed")
        if full == self.root / "data" / "seed.json":
            raise PermissionDenied("data/seed.json is fixed and must never be edited")

    def check_command(self, command: str) -> None:
        if self.plan_mode:
            raise PermissionDenied("plan mode is read-only — no commands allowed")
        if any(ch in command for ch in ";&|`$><"):
            raise PermissionDenied("chaining, pipes and redirects are not allowed")
        if not command.startswith(ALLOWED_COMMANDS):
            raise PermissionDenied(f"only these commands are allowed: {', '.join(ALLOWED_COMMANDS)}")


# ===========================================================================
# Tools — what the agent can do (each returns plain text for the LLM)
# ===========================================================================
def list_files(ws: Workspace, path: str = ".") -> str:
    base = ws.resolve(path)
    files = []
    for p in sorted(base.rglob("*")):
        if p.is_file() and not SKIP_DIRS & set(p.relative_to(ws.root).parts) and not p.name.startswith(".env"):
            files.append(str(p.relative_to(ws.root)))
    return "\n".join(files[:300]) or "(no files)"


def read_file(ws: Workspace, path: str) -> str:
    full = ws.resolve(path)
    if not full.is_file():
        return f"Error: {path} does not exist"
    text = full.read_text(errors="replace")
    if len(text) > 20_000:
        return text[:20_000] + "\n... (truncated)"
    return text


def search_code(ws: Workspace, pattern: str) -> str:
    regex = re.compile(pattern)
    hits = []
    for p in sorted(ws.root.rglob("*")):
        rel = p.relative_to(ws.root)
        if not p.is_file() or SKIP_DIRS & set(rel.parts) or p.suffix not in {".py", ".md", ".toml", ".txt"}:
            continue
        for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
            if regex.search(line):
                hits.append(f"{rel}:{n}: {line.strip()}")
    return "\n".join(hits[:100]) or "No matches"


def write_file(ws: Workspace, path: str, content: str) -> str:
    full = ws.resolve(path)
    ws.check_write(full)
    old = full.read_text() if full.exists() else ""
    diff = "".join(
        difflib.unified_diff(old.splitlines(keepends=True), content.splitlines(keepends=True), f"a/{path}", f"b/{path}")
    )
    print(f"\n----- proposed change to {path} -----\n{diff or '(no change)'}")
    if input("Apply this change? [y/N] ").strip().lower() != "y":
        return "The human REJECTED this change. Ask what they want instead, or try a different approach."
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(content)
    return f"Wrote {path}"


def run_command(ws: Workspace, command: str) -> str:
    ws.check_command(command)
    env = {**os.environ, "PATH": f"{REPO_ROOT / '.venv' / 'bin'}{os.pathsep}{os.environ['PATH']}"}
    for key in list(env):  # the agent's commands never see API keys
        if key.endswith("_API_KEY"):
            env.pop(key)
    result = subprocess.run(
        shlex.split(command), check=False, cwd=ws.root, env=env, capture_output=True, text=True, timeout=120
    )
    output = (result.stdout + result.stderr)[-6_000:]
    return f"exit code {result.returncode}\n{output}"


READ_TOOLS = {"list_files": list_files, "read_file": read_file, "search_code": search_code}
WRITE_TOOLS = {"write_file": write_file, "run_command": run_command}

TOOL_SCHEMAS = {
    "list_files": {
        "description": "List all files in the project (or in a sub-folder).",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Folder relative to the project root"}},
        },
    },
    "read_file": {
        "description": "Read a text file from the project.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "File path relative to the project root"}},
            "required": ["path"],
        },
    },
    "search_code": {
        "description": "Search project files with a Python regular expression. Returns file:line: text.",
        "parameters": {
            "type": "object",
            "properties": {"pattern": {"type": "string"}},
            "required": ["pattern"],
        },
    },
    "write_file": {
        "description": "Create or overwrite a file with the FULL new content. A human must approve it.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    "run_command": {
        "description": f"Run a shell command in the project. Allowed: {', '.join(ALLOWED_COMMANDS)}.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "e.g. 'pytest -q'"}},
            "required": ["command"],
        },
    },
}


# ===========================================================================
# The agent loop
# ===========================================================================
def build_system_prompt(ws: Workspace) -> str:
    prompt = (
        "You are a careful coding agent working inside a Python project.\n"
        "Work in this order: explore (list/read/search) -> plan -> code -> verify (run tests).\n"
        "Never guess file contents — read them first. Keep changes small.\n"
        "When writing a file, always send its complete new content.\n"
        "When you are done, reply with a short summary of what you found or changed."
    )
    if ws.plan_mode:
        prompt += (
            "\n\nYou are in PLAN MODE: you can only read. Finish with a numbered step-by-step plan "
            "(files to change, tests to add). Do not write code."
        )
    for name in MEMORY_FILES:  # project memory, exactly like CLAUDE.md in Claude Code
        f = ws.root / name
        if f.exists():
            prompt += f"\n\n# Project instructions from {name}\n{f.read_text()}"
    return prompt


def run_agent(task: str, ws: Workspace) -> None:
    load_dotenv(REPO_ROOT / ".env")
    if not os.getenv("TOGETHER_API_KEY"):
        sys.exit("TOGETHER_API_KEY is missing. Add it to the .env file at the repo root.")
    client = Together()

    tools = dict(READ_TOOLS) if ws.plan_mode else {**READ_TOOLS, **WRITE_TOOLS}
    tool_specs = [{"type": "function", "function": {"name": n, **TOOL_SCHEMAS[n]}} for n in tools]
    messages = [{"role": "system", "content": build_system_prompt(ws)}, {"role": "user", "content": task}]
    tokens_in = tokens_out = 0

    print(f"Model: {MODEL_ID} | Workspace: {ws.root.name} | Mode: {'PLAN (read-only)' if ws.plan_mode else 'EDIT'}")
    print(f"Task: {task}\n")

    for step in range(1, MAX_STEPS + 1):
        response = client.chat.completions.create(
            model=MODEL_ID, messages=messages, tools=tool_specs, tool_choice="auto", temperature=0.2
        )
        tokens_in += response.usage.prompt_tokens
        tokens_out += response.usage.completion_tokens
        message = response.choices[0].message

        if not message.tool_calls:  # no tool requested -> this is the final answer
            print(f"\n===== Final answer (step {step}) =====\n{message.content}")
            break

        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.function.name, "arguments": c.function.arguments},
                    }
                    for c in message.tool_calls
                ],
            }
        )
        for call in message.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
                short = ", ".join(f"{k}={str(v)[:60]!r}" for k, v in args.items())
                print(f"[step {step}] {name}({short})")
                if name not in tools:
                    raise PermissionDenied(f"tool '{name}' is not available in this mode")
                result = tools[name](ws, **args)
            except PermissionDenied as e:
                result = f"PERMISSION DENIED: {e}"
                print(f"          -> blocked: {e}")
            except Exception as e:  # report tool errors back so the agent can recover
                result = f"Error: {type(e).__name__}: {e}"
            messages.append({"role": "tool", "tool_call_id": call.id, "name": name, "content": result})

        if tokens_in + tokens_out > MAX_TOTAL_TOKENS:
            print(f"\nStopped: token budget of {MAX_TOTAL_TOKENS:,} reached.")
            break
    else:
        print(f"\nStopped: reached the limit of {MAX_STEPS} steps.")

    cost_usd = tokens_in / 1e6 * PRICE_INPUT_USD_PER_1M + tokens_out / 1e6 * PRICE_OUTPUT_USD_PER_1M
    print(
        f"\nTokens: {tokens_in:,} in + {tokens_out:,} out | Cost: ${cost_usd:.4f} (about ₹{cost_usd * USD_TO_INR:.2f})"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="A tiny coding agent built on Together AI.")
    parser.add_argument("task", nargs="?", help="What you want the agent to do")
    parser.add_argument("--plan", action="store_true", help="Plan mode: read-only tools, ends with a plan")
    parser.add_argument("--workspace", type=Path, default=DEFAULT_WORKSPACE, help="Project folder to work in")
    args = parser.parse_args()

    task = args.task or input("What should the agent do? ")
    run_agent(task, Workspace(args.workspace, plan_mode=args.plan))


if __name__ == "__main__":
    main()
