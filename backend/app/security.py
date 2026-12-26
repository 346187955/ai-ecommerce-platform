"""认证与权限：JWT 令牌、RBAC 依赖。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import models
from .config import settings
from .database import get_db

bearer_scheme = HTTPBearer(auto_error=False)

ALL_PERMISSIONS = [
    "dashboard:view",
    "product:read", "product:write",
    "store:read", "store:write",
    "order:read", "order:write",
    "user:read", "user:write",
    "role:read", "role:write",
    "ai:use",
    "channel:read", "channel:write",
    "task:read", "task:write",
]


def create_access_token(user_id: int, username: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=settings.JWT_EXPIRE_HOURS)
    payload = {"sub": str(user_id), "username": username, "role": role, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期，请重新登录")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="无效的访问令牌")


def extract_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str | None:
    """兼容标准 Authorization 头、自定义 X-Auth-Token 头与 Cookie。

    部分反向代理/发布网关会覆盖 Authorization 头，使用自定义头可绕过该限制。
    """
    custom = request.headers.get("X-Auth-Token")
    if custom:
        return custom.removeprefix("Bearer ").strip()
    cookie = request.cookies.get("aiec_token")
    if cookie:
        return cookie.strip()
    return credentials.credentials if credentials else None


def get_current_user(
    token: str | None = Depends(extract_token),
    db: Session = Depends(get_db),
) -> models.User:
    """解析 JWT 并返回当前用户。"""
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="请先登录")
    payload = decode_token(token)
    user = db.get(models.User, int(payload["sub"]))
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不存在或已禁用")
    return user


def require_permission(permission: str) -> Callable:
    def checker(user: models.User = Depends(get_current_user)) -> models.User:
        perms = models.json_loads(user.role.permissions) if user.role else []
        if "admin:all" not in perms and permission not in perms:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"缺少权限：{permission}")
        return user
    return checker
