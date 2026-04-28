import uuid
from datetime import UTC, datetime

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.agents.orchestrator import run_analysis
from app.db.database import fetch_all_runs, fetch_run, upsert_run
from app.schemas.models import AnalyzeRequest, CreditAnalysis, RunStatus

logger = structlog.get_logger()
router = APIRouter()

_runs: dict[str, RunStatus] = {}


async def _execute_run(run_id: str, query: str, filters: dict) -> None:
    _runs[run_id].status = "running"
    await upsert_run(_runs[run_id])
    logger.info("run_started", run_id=run_id)
    try:
        result_dict = await run_analysis(query, filters)
        _runs[run_id].result = CreditAnalysis(**result_dict)
        _runs[run_id].status = "completed"
        logger.info("run_completed", run_id=run_id, risk_score=result_dict.get("risk_score"))
    except Exception as exc:
        _runs[run_id].error = str(exc)
        _runs[run_id].status = "failed"
        logger.error("run_failed", run_id=run_id, error=str(exc))
    finally:
        await upsert_run(_runs[run_id])


@router.post("/analyze", response_model=RunStatus, status_code=202)
async def create_analysis(request: AnalyzeRequest, background_tasks: BackgroundTasks):
    run_id = str(uuid.uuid4())
    run = RunStatus(
        run_id=run_id,
        query=request.query,
        status="pending",
        created_at=datetime.now(UTC),
    )
    _runs[run_id] = run
    await upsert_run(run)
    background_tasks.add_task(_execute_run, run_id, request.query, request.filters)
    logger.info("run_created", run_id=run_id, query=request.query)
    return run


@router.get("/analyze/{run_id}", response_model=RunStatus)
async def get_analysis(run_id: str):
    if run_id in _runs:
        return _runs[run_id]
    run = await fetch_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.get("/analyses", response_model=list[RunStatus])
async def list_analyses(limit: int = 100):
    return await fetch_all_runs(limit=limit)


@router.get("/health")
async def health():
    return {"status": "ok", "runs_in_memory": len(_runs)}
