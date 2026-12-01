"""Exam Generation, Regeneration, and Export Use Cases."""

from uuid import UUID

from app.application.dtos import (
    CitationDTO,
    ExamDTO,
    GenerateExamRequest,
    QuestionDTO,
    RegenerateQuestionRequest,
)
from app.domain.entities import Exam, Question
from app.domain.exceptions import (
    EntityNotFoundError,
    ForbiddenError,
    InsufficientContextError,
)
from app.domain.repositories import ExamRepository, HybridSearchRepository
from app.domain.services import (
    CitationVerifier,
    EmbeddingGateway,
    ExamExporter,
    LLMGateway,
)
from app.domain.value_objects import MatrixConfig, Role


def _to_exam_dto(exam: Exam) -> ExamDTO:
    return ExamDTO(
        id=exam.id,
        creator_id=exam.creator_id,
        title=exam.title,
        description=exam.description,
        document_ids=exam.document_ids,
        created_at=exam.created_at,
        questions=[
            QuestionDTO(
                id=q.id,
                exam_id=q.exam_id,
                question_type=q.question_type,
                difficulty=q.difficulty,
                prompt=q.prompt,
                options=q.options,
                correct_answer=q.correct_answer,
                rubric=q.rubric,
                max_score=q.max_score,
                order_index=q.order_index,
                citation=(
                    CitationDTO(
                        chunk_id=q.citation.chunk_id,
                        source_quote=q.citation.source_quote,
                        match_rate=q.citation.match_rate,
                        is_verified=q.citation.is_verified,
                        page_number=q.citation.page_number,
                    )
                    if q.citation
                    else None
                ),
            )
            for q in sorted(exam.questions, key=lambda item: item.order_index)
        ],
    )


class GenerateExamWithRAG:
    def __init__(
        self,
        search_repo: HybridSearchRepository,
        exam_repo: ExamRepository,
        embedding_gateway: EmbeddingGateway,
        llm_gateway: LLMGateway,
        citation_verifier: CitationVerifier,
    ) -> None:
        self._search_repo = search_repo
        self._exam_repo = exam_repo
        self._embedding_gateway = embedding_gateway
        self._llm_gateway = llm_gateway
        self._citation_verifier = citation_verifier

    async def execute(self, creator_id: UUID, request: GenerateExamRequest) -> ExamDTO:
        matrix = MatrixConfig(
            total_questions=request.matrix.total_questions,
            mcq_count=request.matrix.mcq_count,
            essay_count=request.matrix.essay_count,
            difficulty_distribution=request.matrix.difficulty_distribution,
            topics=request.matrix.topics,
        )
        query_text = " ".join(matrix.topics) if matrix.topics else request.title
        query_embedding = await self._embedding_gateway.embed_query(query_text)
        hits = await self._search_repo.hybrid_search(
            document_ids=request.document_ids,
            query=query_text,
            query_embedding=query_embedding,
            top_k=15,
        )
        chunks = [hit.chunk for hit in hits]
        if not chunks:
            raise InsufficientContextError()

        drafts = await self._llm_gateway.generate_exam_questions(chunks=chunks, matrix=matrix)
        exam = Exam(
            creator_id=creator_id,
            title=request.title,
            description=request.description,
            document_ids=request.document_ids,
            matrix_config=matrix,
        )
        questions: list[Question] = []
        for idx, draft in enumerate(drafts):
            citation = self._citation_verifier.verify(draft.source_quote, chunks)
            questions.append(
                Question(
                    exam_id=exam.id,
                    question_type=draft.question_type,
                    difficulty=draft.difficulty,
                    prompt=draft.prompt,
                    options=draft.options,
                    correct_answer=draft.correct_answer,
                    rubric=draft.rubric,
                    max_score=draft.max_score,
                    citation=citation,
                    order_index=idx,
                )
            )
        exam.questions = questions
        saved = await self._exam_repo.create(exam)
        return _to_exam_dto(saved)


class RegenerateQuestion:
    def __init__(
        self,
        exam_repo: ExamRepository,
        search_repo: HybridSearchRepository,
        embedding_gateway: EmbeddingGateway,
        llm_gateway: LLMGateway,
        citation_verifier: CitationVerifier,
    ) -> None:
        self._exam_repo = exam_repo
        self._search_repo = search_repo
        self._embedding_gateway = embedding_gateway
        self._llm_gateway = llm_gateway
        self._citation_verifier = citation_verifier

    async def execute(
        self,
        exam_id: UUID,
        question_id: UUID,
        actor_id: UUID,
        actor_role: Role,
        request: RegenerateQuestionRequest,
    ) -> QuestionDTO:
        exam = await self._exam_repo.get_by_id(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", str(exam_id))
        if actor_role != Role.ADMIN and exam.creator_id != actor_id:
            raise ForbiddenError("You can only modify your own exams.")

        target = next((q for q in exam.questions if q.id == question_id), None)
        if target is None:
            raise EntityNotFoundError("Question", str(question_id))

        query_embedding = await self._embedding_gateway.embed_query(target.prompt)
        hits = await self._search_repo.hybrid_search(
            document_ids=exam.document_ids,
            query=target.prompt,
            query_embedding=query_embedding,
            top_k=8,
        )
        chunks = [hit.chunk for hit in hits]
        if not chunks:
            raise InsufficientContextError()

        draft = await self._llm_gateway.regenerate_question(
            chunks=chunks,
            existing_question=target,
            instruction=request.instruction,
        )
        citation = self._citation_verifier.verify(draft.source_quote, chunks)

        target.question_type = draft.question_type
        target.difficulty = draft.difficulty
        target.prompt = draft.prompt
        target.options = draft.options
        target.correct_answer = draft.correct_answer
        target.rubric = draft.rubric
        target.max_score = draft.max_score
        target.citation = citation

        updated = await self._exam_repo.update_question(target)
        return QuestionDTO(
            id=updated.id,
            exam_id=updated.exam_id,
            question_type=updated.question_type,
            difficulty=updated.difficulty,
            prompt=updated.prompt,
            options=updated.options,
            correct_answer=updated.correct_answer,
            rubric=updated.rubric,
            max_score=updated.max_score,
            order_index=updated.order_index,
            citation=(
                CitationDTO(
                    chunk_id=updated.citation.chunk_id,
                    source_quote=updated.citation.source_quote,
                    match_rate=updated.citation.match_rate,
                    is_verified=updated.citation.is_verified,
                    page_number=updated.citation.page_number,
                )
                if updated.citation
                else None
            ),
        )


class ExportExamFile:
    def __init__(self, exam_repo: ExamRepository, exporter: ExamExporter) -> None:
        self._exam_repo = exam_repo
        self._exporter = exporter

    async def execute(self, exam_id: UUID, file_format: str, include_answers: bool = False) -> tuple[bytes, str, str]:
        exam = await self._exam_repo.get_by_id(exam_id)
        if exam is None:
            raise EntityNotFoundError("Exam", str(exam_id))

        fmt = file_format.lower()
        if fmt == "pdf":
            data = self._exporter.export_pdf(exam, include_answers=include_answers)
            return data, "application/pdf", f"{exam.title}.pdf"
        if fmt == "docx":
            data = self._exporter.export_docx(exam, include_answers=include_answers)
            return (
                data,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                f"{exam.title}.docx",
            )
        raise ValueError("Unsupported export format. Use 'pdf' or 'docx'.")
