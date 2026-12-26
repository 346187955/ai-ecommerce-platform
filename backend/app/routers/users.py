"""用户管理与 RBAC 角色权限。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models
from ..cache import cache
from ..database import get_db
from ..pwd import hash_password
from ..schemas import RoleCreate, RoleUpdate, UserCreate, UserUpdate
from ..security import ALL_PERMISSIONS, require_permission

router = APIRouter(tags=["用户与权限"])


@router.get("/api/permissions")
def list_permissions(_=Depends(require_permission("user:read"))):
    return {"items": ALL_PERMISSIONS}


@router.get("/api/roles")
def list_roles(db: Session = Depends(get_db), _=Depends(require_permission("user:read"))):
    return {"items": [r.to_dict() for r in db.query(models.Role).all()]}


@router.post("/api/roles", status_code=201)
def create_role(body: RoleCreate, db: Session = Depends(get_db), _=Depends(require_permission("role:write"))):
    if db.query(models.Role).filter_by(code=body.code).first():
        raise HTTPException(400, "角色编码已存在")
    role = models.Role(**body.model_dump(), permissions=__import__("json").dumps(body.permissions, ensure_ascii=False))
    db.add(role)
    db.commit()
    db.refresh(role)
    return role.to_dict()


@router.put("/api/roles/{role_id}")
def update_role(role_id: int, body: RoleUpdate, db: Session = Depends(get_db), _=Depends(require_permission("role:write"))):
    role = db.get(models.Role, role_id)
    if not role:
        raise HTTPException(404, "角色不存在")
    data = body.model_dump(exclude_unset=True)
    if "permissions" in data:
        data["permissions"] = __import__("json").dumps(data["permissions"], ensure_ascii=False)
    for k, v in data.items():
        setattr(role, k, v)
    db.commit()
    cache.clear_prefix("analytics:")
    return role.to_dict()


@router.delete("/api/roles/{role_id}")
def delete_role(role_id: int, db: Session = Depends(get_db), _=Depends(require_permission("role:write"))):
    role = db.get(models.Role, role_id)
    if not role:
        raise HTTPException(404, "角色不存在")
    if role.code == "admin" or db.query(models.User).filter_by(role_id=role_id).count() > 0:
        raise HTTPException(400, "内置管理员角色或已分配用户的角色不可删除")
    db.delete(role)
    db.commit()
    return {"message": "角色已删除"}


@router.get("/api/users")
def list_users(
    keyword: str = "",
    status: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(require_permission("user:read")),
):
    q = db.query(models.User)
    if keyword:
        q = q.filter(models.User.username.like(f"%{keyword}%") | models.User.nickname.like(f"%{keyword}%"))
    if status:
        q = q.filter(models.User.status == status)
    total = q.count()
    items = q.order_by(models.User.id).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [u.to_dict() for u in items], "total": total, "page": page, "page_size": page_size}


@router.post("/api/users", status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db), _=Depends(require_permission("user:write"))):
    if db.query(models.User).filter_by(username=body.username).first():
        raise HTTPException(400, "用户名已存在")
    data = body.model_dump(exclude={"password"})
    data["password_hash"] = hash_password(body.password)
    user = models.User(**data)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user.to_dict()


@router.put("/api/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db), _=Depends(require_permission("user:write"))):
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(404, "用户不存在")
    data = body.model_dump(exclude_unset=True)
    if "password" in data:
        data["password_hash"] = hash_password(data.pop("password"))
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    return user.to_dict()


@router.delete("/api/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), current=Depends(require_permission("user:write"))):
    if user_id == current.id:
        raise HTTPException(400, "不能删除当前登录账号")
    user = db.get(models.User, user_id)
    if not user:
        raise HTTPException(404, "用户不存在")
    db.delete(user)
    db.commit()
    return {"message": "用户已删除"}
