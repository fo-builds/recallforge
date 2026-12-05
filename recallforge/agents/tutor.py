"""TutorAgent: one teaching block per miss, the way the student learns best."""
from __future__ import annotations

from ..core import llm
from ..core.models import SessionState, TeachingBlock

SYSTEM = (
    "You are the Tutor Agent in a multi-agent study system. For each question the "
    "student missed, write a compact teaching block: the correct answer, why it is "
    "correct, a one-line memory hook, and one follow-up drill question that tests "
    "the same idea from a new angle. "
    'Reply ONLY as JSON: {"blocks":[{"concept","correct_answer","why","memory_hook","drill_question"}]}'
)


def run(state: SessionState) -> SessionState:
    misses = [
        {"concept": q.concept, "stem": q.stem,
         "correct": next(o.text for o in q.options if o.correct),
         "given": state.answers.get(str(i), "(skipped)")}
        for i, q in enumerate(state.quiz)
        if state.answers.get(str(i), "") not in _correct_letters(q)
    ]
    misses += [{"concept": g.question, "stem": "free recall",
                "correct": "; ".join(g.missing_points) or "(see rubric)",
                "given": g.answer_given} for g in state.recall_grades if g.score < 0.6]
    state.log("tutor", "start", f"{len(misses)} misses to teach")
    blocks: list[TeachingBlock] = []
    if misses:
        try:
            import json
            data, model = llm.chat_json(SYSTEM, json.dumps(misses)[:6000])
            blocks = [TeachingBlock.model_validate(b) for b in data["blocks"]]
            state.log("tutor", "done", f"{len(blocks)} teaching blocks via {model}")
        except Exception as exc:  # noqa: BLE001
            blocks = _mock(misses)
            state.log("tutor", "fallback", f"{type(exc).__name__}; {len(blocks)} mock blocks")
    state.teaching_blocks = blocks
    return state


def _correct_letters(q) -> set[str]:
    return {chr(ord("A") + i) for i, o in enumerate(q.options) if o.correct}


def _mock(misses: list[dict]) -> list[TeachingBlock]:
    return [
        TeachingBlock(
            concept=m["concept"],
            correct_answer=m["correct"],
            why="Restates the accepted definition and rules out the distractors.",
            memory_hook=f"Anchor {m['concept'].lower()} to one vivid example.",
            drill_question=f"In one sentence, apply {m['concept']} to a fresh scenario.",
        )
        for m in misses
    ]
