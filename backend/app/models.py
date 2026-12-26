"""ORM 数据模型（兼容 MySQL 8 与 SQLite，字段与 sql/schema.sql 保持一致）。"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def json_default(value):
    return json.dumps(value, ensure_ascii=False) if value is not None else None


def json_loads(value, default=None):
    if not value:
        return default if default is not None else []
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default if default is not None else []


class Base(DeclarativeBase):
    pass


class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(40), nullable=False, unique=True)
    name = Column(String(60), nullable=False)
    description = Column(String(255), default="")
    permissions = Column(Text, nullable=False, default="[]")  # JSON 数组
    created_at = Column(DateTime, default=utcnow, nullable=False)

    users = relationship("User", back_populates="role")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "permissions": json_loads(self.permissions),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_users_status_role", "status", "role_id"),
    )
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False, unique=True)
    email = Column(String(128), unique=True)
    phone = Column(String(32), unique=True)
    password_hash = Column(String(255), nullable=False)
    nickname = Column(String(64), default="")
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False, default=2)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=True)
    status = Column(String(20), nullable=False, default="active")  # active / disabled
    created_at = Column(DateTime, default=utcnow, nullable=False)
    last_login_at = Column(DateTime, nullable=True)

    role = relationship("Role", back_populates="users")

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "phone": self.phone,
            "nickname": self.nickname,
            "role_id": self.role_id,
            "role": self.role.code if self.role else None,
            "role_name": self.role.name if self.role else None,
            "permissions": json_loads(self.role.permissions) if self.role else [],
            "store_id": self.store_id,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class Store(Base):
    __tablename__ = "stores"
    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(40), nullable=False, unique=True)
    name = Column(String(100), nullable=False)
    description = Column(String(500), default="")
    logo_url = Column(String(500), default="")
    owner_id = Column(Integer, nullable=True)
    status = Column(String(20), nullable=False, default="active")  # active / frozen
    created_at = Column(DateTime, default=utcnow, nullable=False)

    products = relationship("Product", back_populates="store")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "logo_url": self.logo_url,
            "owner_id": self.owner_id,
            "status": self.status,
            "product_count": len(self.products) if self.products else 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False, unique=True)
    parent_id = Column(Integer, default=0)
    sort_order = Column(Integer, default=0)
    status = Column(String(20), default="active")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "parent_id": self.parent_id,
            "sort_order": self.sort_order,
            "status": self.status,
        }


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("idx_products_store_status", "store_id", "status"),
        Index("idx_products_category", "category_id"),
        Index("idx_products_sales", "sales"),
        UniqueConstraint("store_id", "sku", name="uk_store_sku"),
    )
    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    sku = Column(String(64), nullable=False)
    title = Column(String(200), nullable=False)
    subtitle = Column(String(300), default="")
    description = Column(Text, default="")
    price_cents = Column(Integer, nullable=False, default=0)
    original_price_cents = Column(Integer, default=0)
    stock = Column(Integer, nullable=False, default=0)
    sales = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="active")  # draft / active / off
    cover_url = Column(String(500), default="")
    ai_generated = Column(Boolean, default=False)
    tags = Column(Text, default="[]")
    external_id = Column(String(128), nullable=True)
    channel = Column(String(32), default="self")  # self / taobao / tmall / douyin / pdd
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    store = relationship("Store", back_populates="products")

    def to_dict(self):
        return {
            "id": self.id,
            "store_id": self.store_id,
            "store_name": self.store.name if self.store else None,
            "category_id": self.category_id,
            "sku": self.sku,
            "title": self.title,
            "subtitle": self.subtitle,
            "description": self.description,
            "price": round(self.price_cents / 100, 2),
            "original_price": round(self.original_price_cents / 100, 2),
            "stock": self.stock,
            "sales": self.sales,
            "status": self.status,
            "cover_url": self.cover_url,
            "ai_generated": bool(self.ai_generated),
            "tags": json_loads(self.tags),
            "external_id": self.external_id,
            "channel": self.channel,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        Index("idx_orders_status_created", "status", "created_at"),
        Index("idx_orders_store", "store_id"),
    )
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(40), nullable=False, unique=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    total_cents = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="pending")  # pending/paid/shipped/completed/cancelled
    channel = Column(String(32), default="self")
    receiver_name = Column(String(64), default="")
    receiver_phone = Column(String(32), default="")
    receiver_address = Column(String(255), default="")
    remark = Column(String(500), default="")
    created_at = Column(DateTime, default=utcnow, nullable=False)
    paid_at = Column(DateTime, nullable=True)

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "order_no": self.order_no,
            "user_id": self.user_id,
            "store_id": self.store_id,
            "total": round(self.total_cents / 100, 2),
            "status": self.status,
            "channel": self.channel,
            "receiver_name": self.receiver_name,
            "receiver_phone": self.receiver_phone,
            "receiver_address": self.receiver_address,
            "remark": self.remark,
            "items": [item.to_dict() for item in self.items],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
        }


class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_title = Column(String(200), nullable=False)
    sku = Column(String(64), nullable=False)
    price_cents = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    order = relationship("Order", back_populates="items")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_title": self.product_title,
            "sku": self.sku,
            "price": round(self.price_cents / 100, 2),
            "quantity": self.quantity,
        }


class ChannelAccount(Base):
    __tablename__ = "channel_accounts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(32), nullable=False)  # taobao / tmall / douyin / pdd
    name = Column(String(100), nullable=False)
    app_key = Column(String(128), default="")
    app_secret_masked = Column(String(64), default="")
    access_token_masked = Column(String(64), default="")
    status = Column(String(20), default="active")
    last_sync_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "platform": self.platform,
            "name": self.name,
            "app_key": self.app_key,
            "app_secret_masked": self.app_secret_masked,
            "access_token_masked": self.access_token_masked,
            "status": self.status,
            "last_sync_at": self.last_sync_at.isoformat() if self.last_sync_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SyncLog(Base):
    __tablename__ = "sync_logs"
    __table_args__ = (Index("idx_sync_logs_started", "started_at"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_account_id = Column(Integer, nullable=True)
    platform = Column(String(32), nullable=False)
    direction = Column(String(20), nullable=False)  # pull / push
    status = Column(String(20), nullable=False)  # success / failed / running
    items_count = Column(Integer, default=0)
    message = Column(String(500), default="")
    started_at = Column(DateTime, default=utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "channel_account_id": self.channel_account_id,
            "platform": self.platform,
            "direction": self.direction,
            "status": self.status,
            "items_count": self.items_count,
            "message": self.message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }


class AITask(Base):
    __tablename__ = "ai_tasks"
    __table_args__ = (Index("idx_ai_tasks_created", "created_at"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_type = Column(String(40), nullable=False)  # copywriting / image / analyze / workflow
    status = Column(String(20), nullable=False, default="success")
    provider = Column(String(40), default="demo")
    input_json = Column(Text, default="{}")
    output_json = Column(Text, default="{}")
    error = Column(String(500), default="")
    created_by = Column(Integer, nullable=True)
    duration_ms = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "task_type": self.task_type,
            "status": self.status,
            "provider": self.provider,
            "input": json_loads(self.input_json, {}),
            "output": json_loads(self.output_json, {}),
            "error": self.error,
            "created_by": self.created_by,
            "duration_ms": self.duration_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class BackgroundJob(Base):
    __tablename__ = "background_jobs"
    __table_args__ = (Index("idx_jobs_status_created", "status", "created_at"),)
    id = Column(Integer, primary_key=True, autoincrement=True)
    job_type = Column(String(40), nullable=False)
    status = Column(String(20), nullable=False, default="queued")  # queued/running/success/failed
    progress = Column(Integer, default=0)
    payload = Column(Text, default="{}")
    result = Column(Text, default="{}")
    error = Column(String(500), default="")
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "job_type": self.job_type,
            "status": self.status,
            "progress": self.progress,
            "payload": json_loads(self.payload, {}),
            "result": json_loads(self.result, {}),
            "error": self.error,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
