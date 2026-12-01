"""Domain-specific exceptions. Zero framework dependencies."""


class DomainException(Exception):
    """Base exception for all domain errors."""

    def __init__(self, message: str, code: str = "DOMAIN_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class EntityNotFoundError(DomainException):
    def __init__(self, entity: str, identifier: str) -> None:
        super().__init__(
            message=f"{entity} with identifier '{identifier}' was not found.",
            code="ENTITY_NOT_FOUND",
        )


class DuplicateEmailError(DomainException):
    def __init__(self, email: str) -> None:
        super().__init__(
            message=f"A user with email '{email}' already exists.",
            code="DUPLICATE_EMAIL",
        )


class InvalidCredentialsError(DomainException):
    def __init__(self) -> None:
        super().__init__(
            message="Invalid email or password.",
            code="INVALID_CREDENTIALS",
        )


class UnauthorizedError(DomainException):
    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message=message, code="UNAUTHORIZED")


class ForbiddenError(DomainException):
    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(message=message, code="FORBIDDEN")


class InvalidDocumentError(DomainException):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="INVALID_DOCUMENT")


class DocumentProcessingError(DomainException):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="DOCUMENT_PROCESSING_ERROR")


class ExamGenerationError(DomainException):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="EXAM_GENERATION_ERROR")


class InsufficientContextError(DomainException):
    def __init__(self, message: str = "Not enough document context to generate questions.") -> None:
        super().__init__(message=message, code="INSUFFICIENT_CONTEXT")


class InvalidRoomCodeError(DomainException):
    def __init__(self, room_code: str) -> None:
        super().__init__(
            message=f"Exam room '{room_code}' does not exist or is inactive.",
            code="INVALID_ROOM_CODE",
        )


class RoomExpiredError(DomainException):
    def __init__(self, room_code: str) -> None:
        super().__init__(
            message=f"Exam room '{room_code}' has expired.",
            code="ROOM_EXPIRED",
        )


class RoomClosedError(DomainException):
    def __init__(self, room_code: str) -> None:
        super().__init__(
            message=f"Exam room '{room_code}' is currently closed.",
            code="ROOM_CLOSED",
        )


class SubmissionAlreadyCompletedError(DomainException):
    def __init__(self) -> None:
        super().__init__(
            message="This exam submission has already been finalized.",
            code="SUBMISSION_COMPLETED",
        )
