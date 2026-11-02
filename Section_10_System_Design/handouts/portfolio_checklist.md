# Portfolio & GitHub checklist

Recruiters spend under a minute on a profile. Make that minute count.

## GitHub profile
- [ ] Profile README: one line on what you build, links to your 3 best projects and your live demo
- [ ] **Pinned:** the capstone + two section projects (e.g. the Acme copilot and your fine-tuned model)
- [ ] Real name and photo or avatar; location; LinkedIn link
- [ ] No repos with committed secrets (rotate the key *and* rewrite history if it happened), no half-empty tutorial forks

## Every pinned project README
- [ ] **One-paragraph problem statement**: who it's for and what it does
- [ ] **Live demo link** (from Section 9) and a 60-second GIF or video
- [ ] **Architecture diagram** (even ASCII or a Mermaid block) and the request flow in 3–5 lines
- [ ] **Evaluation numbers** with how they were measured: recall@k, RAGAS, agent success rate, triage accuracy
- [ ] **Cost**: per request or per day, and the model choices behind it
- [ ] **How to run** (local + Docker) and **how to deploy / roll back**
- [ ] **Limitations and next steps** — honest limitations read as seniority, not weakness
- [ ] Tests and CI badge; clean commit history (meaningful messages)

## Before each application
- [ ] Wake up the live demo (free tiers sleep) and run the smoke test
- [ ] Re-read your own eval report: interviewers *will* ask "how did you measure that?"
