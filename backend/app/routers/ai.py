"""AI 能力接口：文案、生图、多模态分析、自动化工作流与调用审计。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from .. import models
from ..ai.provider import analyze_image, generate_copywriting, generate_image, render_cover_svg
from ..ai.workflow import run_launch_workflow
from ..config import settings
from ..database import get_db
from ..schemas import AnalyzeRequest, CopywritingRequest, ImageRequest, WorkflowRequest
from ..security import require_permission

router = APIRouter(prefix="/api/ai", tags=["AI 能力"])


@router.get("/status")
def ai_status(_=Depends(require_permission("ai:use"))):
    return {
        "llm_enabled": settings.llm_enabled,
        "llm_model": settings.LLM_MODEL,
        "image_api_enabled": settings.image_api_enabled,
        "image_model": settings.IMAGE_MODEL,
        "mode": "live" if settings.llm_enabled else "demo",
        "capabilities": ["商品文案生成", "AI 商品主图生成", "多模态图像分析", "一键上架工作流"],
    }


@router.post("/copywriting")
def copywriting(body: CopywritingRequest, user: models.User = Depends(require_permission("ai:use"))):
    return generate_copywriting(body.model_dump(), user_id=user.id)


@router.post("/image")
def image(body: ImageRequest, user: models.User = Depends(require_permission("ai:use"))):
    return generate_image(body.model_dump(), user_id=user.id)


@router.get("/cover/{seed}.svg")
def cover(seed: str, title: str = ""):
    return Response(content=render_cover_svg(seed, title), media_type="image/svg+xml")


@router.post("/analyze")
def analyze(body: AnalyzeRequest, user: models.User = Depends(require_permission("ai:use"))):
    return analyze_image(body.model_dump(), user_id=user.id)


@router.post("/workflow")
def workflow(body: WorkflowRequest, user: models.User = Depends(require_permission("ai:use"))):
    return run_launch_workflow(body.model_dump(), user_id=user.id)


@router.get("/history")
def history(
    task_type: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(require_permission("ai:use")),
):
    q = db.query(models.AITask)
    if task_type:
        q = q.filter(models.AITask.task_type == task_type)
    total = q.count()
    items = q.order_by(models.AITask.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [t.to_dict() for t in items], "total": total}
