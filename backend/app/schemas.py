"""RESTful API 入参校验模型。"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    email: str | None = None
    phone: str | None = None
    nickname: str = ""
    role_id: int = 2
    store_id: int | None = None


class UserUpdate(BaseModel):
    email: str | None = None
    phone: str | None = None
    nickname: str | None = None
    role_id: int | None = None
    store_id: int | None = None
    status: Literal["active", "disabled"] | None = None
    password: str | None = None


class RoleCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=1, max_length=60)
    description: str = ""
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    permissions: list[str] | None = None


class StoreCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=1, max_length=100)
    description: str = ""
    logo_url: str = ""


class StoreUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    logo_url: str | None = None
    status: Literal["active", "frozen"] | None = None


class ProductCreate(BaseModel):
    store_id: int
    category_id: int | None = None
    sku: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    subtitle: str = ""
    description: str = ""
    price: float = Field(ge=0)
    original_price: float | None = None
    stock: int = Field(ge=0, default=0)
    status: Literal["draft", "active", "off"] = "active"
    cover_url: str = ""
    ai_generated: bool = False
    tags: list[str] = Field(default_factory=list)
    channel: str = "self"


class ProductUpdate(BaseModel):
    title: str | None = None
    subtitle: str | None = None
    description: str | None = None
    price: float | None = None
    original_price: float | None = None
    stock: int | None = None
    status: Literal["draft", "active", "off"] | None = None
    cover_url: str | None = None
    category_id: int | None = None
    tags: list[str] | None = None


class OrderCreate(BaseModel):
    store_id: int | None = None
    items: list[dict] = Field(min_length=1)
    channel: str = "self"
    receiver_name: str = "默认收货人"
    receiver_phone: str = ""
    receiver_address: str = ""
    remark: str = ""


class OrderStatusUpdate(BaseModel):
    status: Literal["pending", "paid", "shipped", "completed", "cancelled"]


class CopywritingRequest(BaseModel):
    keywords: str = Field(min_length=1, max_length=120)
    style: str = "专业"
    audience: str = "都市年轻消费者"
    category: str = "精选好物"


class ImageRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=500)
    style: str = "商业摄影"
    seed: str | None = None


class AnalyzeRequest(BaseModel):
    description: str = ""
    image_url: str = ""


class WorkflowRequest(BaseModel):
    keywords: str = Field(min_length=1, max_length=120)
    style: str = "专业"
    audience: str = "都市年轻消费者"
    category: str = "精选好物"
    price: float | None = None
    stock: int = 100
    store_id: int | None = None
    publish: bool = True
    auto_sync: bool = False
    channel: str = "taobao"


class SyncRequest(BaseModel):
    platform: Literal["taobao", "tmall", "douyin", "pdd"]
    direction: Literal["pull", "push"] = "pull"
    async_mode: bool = False
    limit: int = Field(default=5, ge=1, le=20)
