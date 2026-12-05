"""Orchestrator: runs the agent pipeline over shared session state.

Pipeline: curriculum -> quiz -> (student answers) -> grader -> tutor -> planner.
Every agent is fail-soft: a provider failure logs a fallback event and the run
continues on deterministic mock logic, so a study session never dies mid-flow.
"""
from __future__ import annotations

from ..agents import curriculum, grader, planner, quiz, tutor
from .models import SessionState


def build_session(syllabus_text: str, max_questions: int = 6) -> SessionState:
    state = SessionState(syllabus_text=syllabus_text)
    curriculum.run(state)
    quiz.run(state, max_questions=max_questions)
    return state


def grade_session(state: SessionState, mcq_answers: dict[str, str],
                  recalls: dict[str, str]) -> SessionState:
    state.answers = dict(mcq_answers)
    grader.run(state, recalls)
    tutor.run(state)
    planner.run(state)
    return state
