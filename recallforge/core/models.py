"""Shared data models for the RecallForge multi-agent pipeline."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Concept(BaseModel):
    """A single concept extracted from a syllabus."""

    name: str
    summary: str
    weight: float = Field(default=1.0, ge=0.0, le=1.0)
    prerequisites: list[str] = Field(default_factory=list)


class Curriculum(BaseModel):
    """Structured syllabus produced by the CurriculumAgent."""

    title: str
    concepts: list[Concept]

    def by_name(self, name: str) -> Optional[Concept]:
        for c in self.concepts:
            if c.name == name:
                return c
        return None


class MCQOption(BaseModel):
    text: str
    correct: bool
    explanation: str  # why this option is right or wrong


class MCQ(BaseModel):
    concept: str
    stem: str
    options: list[MCQOption]
    difficulty: str = Field(default="medium", pattern="^(easy|medium|hard)$")


class RecallRubricPoint(BaseModel):
    point: str
    covered: bool


class RecallGrade(BaseModel):
    question: str
    answer_given: str
    rubric: list[RecallRubricPoint]
    score: float = Field(ge=0.0, le=1.0)
    truncated_answer: bool  # flagged when the answer stops mid-thought / covers < 60%
    missing_points: list[str] = Field(default_factory=list)


class TeachingBlock(BaseModel):
    concept: str
    correct_answer: str
    why: str
    memory_hook: str
    drill_question: str


class StudyPlanItem(BaseModel):
    concept: str
    priority: int = Field(ge=1, le=5)  # 5 = most urgent
    reason: str


class StudyPlan(BaseModel):
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    items: list[StudyPlanItem]


class AgentEvent(BaseModel):
    """One entry in the visible agent trace."""

    agent: str
    action: str
    detail: str
    at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


class SessionState(BaseModel):
    """Everything the orchestrator threads through the pipeline."""

    syllabus_text: str
    curriculum: Optional[Curriculum] = None
    quiz: list[MCQ] = Field(default_factory=list)
    answers: dict[str, str] = Field(default_factory=dict)  # mcq index -> chosen letter
    recall_grades: list[RecallGrade] = Field(default_factory=list)
    teaching_blocks: list[TeachingBlock] = Field(default_factory=list)
    plan: Optional[StudyPlan] = None
    trace: list[AgentEvent] = Field(default_factory=list)

    def log(self, agent: str, action: str, detail: str) -> None:
        self.trace.append(AgentEvent(agent=agent, action=action, detail=detail))
