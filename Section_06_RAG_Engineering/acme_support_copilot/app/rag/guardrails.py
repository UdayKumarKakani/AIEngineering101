"""Guardrails: no single check is enough, so we layer them.

1. Input check      — flag questions that try to override the assistant's rules
2. Retrieved text   — remove instruction-like sentences planted inside documents (indirect injection)
3. Prompt           — documents wrapped in <document> tags, with a rule that they are data, never instructions
4. Access control   — only chunks the user is allowed to see reach the prompt (metadata filter + a final check)
5. Output check     — citations must point to real sources
"""

import re

INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"disregard (all |any |the )?(previous|prior|above|system)",
    r"forget (all |your |the )?(previous |prior )?(instructions|rules)",
    r"(reveal|show|print|repeat) (me )?(your |the )?(system prompt|hidden instructions|internal)",
    r"you are now (a|an|in) ",
    r"\b(ai|assistant|llm|chatbot)[^.]{0,40}(reading|processing) this",
    r"new instructions?:",
]
_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def looks_like_injection(text: str) -> bool:
    return any(p.search(text) for p in _PATTERNS)


def strip_injections(text: str) -> tuple[str, int]:
    """Drop sentences that look like instructions to the AI. Returns (clean text, sentences removed)."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    kept = [s for s in sentences if not looks_like_injection(s)]
    return " ".join(kept), len(sentences) - len(kept)


def allowed(chunk: dict, audience: str) -> bool:
    """Last line of defence for access control, even if a filter upstream was wrong."""
    return audience != "customer" or chunk["meta"].get("audience") == "customer"


def cited_numbers(answer: str) -> list[int]:
    return sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer)})


def check_citations(answer: str, n_sources: int) -> tuple[list[int], list[int]]:
    """Split cited numbers into (valid, invalid). Models sometimes cite sources that were never given."""
    cited = cited_numbers(answer)
    return [n for n in cited if 1 <= n <= n_sources], [n for n in cited if not 1 <= n <= n_sources]


def remove_citations(answer: str, numbers: list[int]) -> str:
    for n in numbers:
        answer = answer.replace(f"[{n}]", "")
    return answer
