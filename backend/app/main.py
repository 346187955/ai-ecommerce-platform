"""AI 电商平台 FastAPI 应用入口。"""
from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import models
from .cache import CACHE_BACKEND
from .config import settings
from .database import PROJECT_ROOT, init_db
from .routers import ai, analytics, auth, channels, orders, products, stores, tasks, users
from .tasks import start_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_scheduler()
    yield


app = FastAPI(
    title="AI 电商平台 API",
    description="覆盖商品/店铺/用户/RBAC/订单/数据分析、AI 文案生图与工作流、淘宝/天猫/抖音/拼多多渠道对接、异步任务与定时同步。",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time-Ms"] = str(int((time.perf_counter() - start) * 1000))
    return response


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"服务内部错误：{exc}"})


@app.get("/api/health", tags=["系统"])
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "cache_backend": CACHE_BACKEND,
        "scheduler": settings.ENABLE_SCHEDULER,
        "ai_mode": "live" if settings.llm_enabled else "demo",
    }


for r in (auth, users, stores, products, orders, analytics, ai, channels, tasks):
    app.include_router(r.router)

FRONTEND_DIR = PROJECT_ROOT / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
