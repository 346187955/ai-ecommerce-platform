"""登录认证与当前用户信息。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..pwd import verify_password
from ..schemas import LoginRequest
from ..security import ALL_PERMISSIONS, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/login")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(username=body.username).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if user.status != "active":
        raise HTTPException(status_code=403, detail="账号已被禁用")
    user.last_login_at = datetime.utcnow()
    db.commit()
    token = create_access_token(user.id, user.username, user.role.code if user.role else "")
    return {"access_token": token, "token_type": "bearer", "user": user.to_dict()}


@router.get("/me")
def me(user: models.User = Depends(get_current_user)):
    return user.to_dict()


@router.post("/logout")
def logout():
    return {"message": "已退出登录（请清除本地令牌）"}


@router.get("/permissions")
def permissions(user: models.User = Depends(get_current_user)):
    return {"all": ALL_PERMISSIONS, "mine": models.json_loads(user.role.permissions) if user.role else []}
