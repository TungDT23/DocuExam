"""Pure Domain Entities (zero ORM or framework dependencies)."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.domain.value_objects import (
    CitationResult,
    DifficultyLevel,
    DocumentStatus,
    MatrixConfig,
    QuestionType,
    Role,
    SubmissionStatus,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class User:
    email: str
    full_name: str
    hashed_password: str
    role: Role = Role.STUDENT
    is_active: bool = True
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)


@dataclass
class Document:
    owner_id: UUID
    filename: str
    content_type: str
    file_path: str
    file_size: int
    status: DocumentStatus = DocumentStatus.PENDING
    page_count: int = 0
    error_message: str | None = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)


@dataclass
class DocumentChunk:
    document_id: UUID
    chunk_index: int
    content: str
    page_number: int = 1
    token_count: int = 0
    embedding: list[float] | None = None
    metadata: dict[str, str | int | float] = field(default_factory=dict)
    id: UUID = field(default_factory=uuid4)


@dataclass
class Question:
    exam_id: UUID
    question_type: QuestionType
    difficulty: DifficultyLevel
    prompt: str
    correct_answer: str
    options: list[str] = field(default_factory=list)
    rubric: str = ""
    max_score: float = 1.0
    citation: CitationResult | None = None
    order_index: int = 0
    id: UUID = field(default_factory=uuid4)


@dataclass
class Exam:
    creator_id: UUID
    title: str
    document_ids: list[UUID]
    matrix_config: MatrixConfig
    description: str = ""
    questions: list[Question] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)


@dataclass
class ExamRoom:
    exam_id: UUID
    creator_id: UUID
    room_code: str
    title: str
    duration_minutes: int
    starts_at: datetime
    ends_at: datetime
    is_active: bool = True
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=_utcnow)

    def is_open_at(self, now: datetime) -> bool:
        return self.is_active and self.starts_at <= now <= self.ends_at


@dataclass
class AnswerItem:
    question_id: UUID
    student_answer: str
    score: float = 0.0
    max_score: float = 1.0
    ai_feedback: str = ""
    is_graded: bool = False


@dataclass
class Submission:
    room_id: UUID
    student_id: UUID
    answers: list[AnswerItem] = field(default_factory=list)
    total_score: float = 0.0
    max_total_score: float = 0.0
    status: SubmissionStatus = SubmissionStatus.IN_PROGRESS
    started_at: datetime = field(default_factory=_utcnow)
    submitted_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)
