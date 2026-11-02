# <Project name> — architecture and cost note (one page)

## Problem and users
Who uses it, for what, and how many (today / expected).

## Architecture
```
<diagram: user → API (auth) → triage/router → RAG / agent (tools, approval) → LLM gateway → providers
          + database, vector store, queue/worker, tracing>
```
- Request flow for the main use case, in 4–6 lines
- What runs where (Render / Azure; which services are external)

## Key decisions and trade-offs
| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Answer model | | | |
| Embeddings / vector store | | | |
| Agent structure | single agent / workflow | multi-agent | |
| Approval rule | | | |

## Evaluation
| Eval set | Size | Metric | Result |
|---|---|---|---|
| RAG questions | | recall@5, faithfulness, refusal accuracy | |
| Agent scenarios | | task success, tool accuracy, approval handling | |

## Cost
| Item | Assumption | Per request | Per day at N requests |
|---|---|---|---|
| LLM (answer) | tokens in/out × price | ₹ | ₹ |
| LLM (agent steps) | | ₹ | ₹ |
| Embeddings | | ₹ | ₹ |
| Hosting | Render / Azure plan | — | ₹ |
| **Total** | | **₹** | **₹** |

How you would cut it by half: …

## Limitations and next steps
Honest list: what doesn't work yet, what would break at 10× traffic, what you'd build next.
