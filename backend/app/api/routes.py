from redis.exceptions import RedisError
from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.models.schemas import HealthResponse, JobResponse, MemoRequest, MemoResponse
from app.services.cache import get_redis_connection
from app.services.jobs import enqueue_or_get_cached, read_job
from app.services.orchestrator import generate_memo

router = APIRouter()


@router.get('/health', response_model=HealthResponse)
def health_check() -> HealthResponse:
    redis_ok = False
    try:
        redis_ok = bool(get_redis_connection().ping())
    except RedisError:
        redis_ok = False
    return HealthResponse(ok=True, redis=redis_ok, queue_name=settings.queue_name)


@router.post('/jobs', response_model=JobResponse)
def create_job(payload: MemoRequest) -> JobResponse:
    try:
        return enqueue_or_get_cached(payload.query)
    except RedisError as exc:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}") from exc


@router.get('/jobs/{job_id}', response_model=JobResponse)
def get_job(job_id: str) -> JobResponse:
    try:
        return read_job(job_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Unable to fetch job {job_id}: {exc}") from exc


@router.post('/memo', response_model=MemoResponse)
def create_memo(payload: MemoRequest) -> MemoResponse:
    return generate_memo(payload)
