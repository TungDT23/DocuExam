"""Document Ingestion and Lifecycle Use Cases."""

from pathlib import Path
from uuid import UUID

from app.application.dtos import DocumentDTO
from app.domain.entities import Document, DocumentChunk
from app.domain.exceptions import (
    DocumentProcessingError,
    EntityNotFoundError,
    ForbiddenError,
    InvalidDocumentError,
)
from app.domain.repositories import DocumentRepository, HybridSearchRepository
from app.domain.services import DocumentParser, EmbeddingGateway, TaskQueue
from app.domain.value_objects import DocumentStatus, Role

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_EXTENSIONS = {".pdf", ".docx"}


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(0, end - overlap)
    return chunks


class ValidateAndUploadDocument:
    def __init__(
        self,
        doc_repo: DocumentRepository,
        task_queue: TaskQueue,
        upload_dir: str,
        max_size_bytes: int = 25 * 1024 * 1024,
    ) -> None:
        self._doc_repo = doc_repo
        self._task_queue = task_queue
        self._upload_dir = Path(upload_dir)
        self._max_size_bytes = max_size_bytes

    async def execute(
        self,
        owner_id: UUID,
        filename: str,
        content_type: str,
        content: bytes,
    ) -> DocumentDTO:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS and content_type not in ALLOWED_CONTENT_TYPES:
            raise InvalidDocumentError("Only PDF and DOCX files are supported.")
        if not content:
            raise InvalidDocumentError("Uploaded file is empty.")
        if len(content) > self._max_size_bytes:
            raise InvalidDocumentError(
                f"File exceeds maximum allowed size of {self._max_size_bytes // (1024 * 1024)} MB."
            )

        self._upload_dir.mkdir(parents=True, exist_ok=True)
        doc = Document(
            owner_id=owner_id,
            filename=filename,
            content_type=content_type,
            file_path="",
            file_size=len(content),
            status=DocumentStatus.PROCESSING,
        )
        target_path = self._upload_dir / f"{doc.id}{ext or '.bin'}"
        target_path.write_bytes(content)
        doc.file_path = str(target_path)

        created = await self._doc_repo.create(doc)
        self._task_queue.enqueue_document_processing(created.id)
        return DocumentDTO.model_validate(created)


class ProcessDocumentChunks:
    def __init__(
        self,
        doc_repo: DocumentRepository,
        search_repo: HybridSearchRepository,
        parser: DocumentParser,
        embedding_gateway: EmbeddingGateway,
    ) -> None:
        self._doc_repo = doc_repo
        self._search_repo = search_repo
        self._parser = parser
        self._embedding_gateway = embedding_gateway

    async def execute(self, document_id: UUID) -> DocumentDTO:
        doc = await self._doc_repo.get_by_id(document_id)
        if doc is None:
            raise EntityNotFoundError("Document", str(document_id))

        doc.status = DocumentStatus.PROCESSING
        await self._doc_repo.update(doc)

        try:
            pages = self._parser.parse(doc.file_path, doc.content_type)
            raw_chunks: list[tuple[int, str]] = []
            for page in pages:
                for piece in _chunk_text(page.text):
                    raw_chunks.append((page.page_number, piece))

            if not raw_chunks:
                raise DocumentProcessingError("Document contains no extractable text.")

            embeddings = await self._embedding_gateway.embed_texts([c[1] for c in raw_chunks])
            chunk_entities = [
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=idx,
                    content=text,
                    page_number=page_num,
                    token_count=len(text.split()),
                    embedding=emb,
                )
                for idx, ((page_num, text), emb) in enumerate(zip(raw_chunks, embeddings))
            ]

            await self._search_repo.delete_chunks_by_document(doc.id)
            await self._search_repo.save_chunks(chunk_entities)

            doc.page_count = len(pages)
            doc.status = DocumentStatus.READY
            doc.error_message = None
            updated = await self._doc_repo.update(doc)
            return DocumentDTO.model_validate(updated)
        except Exception as exc:
            doc.status = DocumentStatus.FAILED
            doc.error_message = str(exc)
            await self._doc_repo.update(doc)
            if isinstance(exc, DocumentProcessingError):
                raise
            raise DocumentProcessingError(str(exc)) from exc


class DeleteDocument:
    def __init__(
        self,
        doc_repo: DocumentRepository,
        search_repo: HybridSearchRepository,
    ) -> None:
        self._doc_repo = doc_repo
        self._search_repo = search_repo

    async def execute(self, document_id: UUID, actor_id: UUID, actor_role: Role) -> None:
        doc = await self._doc_repo.get_by_id(document_id)
        if doc is None:
            raise EntityNotFoundError("Document", str(document_id))
        if actor_role != Role.ADMIN and doc.owner_id != actor_id:
            raise ForbiddenError("You can only delete your own documents.")

        await self._search_repo.delete_chunks_by_document(document_id)
        await self._doc_repo.delete(document_id)

        path = Path(doc.file_path)
        if path.exists():
            path.unlink(missing_ok=True)
