"""Core domain entities used by services and UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class User:
    id: int
    user_id: str
    name: str
    role: str
    total_score: float = 0
    xp: int = 0
    streak: int = 0
    daily_goal: int = 20
    batch_id: int | None = None
    department: str = ""
    guest: bool = False
    avatar_color: str = "#2563EB"


@dataclass(slots=True)
class Question:
    id: int
    subject: str
    topic: str
    difficulty: str
    question_text: str
    option_a: str
    option_b: str
    option_c: str
    option_d: str
    correct_option: str
    explanation: str
    marks: float
    negative_marks: float
    time_limit_sec: int
    status: str = "approved"
    question_type: str = "mcq"
    scenario_text: str = ""
    formula_text: str = ""
    numeric_answer: str = ""
    answer_unit: str = ""
    tolerance: float = 0.0
    concept_notes: str = ""
    common_mistakes: str = ""
    shortcut_notes: str = ""
    law_reference: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class QuizResult:
    id: int
    user_id: int
    quiz_type: str
    score: float
    correct_count: int
    wrong_count: int
    skipped_count: int
    accuracy: float
    attempted_at: datetime
    duration_sec: int
    total_questions: int
    subject: str | None = None
    topic: str | None = None
    bookmarked_count: int = 0


@dataclass(slots=True)
class QuizSessionState:
    id: int
    user_id: int
    quiz_type: str
    state: dict[str, Any]
    status: str
    started_at: str
    updated_at: str
