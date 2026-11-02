# Whiteboard exercise 2 — Scale your Acme Support Copilot

**Prompt:** The Acme Support Copilot you built handles one store. Now:
1. Acme grows to **5,000 tickets a day** across **email and chat**.
2. Acme starts selling the copilot to **50 client companies** (other online stores), each with its own customers,
   orders, policies and support team.

Refunds above a set amount must still be approved by a human.

**Require:** a latency budget, a caching plan, the agent structure (single or multi-agent, and *why*), the approval
flow, evaluation, and the daily cost. 40 minutes in groups; one group presents; score it live with the rubric.

---

## Reference solution (instructor notes)

### 1. Requirements
- 5K tickets/day (Acme) → with 50 clients, assume **~100K tickets/day** total; chat expects a first token < 1.5 s;
  email can take minutes (**async**)
- Every client's data is isolated (customers, orders, knowledge base, memories, traces)
- Refund approval thresholds **per client** (Acme: Rs 5,000 team lead, Rs 25,000 finance)
- Audit trail for every action; per-client usage and billing

### 2. Estimates (100K tickets/day)
| Step | Calls/ticket | Tokens (in / out) | Model |
|---|---|---|---|
| Triage | 1 | 150 / 10 | fine-tuned 0.6B (Section 8), self-hosted |
| Knowledge answer or agent | ~3 LLM steps | 3 × 3K / 3 × 200 | mid-size model |
| Memory / summary | 0.3 | 1K / 100 | small model |

- LLM traffic: 100K × ~3.3 calls ≈ 330K calls/day ≈ 4 QPS avg, ~40 QPS peak
- Tokens/day: agent ≈ 100K × 9K = 900M in + 60M out
- Cost at $0.15 / $0.60: 900 × 0.15 + 60 × 0.60 ≈ **$171/day (~₹15K/day, ~₹4.5 lakh/month)**; triage on a
  self-hosted 0.6B is one small GPU (or CPU replicas) instead of ~100M tokens/day on an LLM
- Per client: ₹15K / 50 ≈ ₹300/day: the pricing floor for the product

### 3. High-level design
```
Channels: chat widget (WebSocket/SSE), email (inbound webhook) ──► API gateway (tenant from the API key / SSO)
  chat  ──► agent service (synchronous, streamed)
  email ──► queue ──► workers (Celery/Kafka consumers) ──► agent service (async) ──► draft reply for a human or auto-send
Agent service (LangGraph):
  triage (fine-tuned model) → route:
     FAQ/policy → RAG answer (no tools)                         [cheapest path, most tickets]
     order/refund/complaint → single support agent with tools   [order_status, search_kb, create_ticket, issue_refund]
  tools are tenant-scoped (tenant_id + customer_id from the session, never from the model)
  issue_refund → interrupt() → approval queue (per-tenant thresholds) → support-agent dashboard → resume
State: Postgres (tenants, orders mirror, tickets, refunds, audit log), Postgres checkpointer for threads,
       vector DB with one namespace per tenant (KB + memories), Redis (queues, caches, rate limits)
LLM gateway: routing (triage → small; agent → mid; hard cases → strong), failover, per-tenant budgets, logging
Observability: Langfuse traces tagged with tenant_id; per-tenant dashboards (volume, success, cost)
```

### 4. Deep dives
**Agent structure — single agent, and why:** the work is one domain (support) with ~6 tools; a single agent with a
triage-based **router workflow** in front keeps cost and latency low, and evaluation simple. Multi-agent would add
tokens and failure points without a clear gain. Revisit if one client needs very different tools (e.g. insurance
claims), as a separate specialist graph selected by the router, not a supervisor LLM.

**Approval flow:** the refund tool computes the approver from the tenant's thresholds and calls `interrupt()`; the
thread is checkpointed in Postgres; the approval appears in the tenant's dashboard (with order facts and the
conversation); approve/reject resumes the graph; every decision is written to an append-only audit log. Idempotency key
= order id, so double-clicks can't refund twice.

**Latency budget (chat, first token < 1.5 s):**
| Stage | Budget |
|---|---|
| Gateway + auth + tenant lookup | 50 ms |
| Triage (0.6B, self-hosted) | 80 ms |
| Retrieval (filtered hybrid) + re-rank top 20 | 250 ms |
| LLM time to first token (mid model, cached prefix) | 600 ms |
| Slack | ~500 ms |
Tool calls happen *before* the final answer streams, so show progress ("Checking your order…") via
`stream_mode="updates"`.

**Caching plan:**
- Provider **prompt cache**: system prompt + tool definitions first, identical across calls → cheaper, faster TTFT
- **Exact response cache** for FAQ answers per tenant, keyed by (tenant, normalized question, KB version)
- **No semantic cache for order-specific or refund conversations** (personal data, "similar but different")
- Embedding cache for repeated questions; retrieval cache invalidated by KB version

### 5. Evaluation & monitoring
- Shared scenario suite (the 15 Acme scenarios, generalized) + **per-tenant** scenarios from each client's policies
- Gate releases on task success, tool-call accuracy, and **approval handling = 100%** (no refund without approval)
- Online: resolution rate without human, escalation rate, approval turnaround time, CSAT, cost per ticket per tenant
- Alerts: success-rate drop, cost spike for a tenant, error rate per provider

### 6. Failure modes & trade-offs
| Failure | Mitigation |
|---|---|
| Cross-tenant data leak | Tenant id from auth only; namespace per tenant; tests that try cross-tenant access |
| Refund without approval | `interrupt()` before side effects; idempotency; audit; daily reconciliation |
| Provider outage | Gateway failover; email queue absorbs the backlog; chat degrades to "an agent will reply" |
| Prompt injection via email | Emails are data; injection filters; least-privilege tools; approvals |
| One tenant floods the system | Per-tenant rate limits and token budgets; separate queues for large tenants |

**Trade-off to say:** email is async → we accept minutes of delay in exchange for half the infrastructure cost (batch
APIs, smaller worker pools) and a human-review option for drafts.
