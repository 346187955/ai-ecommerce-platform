"""异步任务中心：查询任务状态、提交渠道同步与 AI 工作流。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..schemas import SyncRequest, WorkflowRequest
from ..security import require_permission
from ..tasks import enqueue_ai_workflow, enqueue_channel_sync

router = APIRouter(prefix="/api/jobs", tags=["异步任务"])


@router.get("")
def list_jobs(
    status: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(require_permission("task:read")),
):
    q = db.query(models.BackgroundJob)
    if status:
        q = q.filter(models.BackgroundJob.status == status)
    total = q.count()
    items = q.order_by(models.BackgroundJob.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [j.to_dict() for j in items], "total": total}


@router.get("/{job_id}")
def get_job(job_id: int, db: Session = Depends(get_db), _=Depends(require_permission("task:read"))):
    job = db.get(models.BackgroundJob, job_id)
    if not job:
        raise HTTPException(404, "任务不存在")
    return job.to_dict()


@router.post("/channel-sync", status_code=202)
def submit_sync(body: SyncRequest, _=Depends(require_permission("task:write"))):
    job = enqueue_channel_sync(body.platform, body.direction)
    return job.to_dict()


@router.post("/ai-workflow", status_code=202)
def submit_workflow(body: WorkflowRequest, _=Depends(require_permission("task:write"))):
    job = enqueue_ai_workflow(body.model_dump())
    return job.to_dict()
