"""LoRA fine-tuning of Qwen3-0.6B as an intent classifier, then evaluation and merge.

    python -m finetune.train                       # 3,000 examples, 1 epoch → models/acme-intent-lora + -merged
    python -m finetune.train --train-size 300      # quick smoke run
    python -m finetune.train --wandb               # log the run to Weights & Biases

Uses TRL's SFTTrainer when Triton is available (Linux + NVIDIA GPU, e.g. Colab). On macOS and Windows it falls back
to the plain transformers Trainer with the same LoRA settings and the same loss (only the label tokens are learned).
Then convert models/acme-intent-merged to GGUF for Ollama (see the README).
"""

import argparse
import importlib.util
import json
import time
from pathlib import Path

import torch

from finetune.data import BASE_MODEL, load_split, to_pair

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
LORA = {"r": 16, "lora_alpha": 32, "lora_dropout": 0.05, "task_type": "CAUSAL_LM",
        "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]}  # fmt: skip
TRAINING = {"num_train_epochs": 1, "per_device_train_batch_size": 8, "gradient_accumulation_steps": 2,
            "learning_rate": 2e-4, "lr_scheduler_type": "cosine", "warmup_steps": 0.03,  # float = ratio of steps
            "logging_steps": 10, "eval_strategy": "steps", "eval_steps": 50, "save_strategy": "no"}  # fmt: skip


def predict(model, tokenizer, prompts: list[str], batch_size: int = 16) -> list[str]:
    """Greedy-decode a short label for each prompt (left padding so all prompts end at the same position)."""
    tokenizer.padding_side = "left"
    preds = []
    for i in range(0, len(prompts), batch_size):
        batch = tokenizer(prompts[i : i + batch_size], return_tensors="pt", padding=True).to(model.device)
        with torch.no_grad():
            out = model.generate(**batch, max_new_tokens=12, do_sample=False)
        new_tokens = out[:, batch["input_ids"].shape[1] :]
        preds += [t.strip() for t in tokenizer.batch_decode(new_tokens, skip_special_tokens=True)]
    return preds


def accuracy(preds: list[str], labels: list[str]) -> float:
    return sum(p == label for p, label in zip(preds, labels, strict=True)) / len(labels)


def tokenize_pair(tokenizer, pair: dict) -> dict:
    """input = prompt + label; loss only on the label (prompt positions get -100, which the loss ignores)."""
    p = tokenizer(pair["prompt"], add_special_tokens=False)["input_ids"]
    c = tokenizer(pair["completion"], add_special_tokens=False)["input_ids"]
    return {"input_ids": p + c, "attention_mask": [1] * (len(p) + len(c)), "labels": [-100] * len(p) + c}


def train(train_size: int, use_wandb: bool) -> dict:
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(BASE_MODEL)
    train_rows, val_rows = load_split("train")[:train_size], load_split("val")
    train_ds = Dataset.from_list([to_pair(tok, r["text"], r["intent"]) for r in train_rows])
    val_ds = Dataset.from_list([to_pair(tok, r["text"], r["intent"]) for r in val_rows])
    model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.float32)  # fp32: small, avoids fp16 errors
    common = {
        **TRAINING,
        "output_dir": str(MODELS_DIR / "checkpoints"),
        "report_to": "wandb" if use_wandb else "none",
        "fp16": torch.cuda.is_available(),
    }  # fmt: skip  (T4 GPUs have fp16 but no bf16)

    if importlib.util.find_spec("triton"):  # TRL's fused loss kernel needs Triton (Linux + NVIDIA)
        from trl import SFTConfig, SFTTrainer

        trainer = SFTTrainer(model=model, args=SFTConfig(**common, max_length=256), train_dataset=train_ds,
                             eval_dataset=val_ds, peft_config=LoraConfig(**LORA), processing_class=tok)  # fmt: skip
    else:
        from transformers import DataCollatorForSeq2Seq, Trainer, TrainingArguments

        def tokenized(ds):
            return ds.map(lambda pair: tokenize_pair(tok, pair), remove_columns=["prompt", "completion"])

        model = get_peft_model(model, LoraConfig(**LORA))
        trainer = Trainer(model=model, args=TrainingArguments(**common, remove_unused_columns=False),
                          train_dataset=tokenized(train_ds), eval_dataset=tokenized(val_ds),
                          data_collator=DataCollatorForSeq2Seq(tok, label_pad_token_id=-100))  # fmt: skip
    trainer.model.print_trainable_parameters()
    start = time.perf_counter()
    trainer.train()
    minutes = (time.perf_counter() - start) / 60

    test = load_split("test")
    preds = predict(trainer.model, tok, [to_pair(tok, r["text"])["prompt"] for r in test])
    result = {"train_examples": len(train_rows), "train_minutes": round(minutes, 1),
              "test_accuracy": accuracy(preds, [r["intent"] for r in test])}  # fmt: skip

    trainer.model.save_pretrained(MODELS_DIR / "acme-intent-lora")  # the adapter: a few MB
    merged = trainer.model.merge_and_unload()  # adapter folded into the base weights: a normal model again
    merged.save_pretrained(MODELS_DIR / "acme-intent-merged")
    tok.save_pretrained(MODELS_DIR / "acme-intent-merged")
    (MODELS_DIR / "acme-intent-merged" / "training_result.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LoRA fine-tune Qwen3-0.6B on the Bitext intents")
    parser.add_argument("--train-size", type=int, default=3000)
    parser.add_argument("--wandb", action="store_true", help="log to Weights & Biases (wandb login first)")
    args = parser.parse_args()
    print(train(args.train_size, args.wandb))
