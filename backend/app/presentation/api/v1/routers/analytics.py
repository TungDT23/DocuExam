"""Analytics & RAG Benchmark Router."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.application.dtos import BenchmarkRequest, BenchmarkResultDTO, RoomStatisticsDTO
from app.application.use_cases.analytics import GetRoomStatistics, RunBenchmarkComparison
from app.domain.entities import User
from app.domain.value_objects import Role
from app.infrastructure.ai.gemini_gateway import GeminiEmbeddingGateway
from app.infrastructure.persistence.repositories import (
    SQLAlchemyExamRoomRepository,
    SQLAlchemySubmissionRepository,
)
from app.infrastructure.search.hybrid_search import PostgresHybridSearchRepository
from app.presentation.dependencies import (
    get_embedding_gateway,
    get_room_repo,
    get_search_repo,
    get_submission_repo,
    require_roles,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/rooms/{room_id}", response_model=RoomStatisticsDTO)
async def get_room_statistics(
    room_id: UUID,
    _: Annotated[User, Depends(require_roles(Role.CREATOR, Role.ADMIN))],
    room_repo: Annotated[SQLAlchemyExamRoomRepository, Depends(get_room_repo)],
    submission_repo: Annotated[SQLAlchemySubmissionRepository, Depends(get_submission_repo)],
) -> RoomStatisticsDTO:
    return await GetRoomStatistics(room_repo, submission_repo).execute(room_id)


@router.post("/benchmark", response_model=BenchmarkResultDTO)
async def run_benchmark(
    body: BenchmarkRequest,
    _: Annotated[User, Depends(require_roles(Role.CREATOR, Role.ADMIN))],
    search_repo: Annotated[PostgresHybridSearchRepository, Depends(get_search_repo)],
    embedding_gateway: Annotated[GeminiEmbeddingGateway, Depends(get_embedding_gateway)],
) -> BenchmarkResultDTO:
    return await RunBenchmarkComparison(search_repo, embedding_gateway).execute(body)
