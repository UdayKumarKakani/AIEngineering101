# Section 11 — Capstone: Build Your Own Product

One week of independent building after Section 10, then a **Saturday review meetup** to walk through results, give
feedback and clear doubts. Questions during the week go to the course WhatsApp group.

| Start here | |
|---|---|
| `README.md` | This page: tracks, requirements, timeline, how you are reviewed |
| `fork_guide.md` | Step by step: turn the Acme Support Copilot into your own product (which files to change, in what order) |
| `templates/architecture_and_cost_note.md` | The one-page architecture and cost note you submit |
| `templates/project_readme.md` | A README skeleton for your capstone repository |
| `templates/eval_sets.md` | Formats and examples for your RAG and agent evaluation sets |

## Choose your track
1. **New domain** — fork the Acme Support Copilot and rebuild it for another business: an HR helpdesk, clinic
   appointments, college admissions, insurance claims…
2. **Extend the copilot** — add a major new capability: a voice assistant, a WhatsApp or Telegram channel, a dashboard
   for support managers, multilingual support…
3. **Your own idea** — using the same architecture, **approved by the trainer by Tuesday** of capstone week.

## Requirements (all tracks)
| Requirement | Done when | Where you learned it |
|---|---|---|
| Backend API with **authentication** and a database | Every endpoint except `/health` needs an API key or JWT; data in SQLite/Postgres | Section 2–3; `fork_guide.md` §6 |
| LLM integration with **model routing** | A cheap model first, escalation or failover, model ids in one place | Section 5 (`app/llm.py`) |
| **RAG over your own documents, with citations** | Answers cite real sources and refuse when the documents don't cover the question | Section 6 (`app/rag/`) |
| At least one **agent workflow with a human approval step** | A risky action pauses with `interrupt()` and resumes after approve/reject | Section 7 (`app/agent/`) |
| Deployed through **CI/CD with a public URL** | Merge to main → tests → image → deploy → smoke test | Section 9 |
| **Tracing with Langfuse** and a **small evaluation set with results** | Traces visible; eval report committed with real numbers | Sections 6–7 |
| **One-page architecture and cost note** | `templates/architecture_and_cost_note.md`, filled in | Section 10 |

Fine-tuning (Section 8) is optional: use it if your product has a narrow, high-volume classification step.

## Timeline
| Day | What happens |
|---|---|
| Last day of Section 10 | Kickoff: tracks and requirements explained; review rubric shared |
| **Tuesday** | Deadline for approving own-idea projects; quick scope check in the WhatsApp group |
| **Thursday** | **Must be deployed**: the public URL works, even if features are unfinished |
| **Friday midnight** | Submit: repo link, live URL, architecture and cost note, and a 2-minute backup video |
| **Saturday** | Review meetup: walk through results, feedback, doubts |

Deploy early (Thursday is a hard checkpoint): deployment problems found on Friday night are the most common way
capstones fail.

## Saturday review
Each student: **7 minutes walkthrough + 3 minutes questions**, run **from the deployed URL**, not localhost (the backup
video is only for platform failures). Show: the problem, a live demo of the main flow, the approval step, one trace in
Langfuse, your evaluation numbers, the cost note, and an honest limitation.

### Review rubric (score each 1–4)
| Area | What a strong project shows |
|---|---|
| **Working product** | Live URL works; the main flow runs end to end without errors |
| **AI depth** | Retrieval quality, sensible agent decisions, the approval step works |
| **Engineering** | Tests pass, CI/CD runs on merge, clean repo, no secrets in code |
| **Evaluation & cost** | Real numbers from the eval set; cost per request or per day estimated |
| **Communication** | Clear problem, clear architecture, honest limitations, good answers to questions |

## Submission checklist (Friday midnight)
- [ ] Public GitHub repo with the README from `templates/project_readme.md`
- [ ] Live URL; `/health` answers; the smoke test passes
- [ ] CI badge green; branch protection on `main`
- [ ] `docs/architecture_and_cost.md` (the one-page note)
- [ ] Eval sets and reports committed (`eval/`)
- [ ] Screenshot or link of one Langfuse trace in the README
- [ ] 2-minute backup video (unlisted YouTube/Drive link)
- [ ] No secrets anywhere in the repo or its history
