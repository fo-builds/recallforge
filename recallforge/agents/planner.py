"""PlannerAgent: mastery-weighted next-session plan (spaced repetition lite)."""
from __future__ import annotations

from dataclasses import asdict

from ..core import llm
from ..core.models import SessionState, StudyPlan, StudyPlanItem

SYSTEM = (
    "You are the Planner Agent in a multi-agent study system. Given concepts with "
    "weights and the student's misses, rank what to study next: 5 = urgent re-study, "
    "1 = already solid. One line of reason per item. "
    'Reply ONLY as JSON: {"items":[{"concept","priority","reason"}]}'
)


def run(state: SessionState) -> SessionState:
    assert state.curriculum is not None
    state.log("planner", "start", "building next-session plan")
    misses_by_concept: dict[str, int] = {}
    for i, q in enumerate(state.quiz):
        letter = state.answers.get(str(i), "")
        correct = next((chr(ord("A") + j) for j, o in enumerate(q.options) if o.correct), "")
        if letter != correct:
            misses_by_concept[q.concept] = misses_by_concept.get(q.concept, 0) + 1
    for g in state.recall_grades:
        if g.score < 0.6:
            misses_by_concept[g.question] = misses_by_concept.get(g.question, 0) + 2
    try:
        import json
        payload = {
            "concepts": [asdict(c) for c in state.curriculum.concepts],
            "misses": misses_by_concept,
        }
        data, model = llm.chat_json(SYSTEM, json.dumps(payload)[:6000])
        plan = StudyPlan(items=[StudyPlanItem.validate(i) for i in data["items"]])
        state.log("planner", "done", f"{len(plan.items)} planned items via {model}")
    except Exception as exc:  # noqa: BLE001
        plan = _mock(state, misses_by_concept)
        state.log("planner", "fallback", f"{type(exc).__name__}; heuristic plan with {len(plan.items)} items")
    state.plan = plan
    return state


def _mock(state: SessionState, misses: dict[str, int]) -> StudyPlan:
    items: list[StudyPlanItem] = []
    for c in state.curriculum.concepts:
        m = misses.get(c.name, 0)
        if m:
            items.append(StudyPlanItem(concept=c.name, priority=5, reason=f"{m} miss(es) this session."))
        elif c.weight >= 0.8:
            items.append(StudyPlanItem(concept=c.name, priority=3, reason="High exam weight; keep warm."))
        else:
            items.append(StudyPlanItem(concept=c.name, priority=1, reason="On track; revisit in a later session."))
    items.sort(key=lambda it: -it.priority)
    return StudyPlan(items=items)
