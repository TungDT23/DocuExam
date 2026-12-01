"""Exam Room & Student Submission/Grading Use Cases."""

import secrets
import string
from datetime import datetime, timezone
from uuid import UUID

from app.application.dtos import (
    AnswerItemDTO,
    AutoSaveAnswerRequest,
    CreateRoomRequest,
    ExamRoomDTO,
    SubmissionDTO,
    SubmitExamRequest,
)
from app.domain.entities import AnswerItem, ExamRoom, Submission
from app.domain.exceptions import (
    EntityNotFoundError,
    InvalidRoomCodeError,
    RoomClosedError,
    RoomExpiredError,
    SubmissionAlreadyCompletedError,
)
from app.domain.repositories import (
    ExamRepository,
    ExamRoomRepository,
    SubmissionRepository,
)
from app.domain.services import LLMGateway
from app.domain.value_objects import QuestionType, SubmissionStatus


def _generate_room_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _to_submission_dto(sub: Submission) -> SubmissionDTO:
    return SubmissionDTO(
        id=sub.id,
        room_id=sub.room_id,
        student_id=sub.student_id,
        total_score=sub.total_score,
        max_total_score=sub.max_total_score,
        status=sub.status,
        started_at=sub.started_at,
        submitted_at=sub.submitted_at,
        answers=[
            AnswerItemDTO(
                question_id=a.question_id,
                student_answer=a.student_answer,
                score=a.score,
                max_score=a.max_score,
                ai_feedback=a.ai_feedback,
                is_graded=a.is_graded,
            )
            for a in sub.answers
        ],
    )


class CreateExamRoom:
    def __init__(self, exam_repo: ExamRepository, room_repo: ExamRoomRepository) -> None:
        self._exam_repo = exam_repo
        self._room_repo = room_repo

    async def execute(self, creator_id: UUID, request: CreateRoomRequest) -> ExamRoomDTO:
        exam = await self._exam_repo.get_by_id(request.exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", str(request.exam_id))

        room = ExamRoom(
            exam_id=request.exam_id,
            creator_id=creator_id,
            room_code=_generate_room_code(),
            title=request.title,
            duration_minutes=request.duration_minutes,
            starts_at=request.starts_at,
            ends_at=request.ends_at,
        )
        created = await self._room_repo.create(room)
        return ExamRoomDTO(
            id=created.id,
            exam_id=created.exam_id,
            creator_id=created.creator_id,
            room_code=created.room_code,
            title=created.title,
            duration_minutes=created.duration_minutes,
            starts_at=created.starts_at,
            ends_at=created.ends_at,
            is_active=created.is_active,
            created_at=created.created_at,
        )


class JoinExamRoom:
    def __init__(
        self,
        room_repo: ExamRoomRepository,
        exam_repo: ExamRepository,
        submission_repo: SubmissionRepository,
    ) -> None:
        self._room_repo = room_repo
        self._exam_repo = exam_repo
        self._submission_repo = submission_repo

    async def execute(self, room_code: str, student_id: UUID) -> SubmissionDTO:
        room = await self._room_repo.get_by_code(room_code.strip().upper())
        if room is None or not room.is_active:
            raise InvalidRoomCodeError(room_code)

        now = datetime.now(timezone.utc)
        if now > room.ends_at:
            raise RoomExpiredError(room_code)
        if now < room.starts_at:
            raise RoomClosedError(room_code)

        existing = await self._submission_repo.get_by_room_and_student(room.id, student_id)
        if existing is not None:
            return _to_submission_dto(existing)

        exam = await self._exam_repo.get_by_id(room.exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", str(room.exam_id))

        submission = Submission(
            room_id=room.id,
            student_id=student_id,
            max_total_score=sum(q.max_score for q in exam.questions),
            answers=[
                AnswerItem(question_id=q.id, student_answer="", max_score=q.max_score)
                for q in exam.questions
            ],
        )
        created = await self._submission_repo.create(submission)
        return _to_submission_dto(created)


class AutoSaveAnswer:
    def __init__(self, submission_repo: SubmissionRepository) -> None:
        self._submission_repo = submission_repo

    async def execute(
        self,
        submission_id: UUID,
        student_id: UUID,
        request: AutoSaveAnswerRequest,
    ) -> SubmissionDTO:
        sub = await self._submission_repo.get_by_id(submission_id)
        if sub is None or sub.student_id != student_id:
            raise EntityNotFoundError("Submission", str(submission_id))
        if sub.status != SubmissionStatus.IN_PROGRESS:
            raise SubmissionAlreadyCompletedError()

        updated = False
        for ans in sub.answers:
            if ans.question_id == request.question_id:
                ans.student_answer = request.student_answer
                updated = True
                break
        if not updated:
            sub.answers.append(
                AnswerItem(question_id=request.question_id, student_answer=request.student_answer)
            )

        saved = await self._submission_repo.update(sub)
        return _to_submission_dto(saved)


class SubmitAndGradeExam:
    def __init__(
        self,
        submission_repo: SubmissionRepository,
        room_repo: ExamRoomRepository,
        exam_repo: ExamRepository,
        llm_gateway: LLMGateway,
    ) -> None:
        self._submission_repo = submission_repo
        self._room_repo = room_repo
        self._exam_repo = exam_repo
        self._llm_gateway = llm_gateway

    async def execute(
        self,
        submission_id: UUID,
        student_id: UUID,
        request: SubmitExamRequest,
    ) -> SubmissionDTO:
        sub = await self._submission_repo.get_by_id(submission_id)
        if sub is None or sub.student_id != student_id:
            raise EntityNotFoundError("Submission", str(submission_id))
        if sub.status != SubmissionStatus.IN_PROGRESS:
            raise SubmissionAlreadyCompletedError()

        room = await self._room_repo.get_by_id(sub.room_id)
        if room is None:
            raise EntityNotFoundError("ExamRoom", str(sub.room_id))
        exam = await self._exam_repo.get_by_id(room.exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", str(room.exam_id))

        incoming_map = {a.question_id: a.student_answer for a in request.answers}
        question_map = {q.id: q for q in exam.questions}

        graded_answers: list[AnswerItem] = []
        total_score = 0.0
        max_total = 0.0

        existing_map = {a.question_id: a.student_answer for a in sub.answers}
        for q_id, question in question_map.items():
            student_answer = incoming_map.get(q_id, existing_map.get(q_id, "")).strip()
            max_total += question.max_score

            if question.question_type == QuestionType.MULTIPLE_CHOICE:
                is_correct = student_answer.lower() == question.correct_answer.strip().lower()
                score = question.max_score if is_correct else 0.0
                feedback = (
                    "Correct answer."
                    if is_correct
                    else f"Incorrect. Expected: {question.correct_answer}"
                )
            else:
                if not student_answer:
                    score = 0.0
                    feedback = "No answer provided."
                else:
                    result = await self._llm_gateway.grade_short_essay(
                        question_prompt=question.prompt,
                        rubric=question.rubric,
                        correct_answer=question.correct_answer,
                        student_answer=student_answer,
                        max_score=question.max_score,
                    )
                    score = max(0.0, min(result.score, question.max_score))
                    feedback = result.feedback

            total_score += score
            graded_answers.append(
                AnswerItem(
                    question_id=q_id,
                    student_answer=student_answer,
                    score=round(score, 2),
                    max_score=question.max_score,
                    ai_feedback=feedback,
                    is_graded=True,
                )
            )

        sub.answers = graded_answers
        sub.total_score = round(total_score, 2)
        sub.max_total_score = round(max_total, 2)
        sub.status = SubmissionStatus.GRADED
        sub.submitted_at = datetime.now(timezone.utc)

        saved = await self._submission_repo.update(sub)
        return _to_submission_dto(saved)
