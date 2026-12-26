"""店铺与商品分类管理。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models
from ..cache import cache
from ..database import get_db
from ..schemas import StoreCreate, StoreUpdate
from ..security import require_permission

router = APIRouter(tags=["店铺管理"])


@router.get("/api/stores")
def list_stores(db: Session = Depends(get_db), _=Depends(require_permission("store:read"))):
    return {"items": [s.to_dict() for s in db.query(models.Store).order_by(models.Store.id).all()]}


@router.post("/api/stores", status_code=201)
def create_store(body: StoreCreate, db: Session = Depends(get_db), _=Depends(require_permission("store:write"))):
    if db.query(models.Store).filter_by(code=body.code).first():
        raise HTTPException(400, "店铺编码已存在")
    store = models.Store(**body.model_dump())
    db.add(store)
    db.commit()
    db.refresh(store)
    cache.clear_prefix("analytics:")
    return store.to_dict()


@router.put("/api/stores/{store_id}")
def update_store(store_id: int, body: StoreUpdate, db: Session = Depends(get_db), _=Depends(require_permission("store:write"))):
    store = db.get(models.Store, store_id)
    if not store:
        raise HTTPException(404, "店铺不存在")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(store, k, v)
    db.commit()
    cache.clear_prefix("analytics:")
    return store.to_dict()


@router.delete("/api/stores/{store_id}")
def delete_store(store_id: int, db: Session = Depends(get_db), _=Depends(require_permission("store:write"))):
    store = db.get(models.Store, store_id)
    if not store:
        raise HTTPException(404, "店铺不存在")
    if db.query(models.Product).filter_by(store_id=store_id).count() > 0:
        raise HTTPException(400, "店铺下仍有商品，禁止删除")
    db.delete(store)
    db.commit()
    return {"message": "店铺已删除"}


@router.get("/api/categories")
def list_categories(db: Session = Depends(get_db), _=Depends(require_permission("product:read"))):
    return {"items": [c.to_dict() for c in db.query(models.Category).order_by(models.Category.sort_order, models.Category.id).all()]}
