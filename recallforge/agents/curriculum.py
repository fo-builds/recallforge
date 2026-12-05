"""CurriculumAgent: syllabus text -> structured concept list."""
from __future__ import annotations

from ..core import llm
from ..core.models import Concept, Curriculum, SessionState

SYSTEM = (
    "You are the Curriculum Agent in a multi-agent study system. "
    "Given a syllabus or topic description, break it into AT LEAST 6 named concepts (5-12 total, one per distinct teachable unit). "
    "For each concept give a one-sentence summary, a weight (0-1, importance for exams), "
    "and prerequisite concept names that appear earlier in the list. "
    'Reply ONLY as JSON: {"title": str, "concepts": [{"name","summary","weight","prerequisites"}]}'
)


def run(state: SessionState) -> SessionState:
    state.log("curriculum", "start", f"parsing {len(state.syllabus_text)} chars of syllabus")
    try:
        data, model = llm.chat_json(SYSTEM, state.syllabus_text[:6000])
        curriculum = Curriculum.validate(data)
        state.log("curriculum", "done", f"{len(curriculum.concepts)} concepts via {model}")
    except Exception as exc:  # noqa: BLE001
        curriculum = _mock(state.syllabus_text)
        state.log("curriculum", "fallback", f"{type(exc).__name__}; mock curriculum with {len(curriculum.concepts)} concepts")
    state.curriculum = curriculum
    return state


def _mock(text: str) -> Curriculum:
    lines = [ln.strip(" -\t") for ln in text.splitlines() if len(ln.strip(" -\t")) > 3]
    seen: list[str] = []
    for ln in lines:
        head = ln.split(":")[0][:60]
        if head and head.lower() not in [s.lower() for s in seen]:
            seen.append(head)
        if len(seen) >= 8:
            break
    if not seen:
        seen = ["Core definitions", "Key mechanisms", "Applied examples"]
    concepts = [
        Concept(name=n, summary=f"Study block on {n.lower()}.", weight=round(0.5 + 0.5 * (1 - i / len(seen)), 2))
        for i, n in enumerate(seen)
    ]
    return Curriculum(title=lines[0][:80] if lines else "Study plan", concepts=concepts)
