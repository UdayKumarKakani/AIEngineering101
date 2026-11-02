# Section 10 — AI System Design & Interview Preparation

Two days, no code. Everything here is built from parts you have already used: the LLM helper and routing (Section 5),
RAG (6), agents and queues (7), a fine-tuned model (8) and deployment (9). The interview vocabulary maps to things you
have built.

**Day 1:** a framework for any design question, AI building blocks, RAG at scale, vector database selection →
whiteboard: *an enterprise knowledge assistant*.
**Day 2:** latency, caching, multi-agent design, how interviews are graded, portfolio, resume and salary →
whiteboard: *your Acme copilot at 5,000 tickets a day and 50 client companies*.

---

## 1. A framework for AI system design interviews

Use the same six steps for every question. Say them out loud: the interviewer grades the *structure* as much as the
answer.

| Step | Time (45 min interview) | What you do | Example questions to ask / state |
|---|---|---|---|
| **1. Clarify requirements** | 5 min | Users, use cases, and the **non-functional** needs | Who uses it? How many? Which languages? Latency target? Accuracy that matters most? Data privacy rules? Budget? |
| **2. Estimate** | 5 min | Requests per second, tokens per day, cost per day, storage | "10K users × 20 questions = 200K/day ≈ 2–3 QPS, plan for 10× peak" |
| **3. High-level design** | 10 min | Main components and how one request flows through them | Draw the boxes; walk one request end to end |
| **4. Deep dive** | 15 min | The one or two parts that matter most *for this problem* | Retrieval for a knowledge assistant; agent control for an ops agent; latency for voice |
| **5. Evaluation & monitoring** | 5 min | How you know it works, and how you know when it stops working | Eval set, offline metrics, online metrics, tracing, alerts |
| **6. Failure modes & trade-offs** | 5 min | What breaks, what you chose, what you gave up | Provider outage → failover; injection → guardrails; "I chose X over Y because…" |

**The most common failure:** jumping to tools ("we'll use Pinecone and GPT") before stating requirements and numbers.
Interviewers want to see that the numbers *drive* the design.

### Back-of-envelope cheat sheet
| Quantity | Rule of thumb |
|---|---|
| Seconds per day | 86,400 ≈ 10⁵ → 1M requests/day ≈ 12 QPS average |
| Peak vs average | plan for 3–10× |
| Tokens | 1 token ≈ 0.75 English words; Indian languages often 2–3× more tokens |
| One RAG answer | ~3–5K input tokens (system prompt + 5 chunks + question), 200–400 output |
| Embedding vector | dims × 4 bytes (float32): 1,024 dims = 4 KB per chunk |
| Chunks per document | ~10 for a few-page document |
| LLM latency | TTFT 0.3–1 s; 30–100 output tokens/s per stream |
| Cost | (input tokens × input price + output tokens × output price) / 1M — output is usually 3–5× pricier |

---

## 2. AI system design building blocks

| Block | Job | You built it in |
|---|---|---|
| **API gateway** | Auth, rate limiting, routing, request IDs | Section 2 (FastAPI) |
| **LLM gateway / model router** | One interface to many providers; routing, cascades, failover, budgets, logging | Section 5 (`app/llm.py`) |
| **Retrieval layer** | Loaders, chunking, embeddings, hybrid search, re-ranking, access filters | Section 6 (`app/rag/`) |
| **Vector database** | ANN search over embeddings + metadata filters | Section 6 (Chroma) |
| **Caches** | Response, semantic, prompt (prefix), embedding, retrieval caches | this section |
| **Queues & workers** | Long or bursty work off the request path | Section 7 (Celery + Redis) |
| **Guardrails** | Input checks, injection defenses, output validation, PII | Sections 6–7 |
| **Agent runtime** | Tool loop, state, checkpoints, human approvals | Section 7 (LangGraph) |
| **Eval & tracing** | Offline eval sets, online metrics, traces | Sections 6–7 (RAGAS, Langfuse) |
| **Model serving** | Self-hosted models (vLLM) when APIs don't fit | Sections 8–9 |

### Common patterns
- **RAG** for knowledge; **fine-tuning** for narrow behaviour at volume
- **Workflow before agent**: fixed paths are cheaper and predictable; agents only where the next step depends on what you find
- **Routing and cascades**: cheap model first, escalate on low confidence or failed validation
- **Real-time vs batch**: chat is real-time; nightly re-indexing, report generation and bulk classification are batch (cheaper batch APIs, no latency pressure)
- **Async pipelines**: queue + workers + status endpoint for anything over a few seconds
- **Human-in-the-loop** for actions with money, data deletion or legal weight
- **Fallback and failover**: a second provider, a smaller model, a cached answer, or an honest "try again"

---

## 3. Designing RAG at scale (1M+ documents, 10K+ users)

What changes from the Section 6 copilot (18 documents, one process):

| Concern | At scale |
|---|---|
| **Ingestion** | A **pipeline**, not a script: document events (upload, edit, delete) → queue → workers (parse, OCR, chunk, embed) → upsert. Incremental: content hashes skip unchanged chunks (as in Section 6). Dead-letter queue for files that fail to parse |
| **Freshness** | Re-index within minutes of an edit; show `updated_at` in citations |
| **Deletes** | A deleted or superseded document must disappear from the index (tombstones, or delete by `source`); otherwise you cite dead policies |
| **Multi-tenancy & access** | Filter at **retrieval time** by department / role / user (metadata filters or one namespace per tenant). Never rely on the prompt. Sync permissions from the source systems (SharePoint, Confluence, Google Drive) |
| **Index partitioning** | By tenant or department: smaller indexes, faster search, natural access boundaries; some queries fan out across partitions |
| **Retrieval budget** | Hybrid search (dense + BM25) → top 50 → re-rank → top 5–8. Re-ranking only the top candidates keeps latency bounded |
| **Quality** | An eval set **per department**; track recall@k and faithfulness over time; sample real questions weekly into the eval set |
| **Cost** | Embedding is a one-off per chunk; generation is per question and dominates. Cache, route easy questions to small models |

### Numbers to practise
- **Vectors:** 1M documents × ~10 chunks = **10M vectors** × 1,024 dims × 4 bytes ≈ **40 GB** of raw vectors, before
  index overhead (HNSW adds roughly 1.5–2×). **int8 quantization** → ~10 GB; **binary quantization** → ~1.3 GB
  (re-score the top candidates with full vectors).
- **Traffic:** 10K users × 20 questions/day = **200K queries/day ≈ 2–3 QPS** average; plan for **~25 QPS** at peak.
- **Tokens:** 200K queries × ~4K input tokens = **~800M input tokens/day**, plus ~60M output tokens (300 each).
- **Cost:** at $0.15 / $0.60 per 1M tokens (a mid-size open model): 800 × 0.15 + 60 × 0.60 = **~$156/day ≈ ₹14K/day**.
  At $3 / $15 (a frontier model): 800 × 3 + 60 × 15 = **$3,300/day ≈ ₹2.9 lakh/day**. The model choice is a 20× decision.
  Caching 30% of questions and routing half of the rest to the small model changes it again: show that calculation.

---

## 4. Vector database selection

| Option | Strengths | Watch out for | Pick it when |
|---|---|---|---|
| **pgvector** (Postgres) | One database for rows + vectors; SQL joins and filters; transactions; your team already runs Postgres | Tuning HNSW in Postgres; very large indexes need care | Up to a few million vectors, existing Postgres |
| **Qdrant** | Fast filtered search, hybrid (sparse + dense), quantization, multi-tenancy, open source | Another system to run (or pay for its cloud) | Heavy metadata filtering, multi-tenant SaaS |
| **Weaviate** | Hybrid search, modules, multi-tenancy | Operational complexity | Hybrid search + tenants, managed option |
| **Milvus** | Hundreds of millions to billions of vectors; GPU indexes; distributed | Many moving parts | Very large scale |
| **Pinecone** | Fully managed, serverless, no operations | Usage-based cost, vendor lock-in, data residency | Small team, no ops capacity |
| **OpenSearch / Elasticsearch** | Keyword + vector in one engine; mature ops | Vector performance and memory vs specialists | Keyword search already runs there |
| **Chroma** | Simplest developer experience, in-process | Not built for large multi-node production | Prototypes, small apps (our copilot) |

### Index types
| Index | How | Trade-off |
|---|---|---|
| **HNSW** | Multi-layer proximity graph | Fast and high recall; memory-hungry (graph in RAM) |
| **IVF** (+ PQ) | Cluster vectors; search the nearest clusters; product quantization compresses vectors | Less memory; needs training and tuning (nprobe) |
| **Disk-based** (DiskANN and similar) | Graph on SSD, small cache in RAM | Very large sets on cheap hardware; slightly higher latency |

**Criteria to state out loud:** scale (vectors, growth), filtering needs, hybrid search, latency target, operations
burden, cost, data residency, team skills. Then choose, and say what you gave up.

---

## 5. Latency optimization for real-time AI

**Build a latency budget**, then attack the biggest line. Example for a RAG chat answer (target: first token < 1.5 s):

| Stage | Typical | Ideas |
|---|---|---|
| Auth, gateway, network | 30–80 ms | Same region as the model provider; keep-alive connections |
| Query rewrite (follow-ups) | 300–800 ms | Only when there is history; small fast model |
| Embed query | 20–100 ms | Local small model or cached |
| Hybrid search | 20–80 ms | Filters first; HNSW tuned; partitioned index |
| Re-rank 50 candidates | 100–400 ms | Fewer candidates; GPU re-ranker; skip when the top score is clearly high |
| LLM time to first token | 300–1,000 ms | Shorter prompts (context engineering), prompt caching, smaller model via routing |
| Generation (300 tokens) | 3–6 s | **Stream it**: users read while it writes |

Techniques, roughly in order of impact: **stream**; **route** simple requests to smaller/faster models; **run
independent calls in parallel** (retrieval + customer lookup); **shrink prompts**; **prompt caching** for long stable
prefixes; **precompute** what you can (embeddings, summaries, nightly batch); **timeouts and fallbacks** so the p99
doesn't hang; keep services **in the same region**.

---

## 6. Caching strategies

| Cache | Key | Saves | Risks |
|---|---|---|---|
| **Exact response cache** | Normalized question (+ tenant, + language, + document version) | The whole LLM call; cheapest win | Low hit rate on free text |
| **Semantic cache** | Question embedding; hit if similarity > threshold | LLM calls for paraphrases | **Wrong answers** for "similar but different" questions (*refund for UPI* vs *refund for COD*); **personal data** leaking between users; **stale** answers after a policy change |
| **Provider prompt cache** | Stable prompt prefix | Input-token cost and TTFT on repeated context | Prefix must be byte-for-byte identical: stable parts first |
| **Embedding cache** | Text hash | Re-embedding unchanged text | — |
| **Retrieval cache** | Query + filters | Search latency | Stale after re-indexing |

**Invalidation:** include the document **version** (or index build id) in cache keys, so re-indexing invalidates
automatically. Never cache answers that depend on the user's private data in a shared cache. Be ready to say when you
would *not* use a semantic cache: personalised answers, money, legal, anything where "almost the same question" can
have a different answer.

---

## 7. Designing multi-agent orchestration systems

(The design angle on Section 7, topic 9.)

- **Start from one agent with good tools**, and argue why it's enough: one context, one trace, cheapest, easiest to
  evaluate. Split only when evaluations show it can't cope: too many tools, conflicting instructions, a context that
  overflows, or work that is genuinely parallel.
- **Choosing a pattern under constraints:**

| Constraint | Leans towards |
|---|---|
| Lowest latency / cost | Single agent, or a router workflow + specialists without a supervisor LLM |
| Failure isolation (one specialty's bug mustn't break others) | Supervisor with specialist sub-agents, each with its own tools and budget |
| Auditability (who decided what) | Explicit graph (LangGraph), every hand-off as a recorded state transition |
| Parallel research | Orchestrator–workers fan-out + a merge step |

- **Durable state** (checkpoints) so long runs survive restarts; **approval steps** before money and irreversible
  actions; **budgets** per agent and per run; **tracing across agents** with one trace id; **least privilege** per agent.
- **Cost reality:** multi-agent systems often use several times the tokens of a single agent. Put that number in your answer.

---

## 8. How AI system design interviews are run and graded

Typically 45–60 minutes with one interviewer, a whiteboard (or a shared doc), and an open-ended prompt. They watch
**how you think**: structure, numbers, trade-offs, and how you respond to pushback ("what if traffic is 10×?",
"what if the provider is down?"). The course rubric (`interview_rubric.md`) mirrors common grading:

**Common mistakes:** no numbers · no evaluation plan · ignoring cost · no failure modes · over-engineering
(multi-agent, Kubernetes and fine-tuning for a 100-user app) · not checking in with the interviewer · going silent
while drawing.

### Question types to practise
1. An enterprise knowledge assistant (Day 1 exercise)
2. A customer-support agent that can take actions (Day 2 exercise)
3. Semantic product search for an e-commerce site with 5M products
4. A content moderation pipeline (text + images, millions of posts a day)
5. An LLM gateway for a whole company (many teams, many providers, budgets, logging)
6. A real-time voice assistant (latency budget under 800 ms)
7. A code review agent for pull requests

> Questions shared online as "asked at company X" are often second-hand. Practise the **types**, not memorised answers.

---

## 9. Portfolio, resume and salary — summary

Full handouts in `handouts/`.

- **Portfolio & GitHub:** pin the capstone and two section projects. Each README has: the problem, an architecture
  diagram, a **live demo link** (Section 9), **evaluation numbers** (RAGAS, agent success rate, triage accuracy) and
  **cost per request**. A README with real numbers beats ten tutorial repos.
- **Resume:** mirror the job description's language *only where it is true*; quantify results (accuracy, latency, cost,
  volume); lead with projects; one page.
- **Salary:** research ranges from several sources for the exact role, level and city; negotiate on the whole offer,
  with data, after the offer is in writing.

---

## Homework
- **Day 1:** a one-page design for *semantic product search for an e-commerce site with 5M products*, using the framework.
- **Day 2:** update your resume and GitHub profile using the handouts, and complete your first peer mock interview.
