"""Prepare the Bitext intent dataset: de-duplicate, split with a fixed seed, and format prompt/completion pairs.

    python -m finetune.data        # writes data/finetune/{train,val,test}.jsonl (downloads the dataset once)

The splits are seeded, so everyone trains and evaluates on exactly the same messages.
"""

import json
from pathlib import Path

from app.intent_model import SYSTEM_PROMPT

DATASET = "bitext/Bitext-customer-support-llm-chatbot-training-dataset"  # 26,872 rows, 27 intents, CDLA-Sharing-1.0
BASE_MODEL = "Qwen/Qwen3-0.6B"
SPLITS = {"train": 3000, "val": 300, "test": 200}
SEED = 42
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "finetune"


def prepare(out_dir: Path = OUT_DIR) -> dict[str, int]:
    from datasets import load_dataset

    ds = load_dataset(DATASET, split="train")
    seen, keep = set(), []
    for i, text in enumerate(ds["instruction"]):  # the dataset has near-identical messages: keep the first
        key = " ".join(text.lower().split())
        if key not in seen:
            seen.add(key)
            keep.append(i)
    ds = ds.select(keep).shuffle(seed=SEED)
    out_dir.mkdir(parents=True, exist_ok=True)
    start, counts = 0, {}
    for name, n in SPLITS.items():
        rows = ds.select(range(start, start + n))
        with (out_dir / f"{name}.jsonl").open("w") as f:
            for r in rows:
                f.write(json.dumps({"text": r["instruction"], "intent": r["intent"]}) + "\n")
        counts[name], start = n, start + n
    return counts


def load_split(name: str, data_dir: Path = OUT_DIR) -> list[dict]:
    path = data_dir / f"{name}.jsonl"
    if not path.exists():
        prepare(data_dir)
    return [json.loads(line) for line in path.read_text().splitlines()]


def to_pair(tokenizer, text: str, intent: str | None = None, system: str = SYSTEM_PROMPT) -> dict:
    """Chat-format prompt (thinking OFF, exactly as at inference) + the label as the completion."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    return {"prompt": prompt, "completion": (intent or "") + tokenizer.eos_token}


if __name__ == "__main__":
    print(prepare())
