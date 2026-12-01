"""Unit tests for Domain & Application Use Cases with mocked interfaces."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.application.dtos import (
    AnswerInputDTO,
    GenerateExamRequest,
    LoginRequest,
    MatrixConfigDTO,
    RegisterRequest,
    SubmitExamRequest,
)
from app.application.use_cases.auth import LoginUser, RegisterUser
from app.application.use_cases.exams import GenerateExamWithRAG
from app.application.use_cases.rooms import JoinExamRoom, SubmitAndGradeExam
from app.domain.entities import DocumentChunk, Exam, ExamRoom, Question, Submission, User
from app.domain.exceptions import DuplicateEmailError, RoomExpiredError
from app.domain.repositories import (
    ExamRepository,
    ExamRoomRepository,
    HybridSearchHit,
    HybridSearchRepository,
    SubmissionRepository,
    UserRepository,
)
from app.domain.services import (
    EmbeddingGateway,
    EssayGradingResult,
    GeneratedQuestionDraft,
    LLMGateway,
    PasswordHasher,
    TokenService,
)
from app.domain.value_objects import DifficultyLevel, MatrixConfig, QuestionType, Role
from app.infrastructure.ai.gemini_gateway import RapidFuzzCitationVerifier


class InMemoryUserRepo(UserRepository):
    def __init__(self) -> None:
        self.users: dict = {}

    async def get_by_id(self, user_id):
        return self.users.get(user_id)

    async def get_by_email(self, email: str):
        return next((u for u in self.users.values() if u.email == email), None)

    async def create(self, user: User) -> User:
        self.users[user.id] = user
        return user

    async def list_all(self, limit: int = 100, offset: int = 0):
        return list(self.users.values())[offset : offset + limit]


class FakeHasher(PasswordHasher):
    def hash(self, plain_password: str) -> str:
        return f"hashed:{plain_password}"

    def verify(self, plain_password: str, hashed_password: str) -> bool:
        return hashed_password == f"hashed:{plain_password}"


class FakeTokenService(TokenService):
    def create_access_token(self, user_id, role: Role) -> str:
        return f"token:{user_id}:{role.value}"

    def decode_access_token(self, token: str):
        _, uid, role = token.split(":")
        return uid, Role(role)


class FakeSearchRepo(HybridSearchRepository):
    def __init__(self, chunks: list[DocumentChunk]) -> None:
        self._chunks = chunks

    async def save_chunks(self, chunks):
        self._chunks.extend(chunks)

    async def get_chunks_by_document(self, document_id):
        return [c for c in self._chunks if c.document_id == document_id]

    async def delete_chunks_by_document(self, document_id):
        self._chunks = [c for c in self._chunks if c.document_id != document_id]

    async def hybrid_search(self, document_ids, query, query_embedding, top_k=10, rrf_k=60):
        return [
            HybridSearchHit(chunk=c, vector_rank=i + 1, fts_rank=i + 1, rrf_score=0.03)
            for i, c in enumerate(self._chunks[:top_k])
        ]


class FakeExamRepo(ExamRepository):
    def __init__(self) -> None:
        self.exams: dict = {}

    async def create(self, exam: Exam) -> Exam:
        self.exams[exam.id] = exam
        return exam

    async def get_by_id(self, exam_id):
        return self.exams.get(exam_id)

    async def list_by_creator(self, creator_id):
        return [e for e in self.exams.values() if e.creator_id == creator_id]

    async def update_question(self, question: Question) -> Question:
        return question


class FakeEmbeddingGateway(EmbeddingGateway):
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1] * 768 for _ in texts]

    async def embed_query(self, query: str) -> list[float]:
        return [0.1] * 768


class FakeLLMGateway(LLMGateway):
    async def generate_exam_questions(self, chunks, matrix):
        return [
            GeneratedQuestionDraft(
                question_type=QuestionType.MULTIPLE_CHOICE,
                difficulty=DifficultyLevel.EASY,
                prompt="What does Hybrid RAG combine?",
                options=["Vector + FTS", "SQL + NoSQL", "CNN + RNN", "None"],
                correct_answer="Vector + FTS",
                rubric="",
                max_score=1.0,
                source_quote="Hybrid RAG combines vector similarity with full-text search",
            )
        ]

    async def regenerate_question(self, chunks, existing_question, instruction=""):
        raise NotImplementedError

    async def grade_short_essay(self, question_prompt, rubric, correct_answer, student_answer, max_score):
        return EssayGradingResult(score=max_score * 0.8, feedback="Good explanation of key concepts.")


class FakeRoomRepo(ExamRoomRepository):
    def __init__(self, rooms: list[ExamRoom]) -> None:
        self.rooms = {r.id: r for r in rooms}

    async def create(self, room: ExamRoom) -> ExamRoom:
        self.rooms[room.id] = room
        return room

    async def get_by_id(self, room_id):
        return self.rooms.get(room_id)

    async def get_by_code(self, room_code: str):
        return next((r for r in self.rooms.values() if r.room_code == room_code), None)

    async def list_by_creator(self, creator_id):
        return [r for r in self.rooms.values() if r.creator_id == creator_id]


class FakeSubmissionRepo(SubmissionRepository):
    def __init__(self) -> None:
        self.subs: dict = {}

    async def create(self, submission: Submission) -> Submission:
        self.subs[submission.id] = submission
        return submission

    async def get_by_id(self, submission_id):
        return self.subs.get(submission_id)

    async def get_by_room_and_student(self, room_id, student_id):
        return next(
            (s for s in self.subs.values() if s.room_id == room_id and s.student_id == student_id),
            None,
        )

    async def update(self, submission: Submission) -> Submission:
        self.subs[submission.id] = submission
        return submission

    async def list_by_room(self, room_id):
        return [s for s in self.subs.values() if s.room_id == room_id]


@pytest.mark.asyncio
async def test_register_and_login_user() -> None:
    repo = InMemoryUserRepo()
    hasher = FakeHasher()
    tokens = FakeTokenService()

    reg = RegisterUser(repo, hasher, tokens)
    res = await reg.execute(
        RegisterRequest(email="prof@docuexam.ai", full_name="Prof A", password="secret123", role=Role.TEACHER)
    )
    assert res.user.email == "prof@docuexam.ai"
    assert res.access_token.startswith("token:")

    with pytest.raises(DuplicateEmailError):
        await reg.execute(
            RegisterRequest(email="prof@docuexam.ai", full_name="Prof A", password="secret123", role=Role.TEACHER)
        )

    login = LoginUser(repo, hasher, tokens)
    login_res = await login.execute(LoginRequest(email="prof@docuexam.ai", password="secret123"))
    assert login_res.user.id == res.user.id


@pytest.mark.asyncio
async def test_generate_exam_verifies_citation() -> None:
    doc_id = uuid4()
    chunk = DocumentChunk(
        document_id=doc_id,
        chunk_index=0,
        page_number=2,
        content="In modern retrieval systems, Hybrid RAG combines vector similarity with full-text search using RRF.",
    )
    use_case = GenerateExamWithRAG(
        search_repo=FakeSearchRepo([chunk]),
        exam_repo=FakeExamRepo(),
        embedding_gateway=FakeEmbeddingGateway(),
        llm_gateway=FakeLLMGateway(),
        citation_verifier=RapidFuzzCitationVerifier(),
    )
    exam = await use_case.execute(
        creator_id=uuid4(),
        request=GenerateExamRequest(
            title="RAG Midterm",
            document_ids=[doc_id],
            matrix=MatrixConfigDTO(total_questions=1, mcq_count=1, essay_count=0),
        ),
    )
    assert len(exam.questions) == 1
    citation = exam.questions[0].citation
    assert citation is not None
    assert citation.is_verified is True
    assert citation.match_rate >= 90.0
    assert citation.page_number == 2


@pytest.mark.asyncio
async def test_room_expired_and_grading() -> None:
    now = datetime.now(timezone.utc)
    exam_id = uuid4()
    q_mcq = Question(
        exam_id=exam_id,
        question_type=QuestionType.MULTIPLE_CHOICE,
        difficulty=DifficultyLevel.EASY,
        prompt="2+2?",
        options=["3", "4"],
        correct_answer="4",
        max_score=2.0,
    )
    q_essay = Question(
        exam_id=exam_id,
        question_type=QuestionType.SHORT_ESSAY,
        difficulty=DifficultyLevel.MEDIUM,
        prompt="Explain RRF.",
        correct_answer="Combines ranked lists.",
        rubric="Mention reciprocal rank.",
        max_score=5.0,
    )
    exam = Exam(
        id=exam_id,
        creator_id=uuid4(),
        title="Quiz",
        document_ids=[uuid4()],
        matrix_config=MatrixConfig(total_questions=2, mcq_count=1, essay_count=1),
        questions=[q_mcq, q_essay],
    )
    exam_repo = FakeExamRepo()
    await exam_repo.create(exam)

    expired_room = ExamRoom(
        exam_id=exam_id,
        creator_id=exam.creator_id,
        room_code="EXP123",
        title="Expired Room",
        duration_minutes=30,
        starts_at=now - timedelta(hours=2),
        ends_at=now - timedelta(hours=1),
    )
    active_room = ExamRoom(
        exam_id=exam_id,
        creator_id=exam.creator_id,
        room_code="ACT123",
        title="Active Room",
        duration_minutes=30,
        starts_at=now - timedelta(minutes=10),
        ends_at=now + timedelta(minutes=50),
    )
    room_repo = FakeRoomRepo([expired_room, active_room])
    sub_repo = FakeSubmissionRepo()

    join_uc = JoinExamRoom(room_repo, exam_repo, sub_repo)
    with pytest.raises(RoomExpiredError):
        await join_uc.execute("EXP123", uuid4())

    student_id = uuid4()
    sub = await join_uc.execute("ACT123", student_id)
    grade_uc = SubmitAndGradeExam(sub_repo, room_repo, exam_repo, FakeLLMGateway())
    graded = await grade_uc.execute(
        sub.id,
        student_id,
        SubmitExamRequest(
            answers=[
                AnswerInputDTO(question_id=q_mcq.id, student_answer="4"),
                AnswerInputDTO(question_id=q_essay.id, student_answer="RRF fuses ranks."),
            ]
        ),
    )
    assert graded.total_score == 6.0
    assert graded.max_total_score == 7.0
