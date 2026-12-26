"""异步任务队列与定时调度（无需外部 Broker 即可运行，支持持久化任务状态）。"""
from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from . import models
from .channels.adapters import sync_channel
from .config import settings
from .database import SessionLocal

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="ai-ec-job")
_scheduler_started = False


def submit_job(job_type: str, payload: dict[str, Any], runner: Callable[[int, dict, Callable], dict]) -> models.BackgroundJob:
    """创建后台任务记录并异步执行。"""
    with SessionLocal() as db:
        job = models.BackgroundJob(
            job_type=job_type, status="queued", progress=0,
            payload=json.dumps(payload, ensure_ascii=False),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        job_id = job.id

    def _progress(value: int) -> None:
        with SessionLocal() as session:
            item = session.get(models.BackgroundJob, job_id)
            if item:
                item.progress = max(0, min(100, value))
                item.status = "running"
                session.commit()

    def _execute() -> None:
        with SessionLocal() as db:
            item = db.get(models.BackgroundJob, job_id)
            if item:
                item.status = "running"
                item.progress = 10
                db.commit()
        try:
            result = runner(job_id, payload, _progress)
            with SessionLocal() as db:
                item = db.get(models.BackgroundJob, job_id)
                if item:
                    item.status = "success"
                    item.progress = 100
                    item.result = json.dumps(result, ensure_ascii=False, default=str)
                    db.commit()
        except Exception as exc:
            with SessionLocal() as db:
                item = db.get(models.BackgroundJob, job_id)
                if item:
                    item.status = "failed"
                    item.error = str(exc)[:480]
                    db.commit()

    _executor.submit(_execute)
    with SessionLocal() as db:
        return db.get(models.BackgroundJob, job_id)


def _channel_sync_runner(job_id: int, payload: dict, progress: Callable[[int], None]) -> dict:
    platform = payload.get("platform", "taobao")
    direction = payload.get("direction", "pull")
    progress(40)
    result = sync_channel(platform, direction=direction)
    progress(90)
    return result


def enqueue_channel_sync(platform: str, direction: str = "pull") -> models.BackgroundJob:
    return submit_job("channel_sync", {"platform": platform, "direction": direction}, _channel_sync_runner)


def _ai_workflow_runner(job_id: int, payload: dict, progress: Callable[[int], None]) -> dict:
    from .ai.workflow import run_launch_workflow
    progress(30)
    result = run_launch_workflow(payload)
    progress(90)
    return result


def enqueue_ai_workflow(payload: dict) -> models.BackgroundJob:
    return submit_job("ai_workflow", payload, _ai_workflow_runner)


def _scheduler_loop() -> None:
    interval = max(5, settings.SYNC_INTERVAL_MINUTES) * 60
    while True:
        time.sleep(interval)
        try:
            with SessionLocal() as db:
                platforms = [
                    a.platform for a in db.query(models.ChannelAccount)
                    .filter(models.ChannelAccount.status == "active").all()
                ]
            for platform in platforms:
                enqueue_channel_sync(platform, "pull")
        except Exception:
            pass


def start_scheduler() -> None:
    global _scheduler_started
    if not _scheduler_started and settings.ENABLE_SCHEDULER:
        _scheduler_started = True
        t = threading.Thread(target=_scheduler_loop, name="ai-ec-scheduler", daemon=True)
        t.start()
