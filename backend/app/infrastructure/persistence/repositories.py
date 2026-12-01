"""Concrete SQLAlchemy Repository Implementations."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.entities import (
    AnswerItem,
    Document,
    Exam,
    ExamRoom,
    Question,
    Submission,
    User,
)
from app.domain.repositories import (
    DocumentRepository,
    ExamRepository,
    ExamRoomRepository,
    SubmissionRepository,
    UserRepository,
)
from app.domain.value_objects import (
    CitationResult,
    DifficultyLevel,
    DocumentStatus,
    MatrixConfig,
    QuestionType,
    Role,
    SubmissionStatus,
)
from app.infrastructure.persistence.models import (
    DocumentModel,
    ExamModel,
    ExamRoomModel,
    QuestionModel,
    SubmissionModel,
    UserModel,
)


class SQLAlchemyUserRepository(UserRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_entity(m: UserModel) -> User:
        return User(
            id=m.id,
            email=m.email,
            full_name=m.full_name,
            password_hash=m.password_hash,
            role=Role(m.role),
            is_active=m.is_active,
            created_at=m.created_at,
        )

    async def get_by_id(self, user_id: UUID) -> User | None:
        res = await self._session.execute(select(UserModel).where(UserModel.id == user_id))
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_email(self, email: str) -> User | None:
        res = await self._session.execute(select(UserModel).where(UserModel.email == email))
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def create(self, user: User) -> User:
        model = UserModel(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            password_hash=user.password_hash,
            role=user.role.value,
            is_active=user.is_active,
            created_at=user.created_at,
        )
        self._session.add(model)
        await self._session.commit()
        return user

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[User]:
        res = await self._session.execute(select(UserModel).offset(offset).limit(limit))
        return [self._to_entity(m) for m in res.scalars().all()]


class SQLAlchemyDocumentRepository(DocumentRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_entity(m: DocumentModel) -> Document:
        return Document(
            id=m.id,
            owner_id=m.owner_id,
            filename=m.filename,
            file_hash=m.file_hash,
            file_path=m.file_path,
            status=DocumentStatus(m.status),
            error_message=m.error_message,
            page_count=m.page_count,
            pages_content=list(m.pages_content or []),
            created_at=m.created_at,
        )

    async def get_by_id(self, document_id: UUID) -> Document | None:
        res = await self._session.execute(
            select(DocumentModel).where(DocumentModel.id == document_id)
        )
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_hash(self, owner_id: UUID, file_hash: str) -> Document | None:
        res = await self._session.execute(
            select(DocumentModel).where(
                DocumentModel.owner_id == owner_id,
                DocumentModel.file_hash == file_hash,
            )
        )
        model = res.scalars().first()
        return self._to_entity(model) if model else None

    async def list_by_owner(self, owner_id: UUID) -> list[Document]:
        res = await self._session.execute(
            select(DocumentModel)
            .where(DocumentModel.owner_id == owner_id)
            .order_by(DocumentModel.created_at.desc())
        )
        return [self._to_entity(m) for m in res.scalars().all()]

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[Document]:
        res = await self._session.execute(
            select(DocumentModel)
            .order_by(DocumentModel.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return [self._to_entity(m) for m in res.scalars().all()]

    async def create(self, document: Document) -> Document:
        model = DocumentModel(
            id=document.id,
            owner_id=document.owner_id,
            filename=document.filename,
            file_hash=document.file_hash,
            file_path=document.file_path,
            status=document.status.value,
            error_message=document.error_message,
            page_count=document.page_count,
            pages_content=document.pages_content,
            created_at=document.created_at,
        )
        self._session.add(model)
        await self._session.commit()
        return document

    async def update(self, document: Document) -> Document:
        res = await self._session.execute(
            select(DocumentModel).where(DocumentModel.id == document.id)
        )
        model = res.scalar_one()
        model.status = document.status.value
        model.page_count = document.page_count
        model.pages_content = document.pages_content
        model.error_message = document.error_message
        await self._session.commit()
        return self._to_entity(model)

    async def delete(self, document_id: UUID) -> None:
        res = await self._session.execute(
            select(DocumentModel).where(DocumentModel.id == document_id)
        )
        model = res.scalar_one_or_none()
        if model:
            await self._session.delete(model)
            await self._session.commit()


class SQLAlchemyExamRepository(ExamRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _question_to_entity(m: QuestionModel) -> Question:
        citation = None
        if m.citation_json:
            citation = CitationResult(
                chunk_id=m.citation_json.get("chunk_id"),
                source_quote=m.citation_json.get("source_quote", ""),
                match_rate=float(m.citation_json.get("match_rate", 0.0)),
                is_verified=bool(m.citation_json.get("is_verified", False)),
                page_number=m.citation_json.get("page_number"),
            )
        return Question(
            id=m.id,
            exam_id=m.exam_id,
            question_type=QuestionType(m.question_type),
            difficulty=DifficultyLevel(m.difficulty),
            prompt=m.prompt,
            options=m.options,
            correct_answer=m.correct_answer,
            rubric=m.rubric,
            max_score=m.max_score,
            citation=citation,
            order_index=m.order_index,
        )

    @classmethod
    def _to_entity(cls, m: ExamModel) -> Exam:
        mc = m.matrix_config
        diff_dist = {DifficultyLevel(k): int(v) for k, v in mc.get("difficulty_distribution", {}).items()}
        matrix = MatrixConfig(
            total_questions=int(mc.get("total_questions", len(m.questions) or 1)),
            mcq_count=int(mc.get("mcq_count", 0)),
            essay_count=int(mc.get("essay_count", 0)),
            difficulty_distribution=diff_dist,
            topics=list(mc.get("topics", [])),
        )
        return Exam(
            id=m.id,
            creator_id=m.creator_id,
            title=m.title,
            description=m.description,
            document_ids=[UUID(d) for d in m.document_ids],
            matrix_config=matrix,
            questions=[cls._question_to_entity(q) for q in m.questions],
            created_at=m.created_at,
        )

    async def create(self, exam: Exam) -> Exam:
        model = ExamModel(
            id=exam.id,
            creator_id=exam.creator_id,
            title=exam.title,
            description=exam.description,
            document_ids=[str(d) for d in exam.document_ids],
            matrix_config={
                "total_questions": exam.matrix_config.total_questions,
                "mcq_count": exam.matrix_config.mcq_count,
                "essay_count": exam.matrix_config.essay_count,
                "difficulty_distribution": {
                    k.value: v for k, v in exam.matrix_config.difficulty_distribution.items()
                },
                "topics": exam.matrix_config.topics,
            },
            created_at=exam.created_at,
            questions=[
                QuestionModel(
                    id=q.id,
                    exam_id=exam.id,
                    question_type=q.question_type.value,
                    difficulty=q.difficulty.value,
                    prompt=q.prompt,
                    options=q.options,
                    correct_answer=q.correct_answer,
                    rubric=q.rubric,
                    max_score=q.max_score,
                    order_index=q.order_index,
                    citation_json=(
                        {
                            "chunk_id": q.citation.chunk_id,
                            "source_quote": q.citation.source_quote,
                            "match_rate": q.citation.match_rate,
                            "is_verified": q.citation.is_verified,
                            "page_number": q.citation.page_number,
                        }
                        if q.citation
                        else None
                    ),
                )
                for q in exam.questions
            ],
        )
        self._session.add(model)
        await self._session.commit()
        return exam

    async def get_by_id(self, exam_id: UUID) -> Exam | None:
        res = await self._session.execute(
            select(ExamModel)
            .options(selectinload(ExamModel.questions))
            .where(ExamModel.id == exam_id)
        )
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_creator(self, creator_id: UUID) -> list[Exam]:
        res = await self._session.execute(
            select(ExamModel)
            .options(selectinload(ExamModel.questions))
            .where(ExamModel.creator_id == creator_id)
            .order_by(ExamModel.created_at.desc())
        )
        return [self._to_entity(m) for m in res.scalars().all()]

    async def update_question(self, question: Question) -> Question:
        res = await self._session.execute(
            select(QuestionModel).where(QuestionModel.id == question.id)
        )
        model = res.scalar_one()
        model.question_type = question.question_type.value
        model.difficulty = question.difficulty.value
        model.prompt = question.prompt
        model.options = question.options
        model.correct_answer = question.correct_answer
        model.rubric = question.rubric
        model.max_score = question.max_score
        model.citation_json = (
            {
                "chunk_id": question.citation.chunk_id,
                "source_quote": question.citation.source_quote,
                "match_rate": question.citation.match_rate,
                "is_verified": question.citation.is_verified,
                "page_number": question.citation.page_number,
            }
            if question.citation
            else None
        )
        await self._session.commit()
        return self._question_to_entity(model)


class SQLAlchemyExamRoomRepository(ExamRoomRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_entity(m: ExamRoomModel) -> ExamRoom:
        return ExamRoom(
            id=m.id,
            exam_id=m.exam_id,
            creator_id=m.creator_id,
            room_code=m.room_code,
            title=m.title,
            duration_minutes=m.duration_minutes,
            starts_at=m.starts_at,
            ends_at=m.ends_at,
            is_active=m.is_active,
            created_at=m.created_at,
        )

    async def create(self, room: ExamRoom) -> ExamRoom:
        model = ExamRoomModel(
            id=room.id,
            exam_id=room.exam_id,
            creator_id=room.creator_id,
            room_code=room.room_code,
            title=room.title,
            duration_minutes=room.duration_minutes,
            starts_at=room.starts_at,
            ends_at=room.ends_at,
            is_active=room.is_active,
            created_at=room.created_at,
        )
        self._session.add(model)
        await self._session.commit()
        return room

    async def get_by_id(self, room_id: UUID) -> ExamRoom | None:
        res = await self._session.execute(
            select(ExamRoomModel).where(ExamRoomModel.id == room_id)
        )
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_code(self, room_code: str) -> ExamRoom | None:
        res = await self._session.execute(
            select(ExamRoomModel).where(ExamRoomModel.room_code == room_code)
        )
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def list_by_creator(self, creator_id: UUID) -> list[ExamRoom]:
        res = await self._session.execute(
            select(ExamRoomModel)
            .where(ExamRoomModel.creator_id == creator_id)
            .order_by(ExamRoomModel.created_at.desc())
        )
        return [self._to_entity(m) for m in res.scalars().all()]


class SQLAlchemySubmissionRepository(SubmissionRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_entity(m: SubmissionModel) -> Submission:
        return Submission(
            id=m.id,
            room_id=m.room_id,
            student_id=m.student_id,
            answers=[
                AnswerItem(
                    question_id=UUID(a["question_id"]),
                    student_answer=a.get("student_answer", ""),
                    score=float(a.get("score", 0.0)),
                    max_score=float(a.get("max_score", 1.0)),
                    ai_feedback=a.get("ai_feedback", ""),
                    is_graded=bool(a.get("is_graded", False)),
                )
                for a in m.answers_json
            ],
            total_score=m.total_score,
            max_total_score=m.max_total_score,
            status=SubmissionStatus(m.status),
            started_at=m.started_at,
            submitted_at=m.submitted_at,
        )

    @staticmethod
    def _serialize_answers(answers: list[AnswerItem]) -> list[dict]:
        return [
            {
                "question_id": str(a.question_id),
                "student_answer": a.student_answer,
                "score": a.score,
                "max_score": a.max_score,
                "ai_feedback": a.ai_feedback,
                "is_graded": a.is_graded,
            }
            for a in answers
        ]

    async def create(self, submission: Submission) -> Submission:
        model = SubmissionModel(
            id=submission.id,
            room_id=submission.room_id,
            student_id=submission.student_id,
            answers_json=self._serialize_answers(submission.answers),
            total_score=submission.total_score,
            max_total_score=submission.max_total_score,
            status=submission.status.value,
            started_at=submission.started_at,
            submitted_at=submission.submitted_at,
        )
        self._session.add(model)
        await self._session.commit()
        return submission

    async def get_by_id(self, submission_id: UUID) -> Submission | None:
        res = await self._session.execute(
            select(SubmissionModel).where(SubmissionModel.id == submission_id)
        )
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def get_by_room_and_student(
        self, room_id: UUID, student_id: UUID
    ) -> Submission | None:
        res = await self._session.execute(
            select(SubmissionModel).where(
                SubmissionModel.room_id == room_id,
                SubmissionModel.student_id == student_id,
            )
        )
        model = res.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def update(self, submission: Submission) -> Submission:
        res = await self._session.execute(
            select(SubmissionModel).where(SubmissionModel.id == submission.id)
        )
        model = res.scalar_one()
        model.answers_json = self._serialize_answers(submission.answers)
        model.total_score = submission.total_score
        model.max_total_score = submission.max_total_score
        model.status = submission.status.value
        model.submitted_at = submission.submitted_at
        await self._session.commit()
        return self._to_entity(model)

    async def list_by_room(self, room_id: UUID) -> list[Submission]:
        res = await self._session.execute(
            select(SubmissionModel).where(SubmissionModel.room_id == room_id)
        )
        return [self._to_entity(m) for m in res.scalars().all()]
