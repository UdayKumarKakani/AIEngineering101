# Mock interview rubrics

## AI system design (45 minutes) — score each 1–4

| Area | 1 — weak | 4 — strong |
|---|---|---|
| **Requirements & estimates** | Starts drawing immediately; no numbers | Asks clarifying questions; states users, scale, latency and cost targets **with numbers** |
| **Architecture** | Boxes without a request flow; unexplained components | Clear components; walks one request end to end; nothing unexplained |
| **Deep dive** | Stays shallow everywhere | Goes deep on the part that matters most (retrieval, agent control, latency) |
| **Trade-offs** | One option, presented as obvious | Names alternatives and says why one was chosen and what was given up |
| **Evaluation & monitoring** | "We'll test it" | Defines quality metrics, an eval set, online metrics and alerts |
| **Cost** | Not mentioned | Estimates daily or monthly cost and how to reduce it |
| **Communication** | Silent drawing; ignores hints | Structured, checks in with the interviewer, manages time |

**Total /28.** Guide: 22+ strong hire · 17–21 hire · 12–16 borderline · below 12 not yet.

**Interviewer prompts to push with:** "What if traffic is 10×?" · "The model provider is down — now what?" ·
"How do you know the answers are good?" · "What does this cost per day?" · "A user pastes 'ignore your instructions'
into the chat — what happens?" · "Why not just use a bigger context window?"

## Python + DSA coding (45 minutes) — score each 1–4

| Area | What a strong answer shows |
|---|---|
| **Understanding** | Restates the problem, asks about input size and edge cases, writes 2–3 examples |
| **Approach** | States a brute force, then a better approach with time and space complexity before coding |
| **Code** | Correct, readable Python: good names, small functions, idiomatic (`dict`, `collections`, comprehensions) |
| **Testing** | Walks through examples and edge cases (empty, one element, duplicates, large input) without being asked |
| **Communication** | Thinks aloud, takes hints well, manages time |

**Total /20.** Practice problems: `handouts/python_dsa_practice.md`.

## Running peer mocks (Capstone week)
- Pairs sign up on the sheet before Day 2 ends. Each student is **candidate once and interviewer once** for each type.
- Interviewer: pick a question type you haven't been asked, keep time, push with the prompts above, score with the
  rubric, and give feedback in this order: one thing to keep, two things to change.
- Candidate: record the scores and feedback; redo the weakest area within a week.
