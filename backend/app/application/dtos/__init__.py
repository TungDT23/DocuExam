"""Pydantic v2 Request and Response DTOs for the Application Layer."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.domain.value_objects import (
    DifficultyLevel,
    DocumentStatus,
    QuestionType,
    Role,
    SubmissionStatus,
)


class UserDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: Role = Role.STUDENT


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserDTO


class DocumentDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    filename: str
    content_type: str
    file_size: int
    status: DocumentStatus
    page_count: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentChunkDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    chunk_index: int
    content: str
    page_number: int
    token_count: int


class MatrixConfigDTO(BaseModel):
    total_questions: int = Field(gt=0, le=50)
    mcq_count: int = Field(ge=0)
    essay_count: int = Field(ge=0)
    difficulty_distribution: dict[DifficultyLevel, int] = Field(default_factory=dict)
    topics: list[str] = Field(default_factory=list)


class GenerateExamRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    document_ids: list[UUID] = Field(min_length=1)
    matrix: MatrixConfigDTO


class CitationDTO(BaseModel):
    chunk_id: str | None
    source_quote: str
    match_rate: float
    is_verified: bool
    page_number: int | None = None


class QuestionDTO(BaseModel):
    id: UUID
    exam_id: UUID
    question_type: QuestionType
    difficulty: DifficultyLevel
    prompt: str
    options: list[str]
    correct_answer: str
    rubric: str
    max_score: float
    citation: CitationDTO | None = None
    order_index: int


class ExamDTO(BaseModel):
    id: UUID
    creator_id: UUID
    title: str
    description: str
    document_ids: list[UUID]
    questions: list[QuestionDTO]
    created_at: datetime


class RegenerateQuestionRequest(BaseModel):
    instruction: str = Field(default="", max_length=500)


class CreateRoomRequest(BaseModel):
    exam_id: UUID
    title: str = Field(min_length=3, max_length=200)
    duration_minutes: int = Field(gt=0, le=300)
    starts_at: datetime
    ends_at: datetime


class ExamRoomDTO(BaseModel):
    id: UUID
    exam_id: UUID
    creator_id: UUID
    room_code: str
    title: str
    duration_minutes: int
    starts_at: datetime
    ends_at: datetime
    is_active: bool
    created_at: datetime


class JoinRoomRequest(BaseModel):
    room_code: str = Field(min_length=4, max_length=20)


class AutoSaveAnswerRequest(BaseModel):
    question_id: UUID
    student_answer: str


class AnswerInputDTO(BaseModel):
    question_id: UUID
    student_answer: str


class SubmitExamRequest(BaseModel):
    answers: list[AnswerInputDTO] = Field(default_factory=list)


class AnswerItemDTO(BaseModel):
    question_id: UUID
    student_answer: str
    score: float
    max_score: float
    ai_feedback: str
    is_graded: bool


class SubmissionDTO(BaseModel):
    id: UUID
    room_id: UUID
    student_id: UUID
    answers: list[AnswerItemDTO]
    total_score: float
    max_total_score: float
    status: SubmissionStatus
    started_at: datetime
    submitted_at: datetime | None = None


class RoomStatisticsDTO(BaseModel):
    room_id: UUID
    total_submissions: int
    average_score: float
    max_score_achieved: float
    min_score_achieved: float
    score_distribution: list[dict[str, str | int]]
    question_accuracy: list[dict[str, str | float | int]]


class BenchmarkRequest(BaseModel):
    document_ids: list[UUID] = Field(min_length=1)
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class BenchmarkHitDTO(BaseModel):
    chunk_id: UUID
    page_number: int
    content_preview: str
    vector_rank: int | None
    fts_rank: int | None
    rrf_score: float


class BenchmarkResultDTO(BaseModel):
    query: str
    latency_ms: float
    hits: list[BenchmarkHitDTO]
