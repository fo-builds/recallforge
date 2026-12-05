# RecallForge

A multi-agent exam-prep coach. Paste any syllabus; five specialized agents run a
complete study session and show their work live:

| Agent | Job |
|---|---|
| Curriculum | parses syllabus text into a weighted concept graph |
| Quizmaster | writes exam-style MCQs with an explanation for every option |
| Recall Grader | scores free-recall answers against a rubric, flags truncated answers |
| Tutor | builds a teaching block for every miss (answer, why, memory hook, drill) |
| Planner | ranks what to study next, weighted by exam weight and misses |

## Run

```bash
pip install -r requirements.txt
python app.py
```

## Design notes

- One orchestrator threads typed session state (Pydantic models) through the
  pipeline; each agent is a pure `run(state) -> state` step.
- Model adapter: OpenRouter free models first, deterministic mock generators as
  fallback, so a live demo never dies on a provider outage. Every fallback is
  logged in the visible agent trace instead of being hidden.
- MCQ options carry per-option explanations; grading distinguishes wrong
  answers from truncated ones, then teaches each miss individually.

Built for the Zyrelyx Global AI Hackathon (Dec 1-7, 2026).
