"""RecallGrader: grade free-recall answers against a rubric, flag truncation."""
from __future__ import annotations

from ..core import llm
from ..core.models import RecallGrade, RecallRubricPoint, SessionState

SYSTEM = (
    "You are the Recall Grader in a multi-agent study system. "
    "Given a concept, the expected answer points, and the student's free-recall answer, "
    "score which points the answer covered. Also judge completeness: if the answer stops "
    "mid-thought or covers under 60% of the points, mark truncated_answer true. "
    'Reply ONLY as JSON: {"rubric":[{"point","covered"}],"truncated_answer":bool,'
    '"score":0-1}'
)


def run(state: SessionState, recalls: dict[str, str]) -> SessionState:
    """recalls maps concept name -> the student's written answer."""
    assert state.curriculum is not None
    state.log("grader", "start", f"grading {len(recalls)} free-recall answers")
    grades: list[RecallGrade] = []
    for concept, answer in recalls.items():
        if not answer.strip():
            continue
        ref = state.curriculum.by_name(concept)
        points = [p.summary for p in [ref] if ref] or [concept]
        try:
            user = (
                f"Concept: {concept}\nExpected points: {points}\n"
                f"Student answer: {answer}"
            )
            data, _ = llm.chat_json(SYSTEM, user)
            grade = RecallGrade(
                question=concept,
                answer_given=answer,
                rubric=[RecallRubricPoint.model_validate(p) for p in data["rubric"]],
                score=float(data["score"]),
                truncated_answer=bool(data.get("truncated_answer", False)),
                missing_points=[p["point"] for p in data["rubric"] if not p["covered"]],
            )
            state.log("grader", "graded", f"{concept}: {grade.score:.0%} via model")
        except Exception as exc:  # noqa: BLE001
            grade = _mock(concept, answer, points)
            state.log("grader", "fallback", f"{concept}: {type(exc).__name__}; heuristic grade {grade.score:.0%}")
        grades.append(grade)
    state.recall_grades = grades
    return state


def _mock(concept: str, answer: str, points: list[str]) -> RecallGrade:
    words = len(answer.split())
    covered = words >= 25
    truncated = words < 12 or answer.rstrip().endswith((",", "and", "or", "-"))
    score = 0.8 if covered and not truncated else (0.35 if covered else 0.2)
    rubric = [RecallRubricPoint(point=p, covered=covered) for p in points]
    return RecallGrade(
        question=concept,
        answer_given=answer,
        rubric=rubric,
        score=score,
        truncated_answer=truncated,
        missing_points=[] if covered else points,
    )
