"""商品管理（含多条件筛选、缓存、SKU 唯一性校验与库存预警）。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models
from ..cache import cache
from ..database import get_db
from ..schemas import ProductCreate, ProductUpdate
from ..security import require_permission

router = APIRouter(prefix="/api/products", tags=["商品管理"])


@router.get("")
def list_products(
    keyword: str = "",
    status: str = "",
    store_id: int | None = None,
    category_id: int | None = None,
    channel: str = "",
    low_stock: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(require_permission("product:read")),
):
    cache_key = f"products:{keyword}:{status}:{store_id}:{category_id}:{channel}:{low_stock}:{page}:{page_size}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    q = db.query(models.Product)
    if keyword:
        q = q.filter(or_(models.Product.title.like(f"%{keyword}%"), models.Product.sku.like(f"%{keyword}%")))
    if status:
        q = q.filter(models.Product.status == status)
    if store_id:
        q = q.filter(models.Product.store_id == store_id)
    if category_id:
        q = q.filter(models.Product.category_id == category_id)
    if channel:
        q = q.filter(models.Product.channel == channel)
    if low_stock:
        q = q.filter(models.Product.stock < 200)
    total = q.count()
    items = q.order_by(models.Product.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    result = {"items": [p.to_dict() for p in items], "total": total, "page": page, "page_size": page_size}
    cache.set(cache_key, result, ttl=60)
    return result


@router.get("/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db), _=Depends(require_permission("product:read"))):
    p = db.get(models.Product, product_id)
    if not p:
        raise HTTPException(404, "商品不存在")
    return p.to_dict()


@router.post("", status_code=201)
def create_product(body: ProductCreate, db: Session = Depends(get_db), _=Depends(require_permission("product:write"))):
    if db.query(models.Product).filter_by(store_id=body.store_id, sku=body.sku).first():
        raise HTTPException(400, "该店铺下 SKU 已存在")
    data = body.model_dump(exclude={"price", "original_price"})
    data["price_cents"] = int(body.price * 100)
    data["original_price_cents"] = int((body.original_price or body.price * 1.2) * 100)
    data["tags"] = json.dumps(body.tags, ensure_ascii=False)
    if not data.get("cover_url"):
        data["cover_url"] = f"/api/ai/cover/{body.sku}.svg?title={body.title[:20]}"
    p = models.Product(**data)
    db.add(p)
    db.commit()
    db.refresh(p)
    cache.clear_prefix("products:")
    cache.clear_prefix("analytics:")
    return p.to_dict()


@router.put("/{product_id}")
def update_product(product_id: int, body: ProductUpdate, db: Session = Depends(get_db), _=Depends(require_permission("product:write"))):
    p = db.get(models.Product, product_id)
    if not p:
        raise HTTPException(404, "商品不存在")
    data = body.model_dump(exclude_unset=True)
    if "price" in data:
        data["price_cents"] = int(data.pop("price") * 100)
    if "original_price" in data:
        data["original_price_cents"] = int(data.pop("original_price") * 100)
    if "tags" in data:
        data["tags"] = json.dumps(data["tags"], ensure_ascii=False)
    for k, v in data.items():
        setattr(p, k, v)
    db.commit()
    cache.clear_prefix("products:")
    cache.clear_prefix("analytics:")
    return p.to_dict()


@router.delete("/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db), _=Depends(require_permission("product:write"))):
    p = db.get(models.Product, product_id)
    if not p:
        raise HTTPException(404, "商品不存在")
    db.delete(p)
    db.commit()
    cache.clear_prefix("products:")
    cache.clear_prefix("analytics:")
    return {"message": "商品已删除"}
