"""数据分析看板：核心指标、30 日趋势、渠道分布、热销商品与库存预警。"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models
from ..cache import cache
from ..channels.adapters import PLATFORM_LABELS
from ..database import get_db
from ..security import require_permission

router = APIRouter(prefix="/api/analytics", tags=["数据分析"])

STATUS_LABELS = {
    "pending": "待付款", "paid": "已付款", "shipped": "已发货",
    "completed": "已完成", "cancelled": "已取消",
}


@router.get("/overview")
def overview(days: int = 30, db: Session = Depends(get_db), _=Depends(require_permission("dashboard:view"))):
    days = max(7, min(90, days))
    key = f"analytics:overview:{days}"
    cached = cache.get(key)
    if cached:
        return cached

    now = datetime.utcnow()
    start = now - timedelta(days=days - 1)
    orders = db.query(models.Order).filter(models.Order.created_at >= start).all()
    valid = [o for o in orders if o.status != "cancelled"]
    revenue = sum(o.total_cents for o in valid) / 100
    order_count = len(valid)
    gmv = sum(o.total_cents for o in orders) / 100

    trend_map = defaultdict(lambda: {"revenue": 0.0, "orders": 0})
    for o in valid:
        d = o.created_at.strftime("%m-%d")
        trend_map[d]["revenue"] += o.total_cents / 100
        trend_map[d]["orders"] += 1
    trend = []
    for i in range(days):
        d = (start + timedelta(days=i)).strftime("%m-%d")
        trend.append({"date": d, "revenue": round(trend_map[d]["revenue"], 2), "orders": trend_map[d]["orders"]})

    channel_map = defaultdict(lambda: {"revenue": 0.0, "orders": 0})
    for o in valid:
        channel_map[o.channel]["revenue"] += o.total_cents / 100
        channel_map[o.channel]["orders"] += 1
    channels = [
        {"channel": ch, "label": PLATFORM_LABELS.get(ch, ch), "revenue": round(v["revenue"], 2), "orders": v["orders"]}
        for ch, v in sorted(channel_map.items(), key=lambda x: -x[1]["revenue"])
    ]

    status_map = defaultdict(int)
    for o in orders:
        status_map[o.status] += 1
    statuses = [{"status": s, "label": STATUS_LABELS.get(s, s), "count": status_map.get(s, 0)} for s in STATUS_LABELS]

    top_products = sorted(db.query(models.Product).all(), key=lambda p: -p.sales)[:6]
    products = [{
        "id": p.id, "title": p.title, "sku": p.sku, "sales": p.sales,
        "stock": p.stock, "revenue": round(p.sales * p.price_cents / 100, 2),
        "cover_url": p.cover_url,
    } for p in top_products]

    low_stock = [{
        "id": p.id, "title": p.title, "sku": p.sku, "stock": p.stock,
    } for p in db.query(models.Product).filter(models.Product.stock < 200).order_by(models.Product.stock).limit(6)]

    stores = db.query(models.Store).all()
    store_stats = []
    for s in stores:
        so = [o for o in valid if o.store_id == s.id]
        store_stats.append({
            "id": s.id, "name": s.name,
            "revenue": round(sum(o.total_cents for o in so) / 100, 2),
            "orders": len(so),
            "products": db.query(models.Product).filter_by(store_id=s.id).count(),
        })

    ai_count = db.query(models.AITask).count()
    sync_success = db.query(models.SyncLog).filter_by(status="success").count()
    prev_start = start - timedelta(days=days)
    prev_revenue = sum(o.total_cents for o in db.query(models.Order)
                       .filter(models.Order.created_at >= prev_start, models.Order.created_at < start,
                               models.Order.status != "cancelled").all()) / 100
    growth = round(((revenue - prev_revenue) / prev_revenue * 100), 1) if prev_revenue else 0.0

    result = {
        "kpi": {
            "revenue": round(revenue, 2),
            "gmv": round(gmv, 2),
            "orders": order_count,
            "aov": round(revenue / order_count, 2) if order_count else 0,
            "products": db.query(models.Product).count(),
            "stores": len(stores),
            "users": db.query(models.User).count(),
            "ai_tasks": ai_count,
            "sync_success": sync_success,
            "growth_percent": growth,
        },
        "trend": trend,
        "channels": channels,
        "statuses": statuses,
        "top_products": products,
        "low_stock": low_stock,
        "stores": store_stats,
        "cache_backend": cache.__class__.__name__,
    }
    cache.set(key, result, ttl=120)
    return result
