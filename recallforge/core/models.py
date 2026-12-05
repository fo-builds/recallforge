"""Shared data models for the RecallForge multi-agent pipeline (stdlib only)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Optional


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Concept:
    """A single concept extracted from a syllabus."""
    name: str
    summary: str
    weight: float = 1.0
    prerequisites: list = field(default_factory=list)


@dataclass
class Curriculum:
    """Structured syllabus produced by the CurriculumAgent."""
    title: str
    concepts: list

    def by_name(self, name: str) -> Optional[Concept]:
        for c in self.concepts:
            if c.name == name:
                return c
        return None


@dataclass
class MCQOption:
    text: str
    correct: bool
    explanation: str  # why this option is right or wrong


@dataclass
class MCQ:
    concept: str
    stem: str
    options: list
    difficulty: str = "medium"


@dataclass
class RecallRubricPoint:
    point: str
    covered: bool


@dataclass
class RecallGrade:
    question: str
    answer_given: str
    rubric: list
    score: float
    truncated_answer: bool  # flagged when the answer covers < 60% of the rubric
    missing_points: list = field(default_factory=list)


@dataclass
class TeachingBlock:
    concept: str
    correct_answer: str
    why: str
    memory_hook: str
    drill_question: str


@dataclass
class StudyPlanItem:
    concept: str
    priority: int  # 5 = most urgent
    reason: str


@dataclass
class StudyPlan:
    generated_at: str = field(default_factory=now_iso)
    items: list = field(default_factory=list)


@dataclass
class AgentEvent:
    """One entry in the visible agent trace."""
    agent: str
    action: str
    detail: str
    at: str = field(default_factory=now_iso)

    def dict(self):
        return asdict(self)


@dataclass
class SessionState:
    """Everything the orchestrator threads through the pipeline."""
    syllabus_text: str
    curriculum: Optional[Curriculum] = None
    quiz: list = field(default_factory=list)
    answers: dict = field(default_factory=dict)  # mcq index -> chosen letter
    recall_grades: list = field(default_factory=list)
    teaching_blocks: list = field(default_factory=list)
    plan: Optional[StudyPlan] = None
    trace: list = field(default_factory=list)

    def log(self, agent: str, action: str, detail: str) -> None:
        self.trace.append(AgentEvent(agent=agent, action=action, detail=detail))


def _coerce(cls, data: dict):
    """Build a dataclass from a dict, ignoring unknown keys."""
    fields = {f: data.get(f) for f in cls.__dataclass_fields__ if f in data}
    if "options" in fields:
        fields["options"] = [o if isinstance(o, MCQOption) else MCQOption(**o) for o in fields["options"]]
    if "rubric" in fields:
        fields["rubric"] = [p if isinstance(p, RecallRubricPoint) else RecallRubricPoint(**p) for p in fields["rubric"]]
    if "items" in fields and cls is StudyPlan:
        fields["items"] = [i if isinstance(i, StudyPlanItem) else StudyPlanItem(**i) for i in fields["items"]]
    if "concepts" in fields and cls is Curriculum:
        fields["concepts"] = [c if isinstance(c, Concept) else Concept(**c) for c in fields["concepts"]]
    return cls(**fields)


Curriculum.validate = staticmethod(_coerce)
MCQ.validate = staticmethod(_coerce)
TeachingBlock.validate = staticmethod(_coerce)
RecallRubricPoint.validate = staticmethod(_coerce)
StudyPlanItem.validate = staticmethod(_coerce)
