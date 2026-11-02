"""The Acme support agent: an LLM that looks things up and acts on orders, with a human in the loop.

settings.py     models, step and token budgets, refund approval limits, storage paths
chat_models.py  LangChain chat models built from app/llm.py MODELS, with fallbacks
tools.py        search_kb, order_status, list_my_orders, triage_ticket, create_ticket, issue_refund
graph.py        the LangGraph agent: agent ↔ tools loop, budgets, approvals with interrupt()
memory.py       long-term (facts) and episodic (session summaries) memory per customer
service.py      run a turn, resume after a human decision, end a session — used by the API and the worker
tracing.py      Langfuse callbacks when LANGFUSE_* keys are set
"""
