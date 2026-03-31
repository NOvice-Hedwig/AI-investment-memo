from __future__ import annotations

from typing import Any

from rq import Retry
from rq.job import Job
from rq import get_current_job

from app.core.config import settings
from app.models.schemas import JobResponse, MemoRequest, MemoResponse, initial_workflow
from app.services.cache import get_cached_result, normalize_query, set_cached_result
from app.services.orchestrator import generate_memo
from app.services.queue import get_queue


def _serialize_workflow(workflow) -> list[dict[str, Any]]:
    return [step.model_dump() if hasattr(step, "model_dump") else step for step in workflow]


def enqueue_or_get_cached(query: str) -> JobResponse:
    cached = get_cached_result(query)
    if cached:
        result = MemoResponse(**cached)
        return JobResponse(
            job_id=f"cache:{normalize_query(query).replace(' ', '-')}",
            status="completed",
            cached=True,
            query=query,
            workflow=result.workflow,
            result=result,
        )

    queue = get_queue()
    job = queue.enqueue(
        process_memo_job,
        query,
        retry=Retry(max=1, interval=[10]),
        result_ttl=settings.result_ttl_seconds,
        failure_ttl=settings.result_ttl_seconds,
    )
    job.meta["query"] = query
    job.meta["workflow"] = _serialize_workflow(initial_workflow())
    job.save_meta()

    return JobResponse(job_id=job.id, status="queued", cached=False, query=query, workflow=initial_workflow())


def process_memo_job(query: str) -> dict[str, Any]:
    job = get_current_job()
    if job is None:
        raise RuntimeError("Worker job context is not available.")

    def report(workflow) -> None:
        job.meta["workflow"] = _serialize_workflow(workflow)
        job.meta["query"] = query
        job.save_meta()

    try:
        result = generate_memo(MemoRequest(query=query), report_progress=report)
        payload = result.model_dump(mode="json")
        set_cached_result(query, payload)
        report(result.workflow)
        return payload
    except Exception as exc:
        job.meta["error"] = str(exc)
        job.save_meta()
        raise


def read_job(job_id: str) -> JobResponse:
    job = Job.fetch(job_id, connection=get_queue().connection)

    raw_status = job.get_status(refresh=True)
    status = raw_status.value if hasattr(raw_status, "value") else str(raw_status)

    workflow = job.meta.get("workflow") or []
    query = job.meta.get("query") or ""

    if status == "finished":
        result = MemoResponse(**job.result)
        return JobResponse(
            job_id=job.id,
            status="completed",
            query=query,
            workflow=result.workflow,
            result=result,
        )

    error = None
    if status == "failed":
        error = job.meta.get("error") or (job.exc_info.splitlines()[-1] if job.exc_info else "Job failed")

    return JobResponse(
        job_id=job.id,
        status="failed" if status == "failed" else status,
        query=query,
        workflow=workflow,
        error=error,
    )