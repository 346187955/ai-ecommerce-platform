"""AI 自动化工作流：一键完成「文案 → 主图 → 图析定价 → 建品 → 多渠道分发」。"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from .. import models
from ..channels.adapters import sync_channel
from ..database import SessionLocal
from .provider import analyze_image, generate_copywriting, generate_image


def run_launch_workflow(payload: dict[str, Any], user_id: int | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    keywords = str(payload.get("keywords") or payload.get("title") or "AI 智能新品").strip()
    steps: list[dict[str, Any]] = []

    copy = generate_copywriting({
        "keywords": keywords,
        "style": payload.get("style", "专业"),
        "audience": payload.get("audience", "都市年轻消费者"),
        "category": payload.get("category", "精选好物"),
    }, user_id=user_id)
    steps.append({"step": 1, "name": "AI 商品文案生成", "status": "success", "provider": copy["provider"], "result": copy["title"]})

    image = generate_image({"prompt": copy["title"], "style": payload.get("image_style", "商业摄影")}, user_id=user_id)
    steps.append({"step": 2, "name": "AI 商品主图生成", "status": "success", "provider": image["provider"], "result": image["image_url"]})

    analysis = analyze_image({"description": f"{copy['title']} {copy['subtitle']}"}, user_id=user_id)
    steps.append({"step": 3, "name": "多模态图像分析与定价", "status": "success", "provider": analysis["provider"], "result": analysis["suggested_price_range"]})

    with SessionLocal() as db:
        store = db.get(models.Store, int(payload["store_id"])) if payload.get("store_id") else db.query(models.Store).order_by(models.Store.id).first()
        category = db.query(models.Category).filter_by(name=analysis["category"]).first()
        if not category:
            category = db.query(models.Category).order_by(models.Category.id).first()
        price_yuan = payload.get("price")
        if price_yuan is None:
            # 取建议价区间中位数
            nums = [int(n) for n in __import__("re").findall(r"\d+", analysis["suggested_price_range"])]
            price_yuan = sum(nums) / len(nums) if nums else 199.0
        sku = f"AI-{uuid.uuid4().hex[:8].upper()}"
        product = models.Product(
            store_id=store.id,
            category_id=category.id if category else None,
            sku=sku,
            title=copy["title"],
            subtitle=copy["subtitle"],
            description=copy["description"] + "\n\n核心卖点：\n" + "\n".join(f"· {p}" for p in copy["selling_points"]),
            price_cents=int(float(price_yuan) * 100),
            original_price_cents=int(float(price_yuan) * 1.25 * 100),
            stock=int(payload.get("stock", 100)),
            status="active" if payload.get("publish", True) else "draft",
            cover_url=image["image_url"],
            ai_generated=True,
            tags=json.dumps(copy["hashtags"], ensure_ascii=False),
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        product_id, product_dict = product.id, product.to_dict()

    sync_result = None
    if payload.get("auto_sync"):
        platform = str(payload.get("channel") or "taobao")
        try:
            sync_result = sync_channel(platform, "push", limit=3)
            steps.append({"step": 4, "name": f"分发至{platform}", "status": "success", "provider": "channel_adapter", "result": sync_result["message"]})
        except Exception as exc:
            steps.append({"step": 4, "name": f"分发至{platform}", "status": "failed", "provider": "channel_adapter", "result": str(exc)})

    result = {
        "product": product_dict,
        "copywriting": copy,
        "image": image,
        "analysis": analysis,
        "steps": steps,
        "sync": sync_result,
        "duration_ms": int((time.perf_counter() - started) * 1000),
    }
    with SessionLocal() as db:
        db.add(models.AITask(
            task_type="workflow", status="success", provider="workflow",
            input_json=json.dumps(payload, ensure_ascii=False, default=str),
            output_json=json.dumps({"product_id": product_id, "steps": len(steps)}, ensure_ascii=False),
            created_by=user_id, duration_ms=result["duration_ms"],
        ))
        db.commit()
    return result
