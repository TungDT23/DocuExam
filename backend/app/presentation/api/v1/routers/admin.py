"""Admin Telemetry & User Management Router."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.application.dtos import UserDTO
from app.domain.entities import User
from app.domain.value_objects import Role
from app.infrastructure.persistence.repositories import (
    SQLAlchemyDocumentRepository,
    SQLAlchemyUserRepository,
)
from app.presentation.dependencies import (
    get_document_repo,
    get_user_repo,
    require_roles,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=list[UserDTO])
async def list_users(
    _: Annotated[User, Depends(require_roles(Role.ADMIN))],
    user_repo: Annotated[SQLAlchemyUserRepository, Depends(get_user_repo)],
) -> list[UserDTO]:
    users = await user_repo.list_all()
    return [UserDTO.model_validate(u) for u in users]


@router.get("/telemetry")
async def get_telemetry(
    _: Annotated[User, Depends(require_roles(Role.ADMIN))],
    user_repo: Annotated[SQLAlchemyUserRepository, Depends(get_user_repo)],
    doc_repo: Annotated[SQLAlchemyDocumentRepository, Depends(get_document_repo)],
) -> dict[str, int | str]:
    users = await user_repo.list_all(limit=1000)
    docs = await doc_repo.list_all(limit=1000)
    return {
        "total_users": len(users),
        "total_documents": len(docs),
        "ready_documents": sum(1 for d in docs if d.status.value == "ready"),
        "failed_documents": sum(1 for d in docs if d.status.value == "failed"),
        "status": "healthy",
    }
