"""数据库连接、会话管理、建表与演示数据初始化。"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from . import models
from .config import settings
from .pwd import hash_password

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_db_url = settings.DATABASE_URL
if _db_url.startswith("sqlite:///./"):
    rel = _db_url.replace("sqlite:///./", "", 1)
    (PROJECT_ROOT / Path(rel).parent).mkdir(parents=True, exist_ok=True)
    _db_url = f"sqlite:///{PROJECT_ROOT / rel}"

connect_args = {"check_same_thread": False} if _db_url.startswith("sqlite") else {}
engine = create_engine(
    _db_url,
    connect_args=connect_args,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """创建表结构并写入幂等演示数据。"""
    models.Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.scalar(select(models.Role).limit(1)) is None:
            _seed(db)


def _seed(db: Session) -> None:
    roles = [
        models.Role(
            code="admin", name="超级管理员", description="拥有全部模块权限",
            permissions=json.dumps(["admin:all"], ensure_ascii=False),
        ),
        models.Role(
            code="operator", name="运营专员", description="商品、订单、店铺与 AI 运营权限",
            permissions=json.dumps([
                "dashboard:view", "product:read", "product:write", "store:read",
                "order:read", "order:write", "ai:use", "channel:read", "channel:write", "task:read",
            ], ensure_ascii=False),
        ),
        models.Role(
            code="analyst", name="数据分析师", description="只读分析与渠道数据查看",
            permissions=json.dumps([
                "dashboard:view", "product:read", "order:read", "channel:read", "task:read",
            ], ensure_ascii=False),
        ),
        models.Role(
            code="viewer", name="访客", description="基础只读权限",
            permissions=json.dumps(["dashboard:view", "product:read"], ensure_ascii=False),
        ),
    ]
    db.add_all(roles)
    db.flush()
    role_map = {r.code: r.id for r in roles}

    stores = [
        models.Store(code="ST-DIGITAL", name="智选数码旗舰店", description="专注智能硬件与数码配件，AI 选品驱动", logo_url="/api/ai/cover/store-digital.svg"),
        models.Store(code="ST-LIFE", name="云间生活馆", description="智能家居与品质生活美学", logo_url="/api/ai/cover/store-life.svg"),
        models.Store(code="ST-FOOD", name="轻食美学工坊", description="健康轻食、咖啡与下午茶", logo_url="/api/ai/cover/store-food.svg"),
    ]
    db.add_all(stores)
    db.flush()

    users = [
        models.User(username=settings.ADMIN_USERNAME, email="admin@aiexample.cn", phone="13800000001",
                    password_hash=hash_password(settings.ADMIN_PASSWORD), nickname="平台管理员",
                    role_id=role_map["admin"], status="active"),
        models.User(username="operator", email="operator@aiexample.cn", phone="13800000002",
                    password_hash=hash_password("Op@123456"), nickname="林运营",
                    role_id=role_map["operator"], store_id=stores[0].id, status="active"),
        models.User(username="analyst", email="analyst@aiexample.cn", phone="13800000003",
                    password_hash=hash_password("An@123456"), nickname="陈分析",
                    role_id=role_map["analyst"], status="active"),
        models.User(username="viewer", email="viewer@aiexample.cn", phone="13800000004",
                    password_hash=hash_password("View@123456"), nickname="访客账号",
                    role_id=role_map["viewer"], status="active"),
    ]
    db.add_all(users)
    db.flush()

    categories = [
        models.Category(name="数码电子", sort_order=1),
        models.Category(name="智能家居", sort_order=2),
        models.Category(name="美妆个护", sort_order=3),
        models.Category(name="服饰鞋包", sort_order=4),
        models.Category(name="食品生鲜", sort_order=5),
        models.Category(name="文创礼品", sort_order=6),
    ]
    db.add_all(categories)
    db.flush()
    cat = {c.name: c.id for c in categories}

    items = [
        ("AI-PRO-001", "星曜 Pro 降噪蓝牙耳机", "48dB 自适应降噪 · 40h 续航", "数码电子", 0, 89900, 109900, 320, 486, "active", True, ["降噪", "爆款", "AI文案"], "self"),
        ("AI-PRO-002", "光屿 65W 氮化镓快充头", "三口同充 · 低温不烫手", "数码电子", 0, 14900, 19900, 860, 1240, "active", True, ["快充", "便携"], "self"),
        ("AI-PRO-003", "云感机械键盘 K8", "Gasket 结构 · 三模连接", "数码电子", 0, 45900, 59900, 215, 302, "active", False, ["键盘", "办公"], "taobao"),
        ("AI-HOME-001", "晨曦智能氛围灯", "16M 色 · AI 场景联动", "智能家居", 1, 25900, 32900, 540, 715, "active", True, ["智能家居", "氛围灯"], "self"),
        ("AI-HOME-002", "净息桌面空气净化器", "HEPA13 · 静音 22dB", "智能家居", 1, 69900, 89900, 130, 188, "active", False, ["净化器", "健康"], "douyin"),
        ("AI-HOME-003", "轻语智能音箱 Mini", "离线语音 · 多房间互联", "智能家居", 1, 32900, 39900, 280, 366, "active", True, ["语音助手", "AI硬件"], "self"),
        ("AI-BEAU-001", "植萃修护精华液 30ml", "敏感肌友好 · 28 天焕亮", "美妆个护", 2, 26800, 35800, 410, 592, "active", True, ["精华", "护肤"], "tmall"),
        ("AI-BEAU-002", "柔雾持妆气垫 SPF30", "12h 不脱妆 · 轻薄服帖", "美妆个护", 2, 18900, 23900, 620, 834, "active", False, ["底妆", "防晒"], "douyin"),
        ("AI-FASH-001", "通勤轻廓形风衣", "防泼水面料 · 立体剪裁", "服饰鞋包", 3, 59900, 79900, 175, 241, "active", True, ["通勤", "秋装"], "self"),
        ("AI-FASH-002", "云朵托特包", "大容量 · 轻量环保皮", "服饰鞋包", 3, 29900, 39900, 240, 318, "active", False, ["女包", "百搭"], "pdd"),
        ("AI-FOOD-001", "冷萃挂耳咖啡礼盒", "云南小粒 · 12 风味组合", "食品生鲜", 4, 12800, 16800, 980, 1520, "active", True, ["咖啡", "礼盒"], "self"),
        ("AI-FOOD-002", "低GI 全麦代餐饼干", "0 蔗糖 · 高膳食纤维", "食品生鲜", 4, 5900, 7900, 1250, 2043, "active", True, ["轻食", "代餐"], "douyin"),
    ]
    products = []
    for sku, title, subtitle, cname, sidx, price, orig, stock, sales, status, ai_gen, tags, channel in items:
        products.append(models.Product(
            store_id=stores[sidx % len(stores)].id,
            category_id=cat[cname],
            sku=sku, title=title, subtitle=subtitle,
            description=f"{title}——{subtitle}。由平台严格选品，支持多平台库存同步与 AI 自动化运营。",
            price_cents=price, original_price_cents=orig, stock=stock, sales=sales,
            status=status, cover_url=f"/api/ai/cover/{sku}.svg",
            ai_generated=ai_gen, tags=json.dumps(tags, ensure_ascii=False), channel=channel,
        ))
    db.add_all(products)
    db.flush()

    rng = random.Random(20261226)
    channels = ["self", "taobao", "tmall", "douyin", "pdd"]
    order_statuses = ["completed"] * 5 + ["paid"] * 2 + ["shipped"] * 2 + ["pending"]
    now = datetime.utcnow()
    orders = []
    for i in range(48):
        days_ago = rng.randint(0, 29)
        created = now - timedelta(days=days_ago, hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
        prod = rng.choice(products)
        qty = rng.randint(1, 3)
        status = rng.choice(order_statuses) if days_ago > 2 else rng.choice(["pending", "paid", "shipped", "completed"])
        channel = rng.choices(channels, weights=[4, 3, 2, 3, 1])[0]
        order = models.Order(
            order_no=f"EC{created.strftime('%Y%m%d')}{1000 + i}",
            user_id=rng.choice([u.id for u in users]),
            store_id=prod.store_id,
            total_cents=prod.price_cents * qty,
            status=status, channel=channel,
            receiver_name=rng.choice(["张伟", "李娜", "王芳", "刘洋", "陈静"]),
            receiver_phone=f"138****{rng.randint(1000, 9999)}",
            receiver_address="上海市浦东新区张江路 100 号",
            created_at=created,
            paid_at=created + timedelta(minutes=12) if status != "pending" else None,
        )
        order.items.append(models.OrderItem(
            product_id=prod.id, product_title=prod.title, sku=prod.sku,
            price_cents=prod.price_cents, quantity=qty,
        ))
        orders.append(order)
    db.add_all(orders)

    accounts = [
        models.ChannelAccount(platform="taobao", name="淘宝开放平台-智选数码", app_key="sandbox_taobao_key", app_secret_masked="****5678", status="active", last_sync_at=now - timedelta(minutes=18)),
        models.ChannelAccount(platform="tmall", name="天猫商家中心-品牌旗舰", app_key="sandbox_tmall_key", app_secret_masked="****9012", status="active", last_sync_at=now - timedelta(minutes=42)),
        models.ChannelAccount(platform="douyin", name="抖音小店-内容电商", app_key="sandbox_douyin_key", app_secret_masked="****3456", status="active", last_sync_at=now - timedelta(minutes=9)),
        models.ChannelAccount(platform="pdd", name="拼多多商家后台", app_key="", app_secret_masked="", status="pending", last_sync_at=None),
    ]
    db.add_all(accounts)
    db.flush()

    db.add_all([
        models.SyncLog(channel_account_id=accounts[0].id, platform="taobao", direction="pull", status="success", items_count=12, message="沙箱同步完成，更新商品 3 条", started_at=now - timedelta(minutes=20), finished_at=now - timedelta(minutes=18)),
        models.SyncLog(channel_account_id=accounts[2].id, platform="douyin", direction="pull", status="success", items_count=8, message="订单与库存同步成功", started_at=now - timedelta(minutes=11), finished_at=now - timedelta(minutes=9)),
        models.SyncLog(channel_account_id=accounts[1].id, platform="tmall", direction="push", status="success", items_count=5, message="推送商品与价格成功", started_at=now - timedelta(minutes=44), finished_at=now - timedelta(minutes=42)),
    ])
    db.add_all([
        models.AITask(task_type="copywriting", status="success", provider="demo",
                      input_json=json.dumps({"keywords": "降噪耳机"}, ensure_ascii=False),
                      output_json=json.dumps({"title": "星曜 Pro 降噪蓝牙耳机"}, ensure_ascii=False),
                      duration_ms=420, created_by=users[0].id),
        models.AITask(task_type="workflow", status="success", provider="demo",
                      input_json=json.dumps({"product": "冷萃挂耳咖啡礼盒"}, ensure_ascii=False),
                      output_json=json.dumps({"steps": 4}, ensure_ascii=False),
                      duration_ms=1860, created_by=users[1].id),
    ])
    db.add_all([
        models.BackgroundJob(job_type="channel_sync", status="success", progress=100,
                             payload=json.dumps({"platform": "douyin"}, ensure_ascii=False),
                             result=json.dumps({"synced": 8}, ensure_ascii=False)),
    ])
    db.commit()
