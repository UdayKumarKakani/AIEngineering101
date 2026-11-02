# Section 8 — Fine-Tuning & Model Customization

| Start here | |
|---|---|
| `fine_tuning.ipynb` | The lesson: concepts, data preparation, baselines, LoRA training, evaluation, GGUF export, serving. Runs on Google Colab (T4) or your laptop |
| `cheap_triage.py` | Compares LLM triage with your fine-tuned model: accuracy, latency, prompt tokens, cost per 1,000 tickets |
| `acme_support_copilot/` | Project: cheap triage — `finetune/` (data, training, Modelfile), `app/intent_model.py`, `TRIAGE_BACKEND` switch |

## Topics
1. When to fine-tune vs prompt engineer vs RAG
2. Full fine-tuning vs LoRA vs QLoRA; SFT, DPO & distillation (concepts)
3. Dataset preparation — chat templates, train/validation/test splits, class balance
4. Baselines — prompted small and large models
5. Hands-on LoRA fine-tuning of Qwen3-0.6B with Hugging Face TRL & PEFT
6. Experiment tracking with Weights & Biases
7. Model evaluation — task metrics against prompted baselines, LLM-as-judge, human eval
8. Merging adapters & exporting to GGUF
9. Serving fine-tuned models with Ollama / vLLM
10. Project: cheap triage

**Project: Acme Support Copilot (cheap triage)** — a LoRA-tuned **Qwen3-0.6B** classifies tickets into the 27 Bitext
intents with a 12-word prompt and replaces the big LLM in triage behind `TRIAGE_BACKEND=finetuned` (with the LLM as a
fallback). The report compares accuracy, latency and cost per 1,000 tickets.

## Where to train
| Where | 3,000 examples, 1 epoch |
|---|---|
| Google Colab, T4 GPU (free) | a few minutes — upload `fine_tuning.ipynb`, Runtime → T4 GPU |
| Linux + NVIDIA GPU | a few minutes |
| Apple Silicon (MPS) | roughly 15–45 minutes; close other apps (16 GB machines: stop Ollama models with `ollama stop <model>`) |
| CPU only | too slow — set `TRAIN_SIZE = 300` to see it work, then use Colab |

**TRL note:** TRL's `SFTTrainer` (1.x) uses a Triton kernel, and Triton ships with PyTorch on Linux only. The notebook and
`finetune/train.py` use `SFTTrainer` when Triton is available and the plain `transformers.Trainer` with the same LoRA
settings and the same completion-only loss everywhere else. Transformers 5 renamed `warmup_ratio`: pass a float to
`warmup_steps` instead.

## Run it (from the project folder)
```bash
cd Section_08_Fine_Tuning/acme_support_copilot
python -m finetune.data                     # seeded splits → data/finetune/ (already committed)
python -m finetune.train                    # LoRA → models/acme-intent-lora and models/acme-intent-merged
git clone --depth 1 https://github.com/ggml-org/llama.cpp models/llama.cpp
python models/llama.cpp/convert_hf_to_gguf.py models/acme-intent-merged --outfile models/acme-intent-q8_0.gguf --outtype q8_0
ollama create acme-intent -f finetune/Modelfile
ollama run acme-intent "I was charged twice, I want my money back"
cd ../.. && python Section_08_Fine_Tuning/cheap_triage.py --llm-models local     # → eval/finetune_report.md
```
Switch the copilot: `TRIAGE_BACKEND=finetuned uvicorn app.main:app --reload`.

## Accounts (optional)
- Weights & Biases: `wandb login` (or `WANDB_API_KEY` in `.env`) — the notebook then logs every run
- Hugging Face write token, to push your adapter or GGUF to the Hub (`huggingface-cli login`)
