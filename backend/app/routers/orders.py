"""订单管理与状态流转。"""
from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models
from ..cache import cache
from ..database import get_db
from ..schemas import OrderCreate, OrderStatusUpdate
from ..security import require_permission

router = APIRouter(prefix="/api/orders", tags=["订单管理"])

ALLOWED_TRANSITIONS = {
    "pending": {"paid", "cancelled"},
    "paid": {"shipped", "cancelled"},
    "shipped": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


@router.get("")
def list_orders(
    status: str = "",
    channel: str = "",
    keyword: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _=Depends(require_permission("order:read")),
):
    q = db.query(models.Order)
    if status:
        q = q.filter(models.Order.status == status)
    if channel:
        q = q.filter(models.Order.channel == channel)
    if keyword:
        q = q.filter(models.Order.order_no.like(f"%{keyword}%"))
    total = q.count()
    items = q.order_by(models.Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [o.to_dict() for o in items], "total": total, "page": page, "page_size": page_size}


@router.get("/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), _=Depends(require_permission("order:read"))):
    o = db.get(models.Order, order_id)
    if not o:
        raise HTTPException(404, "订单不存在")
    return o.to_dict()


@router.post("", status_code=201)
def create_order(body: OrderCreate, db: Session = Depends(get_db), _=Depends(require_permission("order:write"))):
    total = 0
    order_items = []
    store_id = body.store_id
    for row in body.items:
        product = db.get(models.Product, int(row["product_id"]))
        if not product:
            raise HTTPException(400, f"商品 {row.get('product_id')} 不存在")
        qty = max(1, int(row.get("quantity", 1)))
        if product.stock < qty:
            raise HTTPException(400, f"商品「{product.title}」库存不足")
        product.stock -= qty
        product.sales += qty
        store_id = store_id or product.store_id
        total += product.price_cents * qty
        order_items.append(models.OrderItem(
            product_id=product.id, product_title=product.title,
            sku=product.sku, price_cents=product.price_cents, quantity=qty,
        ))
    order = models.Order(
        order_no=f"EC{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{__import__('random').randint(100, 999)}",
        store_id=store_id, total_cents=total, status="paid", channel=body.channel,
        receiver_name=body.receiver_name, receiver_phone=body.receiver_phone,
        receiver_address=body.receiver_address, remark=body.remark,
        paid_at=datetime.utcnow(), items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    cache.clear_prefix("analytics:")
    cache.clear_prefix("products:")
    return order.to_dict()


@router.patch("/{order_id}/status")
def update_order_status(order_id: int, body: OrderStatusUpdate, db: Session = Depends(get_db), _=Depends(require_permission("order:write"))):
    order = db.get(models.Order, order_id)
    if not order:
        raise HTTPException(404, "订单不存在")
    if body.status not in ALLOWED_TRANSITIONS.get(order.status, set()):
        raise HTTPException(400, f"不允许从「{order.status}」流转到「{body.status}」")
    order.status = body.status
    if body.status == "paid" and not order.paid_at:
        order.paid_at = datetime.utcnow()
    db.commit()
    cache.clear_prefix("analytics:")
    return order.to_dict()
