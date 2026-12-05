"""QuizAgent: concepts -> MCQs with an explanation for every option."""
from __future__ import annotations

import json
import random

from dataclasses import asdict

from ..core import llm
from ..core.models import MCQ, MCQOption, SessionState

SYSTEM = (
    "You are the Quizmaster Agent in a multi-agent study system. "
    "Given concepts, write one exam-style multiple-choice question per concept "
    "(4 options, exactly one correct) with an explanation for EVERY option - "
    "why it is right or why it is wrong. Mix easy/medium/hard difficulty. "
    'Reply ONLY as JSON: {"questions": [{"concept","stem","difficulty",'
    '"options":[{"text","correct","explanation"}]}]}'
)


def run(state: SessionState, max_questions: int = 6) -> SessionState:
    assert state.curriculum is not None
    concepts = state.curriculum.concepts[: max_questions]
    state.log("quiz", "start", f"writing {len(concepts)} MCQs")
    try:
        payload = {
            "concepts": [asdict(c) for c in concepts]
        }
        data, model = llm.chat_json(SYSTEM, json.dumps(payload))
        questions = [MCQ.validate(q) for q in data["questions"]]
        state.log("quiz", "done", f"{len(questions)} MCQs via {model}")
    except Exception as exc:  # noqa: BLE001
        questions = _mock(concepts)
        state.log("quiz", "fallback", f"{type(exc).__name__}; {len(questions)} mock MCQs")
    state.quiz = questions
    return state


def _mock(concepts) -> list[MCQ]:
    rng = random.Random(len(concepts))
    out: list[MCQ] = []
    for i, c in enumerate(concepts):
        correct = f"The defining feature of {c.name.lower()}"
        wrongs = [f"An unrelated process outside {c.name.lower()}", "A misattributed definition", "A common misconception"]
        options = [MCQOption(text=correct, correct=True, explanation=f"Matches the accepted definition of {c.name}.")]
        for w in wrongs:
            options.append(MCQOption(text=w, correct=False, explanation="Does not match the accepted definition."))
        rng.shuffle(options)
        out.append(MCQ(concept=c.name, stem=f"Which statement best characterises {c.name}?", options=options,
                       difficulty=rng.choice(["easy", "medium", "hard"])))
    return out
