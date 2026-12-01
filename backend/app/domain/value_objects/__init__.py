"""Domain Value Objects and Enumerations."""

from dataclasses import dataclass, field
from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class QuestionType(StrEnum):
    MULTIPLE_CHOICE = "multiple_choice"
    SHORT_ESSAY = "short_essay"


class DifficultyLevel(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class SubmissionStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    GRADED = "graded"


@dataclass(frozen=True)
class MatrixConfig:
    """Configuration matrix for automated exam generation."""

    total_questions: int
    mcq_count: int
    essay_count: int
    difficulty_distribution: dict[DifficultyLevel, int] = field(default_factory=dict)
    topics: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.total_questions <= 0:
            raise ValueError("total_questions must be positive.")
        if self.mcq_count + self.essay_count != self.total_questions:
            raise ValueError("mcq_count + essay_count must equal total_questions.")


@dataclass(frozen=True)
class CitationResult:
    """Verification result linking a generated question to its source chunk."""

    chunk_id: str | None
    source_quote: str
    match_rate: float
    is_verified: bool
    page_number: int | None = None
