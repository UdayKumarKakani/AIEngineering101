# Whiteboard exercise 1 — Enterprise knowledge assistant

**Prompt (read it to the class):** Design an internal knowledge assistant for a company with **50,000 employees** and
**2 million documents** across HR, IT, legal and engineering. Employees ask questions in chat and get answers with
sources. Access is strict: people may only see documents their department is allowed to see.

**Format:** groups of 4–5, 40 minutes. One group presents for 10 minutes using the six-step framework; the class
critiques with `../interview_rubric.md`. Push for numbers and for how quality is measured.

---

## Reference solution (instructor notes — reveal after the presentations)

### 1. Requirements (ask, then state assumptions)
- Users: 50K employees; ~20% weekly active; peak at 10–11 AM IST
- Use cases: policy questions (HR), how-to (IT), clause lookup (legal), runbooks and design docs (engineering)
- Non-functional: first token < 2 s; answers **must cite**; **no cross-department leakage** (hard requirement);
  documents change daily; English + Hindi; data stays in the company's cloud region
- Out of scope (say it): actions (raising IT tickets) — a later agent phase

### 2. Estimates
| Quantity | Calculation | Result |
|---|---|---|
| Queries/day | 10K daily active × 5 questions | 50K/day ≈ 0.6 QPS avg, ~6 QPS peak |
| Chunks | 2M docs × 10 chunks | 20M vectors |
| Vector storage | 20M × 1,024 dims × 4 B | ~82 GB raw (+ HNSW overhead) → int8 ≈ 20 GB |
| Ingestion | ~2% of docs change per day | 40K docs/day → ~400K chunks/day to re-embed |
| LLM tokens | 50K × 4K in, 300 out | 200M in + 15M out per day |
| LLM cost | mid-size model at $0.15 / $0.60 per 1M | 200 × 0.15 + 15 × 0.60 ≈ **$39/day (~₹3.4K)** |

### 3. High-level design
```
Employee (SSO) → API gateway (auth, rate limit) → Chat service
   → query rewrite (if follow-up) → retrieval service:
        filters from the user's groups (department, role) → hybrid search (dense + BM25) per partition
        → top 50 → cross-encoder re-rank → top 6
   → LLM gateway (router: small model first; strong model for legal/long questions; failover provider)
   → grounded answer + citations (+ guardrails: citation check, PII filter) → stream to user
Ingestion: connectors (SharePoint, Confluence, Drive, Git) → change events → queue → parse/OCR → chunk → embed
   → upsert with ACL metadata;   deletes → tombstone; permission changes → metadata update (no re-embed)
Observability: traces per request, feedback buttons, eval jobs per department
```

### 4. Deep dive: access control + retrieval (the parts that matter most here)
- ACLs are **copied from the source system** onto every chunk (`allowed_groups`), and the user's groups come from SSO.
  The filter runs **inside** the vector search, never as a post-filter on the top 5 (which could return nothing) and
  never as a prompt instruction.
- Partition the index by department: legal's index is physically separate, which makes leaks unlikely and audits easy.
  Cross-department questions fan out to the partitions the user can access.
- Permission changes are frequent: update metadata without re-embedding.
- Vector DB: **Qdrant or Weaviate** (strong filtered search, multi-tenancy) or **pgvector** if the company already runs
  Postgres at this scale with care. Pinecone only if data residency allows.

### 5. Evaluation & monitoring
- An eval set **per department** (30–50 questions each, with sources), owned by each department's champion
- Offline: recall@5, faithfulness, refusal accuracy before every release
- Online: thumbs up/down, "no answer" rate, citation click-through, p95 latency, cost per day
- **Leak tests:** a red-team set of questions that must be refused for each role, run in CI

### 6. Failure modes & trade-offs
| Failure | Mitigation |
|---|---|
| Stale or deleted policy cited | Change-event ingestion, tombstones, `updated_at` in citations |
| Permission leak | Filter in search, partitioned indexes, leak tests in CI |
| Provider outage | LLM gateway failover to a second provider / self-hosted model |
| Prompt injection in a wiki page | Documents-are-data rules, sentence filtering, no tools in this assistant |
| Cost spike | Per-user rate limits, cache, routing to the small model |

**Trade-off to say out loud:** partitioned indexes cost more to operate than one index with filters, but make
access control and audits far simpler. For legal data, worth it.
