"""Smoke tests: full pipeline on mock mode, envelope invariants."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.pop("OPENROUTER_API_KEY", None)

from recallforge.core import orchestrator  # noqa: E402


def test_full_pipeline_mock():
    state = orchestrator.build_session(
        "Photosynthesis: light reactions\nCalvin cycle\nC4 pathway\nPhotorespiration\nRespiration",
        max_questions=4,
    )
    assert state.curriculum is not None and 1 <= len(state.curriculum.concepts) <= 8
    assert len(state.quiz) == 4
    for q in state.quiz:
        assert sum(o.correct for o in q.options) == 1
        assert all(o.explanation for o in q.options)
    answers = {str(i): "A" for i in range(len(state.quiz))}
    recalls = {state.quiz[0].concept: "Light reactions happen in the thylakoid membrane"}
    state = orchestrator.grade_session(state, answers, recalls)
    assert len(state.recall_grades) == 1
    assert state.recall_grades[0].truncated_answer is True  # short answer flags
    assert state.plan is not None and state.plan.items
    assert state.teaching_blocks  # something to teach
    assert any(e.agent == "tutor" for e in state.trace)


def test_empty_recall_is_skipped():
    state = orchestrator.build_session("Topic A\nTopic B", max_questions=2)
    state = orchestrator.grade_session(state, {}, {"Topic A": "   "})
    assert state.recall_grades == []
