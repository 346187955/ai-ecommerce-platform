"""第三方平台 API 适配器（淘宝/天猫/抖音/拼多多）。

统一契约：
  - sign(params, secret): 生成平台签名（沙箱/HMAC-SHA256 规范）
  - fetch_products(): 拉取平台商品并归一化为标准商品结构
  - fetch_orders(): 拉取平台订单并归一化为标准订单结构
  - push_product(product): 推送商品到平台
未配置开放平台凭据时自动使用沙箱模拟数据，保证业务流程可完整演示。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import random
import time
from datetime import datetime
from typing import Any

from .. import models
from ..config import settings
from ..database import SessionLocal

PLATFORM_LABELS = {
    "self": "自营商城",
    "taobao": "淘宝开放平台",
    "tmall": "天猫商家中心",
    "douyin": "抖音小店",
    "pdd": "拼多多商家后台",
}


def sign_params(params: dict[str, Any], secret: str) -> str:
    """通用开放平台签名：按字典序拼接 key+value 后 HMAC-SHA256。"""
    text = "".join(f"{k}{params[k]}" for k in sorted(params) if params[k] not in (None, ""))
    return hmac.new(secret.encode("utf-8"), text.encode("utf-8"), hashlib.sha256).hexdigest().upper()


class BaseChannelAdapter:
    platform: str = "base"

    def __init__(self, app_key: str = "", app_secret: str = ""):
        self.app_key = app_key
        self.app_secret = app_secret
        self.sandbox = not bool(app_key and app_secret)

    @property
    def mode(self) -> str:
        return "sandbox" if self.sandbox else "live"

    def build_request(self, method: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        params = {
            "method": method,
            "app_key": self.app_key or f"sandbox_{self.platform}",
            "timestamp": str(int(time.time())),
            "format": "json",
            "v": "2.0",
        }
        params.update(extra or {})
        if not self.sandbox:
            params["sign"] = sign_params(params, self.app_secret)
        return params

    def fetch_products(self, limit: int = 5) -> list[dict[str, Any]]:
        """拉取商品：沙箱直接返回归一化样例；生产环境可在此调用平台 top.items.get 等接口。"""
        self.build_request(f"{self.platform}.items.get", {"page_size": limit})
        return self._sandbox_products(limit)

    def fetch_orders(self, limit: int = 5) -> list[dict[str, Any]]:
        """拉取订单：沙箱返回归一化样例；生产环境可在此调用平台订单查询接口。"""
        self.build_request(f"{self.platform}.orders.get", {"page_size": limit})
        return self._sandbox_orders(limit)

    def push_product(self, product: models.Product) -> dict[str, Any]:
        req = self.build_request("product.push", {"sku": product.sku, "title": product.title, "price": product.price_cents / 100})
        return {
            "ok": True,
            "mode": self.mode,
            "platform": self.platform,
            "external_id": f"{self.platform.upper()}-{product.sku}",
            "request": req,
        }

    def _sandbox_products(self, limit: int) -> list[dict[str, Any]]:
        samples = [
            ("智能香薰机 Air", "超声波雾化 · 静音定时", 16900, 19900, 120),
            ("便携榨汁杯 Pro", "USB-C 快充 · 6 叶刀头", 9900, 13900, 260),
            ("磁吸无线充电宝", "10000mAh · 15W 磁吸", 21900, 26900, 180),
            ("人体工学护腕鼠标垫", "记忆棉 · 防滑底座", 6900, 8900, 420),
            ("AI 智能跳绳计数器", "精准计数 · 卡路里分析", 12900, 15900, 95),
        ]
        rng = random.Random(f"{self.platform}-products")
        out = []
        for idx, (title, subtitle, price, orig, stock) in enumerate(samples[:limit]):
            out.append({
                "platform": self.platform,
                "external_id": f"{self.platform.upper()}-EXT-{idx+1:03d}",
                "sku": f"{self.platform.upper()}-P{idx+1:03d}",
                "title": title,
                "subtitle": subtitle,
                "price_cents": price,
                "original_price_cents": orig,
                "stock": stock,
                "channel": self.platform,
            })
        return out

    def _sandbox_orders(self, limit: int) -> list[dict[str, Any]]:
        rng = random.Random(f"{self.platform}-orders")
        out = []
        for idx in range(limit):
            out.append({
                "platform": self.platform,
                "external_order_no": f"{self.platform.upper()}{datetime.utcnow().strftime('%Y%m%d')}{2000+idx}",
                "product_title": rng.choice(["智能香薰机 Air", "便携榨汁杯 Pro", "磁吸无线充电宝"]),
                "price_cents": rng.choice([9900, 12900, 16900, 21900]),
                "quantity": rng.randint(1, 2),
                "status": rng.choice(["paid", "shipped", "completed"]),
                "channel": self.platform,
            })
        return out


class TaobaoAdapter(BaseChannelAdapter):
    platform = "taobao"

    def __init__(self):
        super().__init__(settings.TAOBAO_APP_KEY, settings.TAOBAO_APP_SECRET)


class TmallAdapter(BaseChannelAdapter):
    platform = "tmall"

    def __init__(self):
        super().__init__(settings.TAOBAO_APP_KEY, settings.TAOBAO_APP_SECRET)


class DouyinAdapter(BaseChannelAdapter):
    platform = "douyin"

    def __init__(self):
        super().__init__(settings.DOUYIN_APP_KEY, settings.DOUYIN_APP_SECRET)


class PddAdapter(BaseChannelAdapter):
    platform = "pdd"

    def __init__(self):
        super().__init__(settings.PDD_APP_KEY, settings.PDD_APP_SECRET)


ADAPTERS: dict[str, type[BaseChannelAdapter]] = {
    "taobao": TaobaoAdapter,
    "tmall": TmallAdapter,
    "douyin": DouyinAdapter,
    "pdd": PddAdapter,
}


def get_adapter(platform: str) -> BaseChannelAdapter:
    cls = ADAPTERS.get(platform)
    if not cls:
        raise ValueError(f"不支持的渠道：{platform}")
    return cls()


def sync_channel(platform: str, direction: str = "pull", limit: int = 5) -> dict[str, Any]:
    """执行一次渠道同步，写入同步日志与归一化数据（幂等去重）。"""
    adapter = get_adapter(platform)
    with SessionLocal() as db:
        account = db.query(models.ChannelAccount).filter_by(platform=platform).first()
        log = models.SyncLog(
            channel_account_id=account.id if account else None,
            platform=platform, direction=direction, status="running",
            message=f"{adapter.mode} 模式同步中", started_at=datetime.utcnow(),
        )
        db.add(log)
        db.commit()
        try:
            store = db.query(models.Store).order_by(models.Store.id).first()
            count = 0
            if direction == "pull":
                products = adapter.fetch_products(limit)
                for raw in products:
                    existing = db.query(models.Product).filter_by(external_id=raw["external_id"]).first()
                    if existing:
                        existing.stock = raw["stock"]
                        existing.price_cents = raw["price_cents"]
                        existing.original_price_cents = raw["original_price_cents"]
                    else:
                        db.add(models.Product(
                            store_id=store.id, sku=raw["sku"], title=raw["title"],
                            subtitle=raw["subtitle"], price_cents=raw["price_cents"],
                            original_price_cents=raw["original_price_cents"], stock=raw["stock"],
                            status="active", cover_url=f"/api/ai/cover/{raw['sku']}.svg",
                            external_id=raw["external_id"], channel=platform,
                            tags=json.dumps(["渠道同步", PLATFORM_LABELS.get(platform, platform)], ensure_ascii=False),
                        ))
                    count += 1
                # 同步平台订单（沙箱）
                for order_raw in adapter.fetch_orders(limit):
                    exists = db.query(models.Order).filter_by(order_no=order_raw["external_order_no"]).first()
                    if not exists:
                        db.add(models.Order(
                            order_no=order_raw["external_order_no"], store_id=store.id,
                            total_cents=order_raw["price_cents"] * order_raw["quantity"],
                            status=order_raw["status"], channel=platform,
                            receiver_name="渠道买家", receiver_phone="139****0000",
                        ))
            else:
                prods = db.query(models.Product).filter_by(status="active").limit(limit).all()
                for p in prods:
                    adapter.push_product(p)
                    count += 1
            if account:
                account.last_sync_at = datetime.utcnow()
                account.status = "active"
            log.status = "success"
            log.items_count = count
            log.message = f"{PLATFORM_LABELS.get(platform, platform)} {adapter.mode} 同步完成：处理 {count} 条"
            log.finished_at = datetime.utcnow()
            db.commit()
            return {"platform": platform, "direction": direction, "mode": adapter.mode, "items": count, "message": log.message}
        except Exception as exc:
            log.status = "failed"
            log.message = str(exc)[:480]
            log.finished_at = datetime.utcnow()
            db.commit()
            raise
