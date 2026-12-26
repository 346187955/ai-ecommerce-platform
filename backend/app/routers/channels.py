"""第三方平台账号、同步日志与手动同步接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models
from ..channels.adapters import PLATFORM_LABELS, sign_params, sync_channel
from ..database import get_db
from ..schemas import SyncRequest
from ..security import require_permission
from ..tasks import enqueue_channel_sync

router = APIRouter(prefix="/api/channels", tags=["多渠道对接"])


@router.get("/platforms")
def platforms(_=Depends(require_permission("channel:read"))):
    return {"items": [{"code": k, "label": v} for k, v in PLATFORM_LABELS.items()]}


@router.get("/accounts")
def accounts(db: Session = Depends(get_db), _=Depends(require_permission("channel:read"))):
    return {"items": [a.to_dict() for a in db.query(models.ChannelAccount).order_by(models.ChannelAccount.id).all()]}


@router.get("/logs")
def logs(limit: int = 30, db: Session = Depends(get_db), _=Depends(require_permission("channel:read"))):
    items = db.query(models.SyncLog).order_by(models.SyncLog.id.desc()).limit(min(limit, 100)).all()
    return {"items": [l.to_dict() for l in items]}


@router.post("/sync")
def sync(body: SyncRequest, _=Depends(require_permission("channel:write"))):
    if body.async_mode:
        job = enqueue_channel_sync(body.platform, body.direction)
        return {"mode": "async", "job": job.to_dict()}
    try:
        return {"mode": "sync", "result": sync_channel(body.platform, body.direction, limit=body.limit)}
    except Exception as exc:
        raise HTTPException(400, str(exc))


@router.post("/sign-demo")
def sign_demo(params: dict, secret: str = "", _=Depends(require_permission("channel:read"))):
    """开放平台签名算法自检工具，便于对接方核对签名逻辑。"""
    return {"sign": sign_params(params, secret or "demo-secret")}
