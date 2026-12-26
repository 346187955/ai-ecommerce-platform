"""核心 API 回归测试：认证、RBAC、商品/订单、AI、渠道同步与异步任务。"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# 使用独立临时 SQLite 数据库，避免污染演示数据
TMP_DIR = tempfile.mkdtemp(prefix="aiec_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(TMP_DIR) / 'test.db'}"
os.environ["ENABLE_SCHEDULER"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def admin_headers(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "Admin@123456"})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_login_failure(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert r.status_code == 401


def test_rbac_viewer_cannot_edit(client):
    r = client.post("/api/auth/login", json={"username": "viewer", "password": "View@123456"})
    headers = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert client.get("/api/products", headers=headers).status_code == 200
    assert client.post("/api/stores", headers=headers, json={"code": "X", "name": "X"}).status_code == 403


def test_dashboard(client, admin_headers):
    r = client.get("/api/analytics/overview", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["kpi"]["orders"] > 0
    assert len(r.json()["trend"]) == 30


def test_product_crud(client, admin_headers):
    stores = client.get("/api/stores", headers=admin_headers).json()["items"]
    body = {"store_id": stores[0]["id"], "sku": "TEST-SKU-001", "title": "测试商品", "price": 12.5, "stock": 10}
    r = client.post("/api/products", headers=admin_headers, json=body)
    assert r.status_code == 201
    pid = r.json()["id"]
    assert client.put(f"/api/products/{pid}", headers=admin_headers, json={"price": 15.0}).json()["price"] == 15.0
    assert client.delete(f"/api/products/{pid}", headers=admin_headers).status_code == 200


def test_order_creation_and_status_flow(client, admin_headers):
    prod = client.get("/api/products", headers=admin_headers).json()["items"][0]
    r = client.post("/api/orders", headers=admin_headers, json={"items": [{"product_id": prod["id"], "quantity": 1}]})
    assert r.status_code == 201
    oid = r.json()["id"]
    assert client.patch(f"/api/orders/{oid}/status", headers=admin_headers, json={"status": "shipped"}).status_code == 200
    assert client.patch(f"/api/orders/{oid}/status", headers=admin_headers, json={"status": "pending"}).status_code == 400


def test_ai_capabilities(client, admin_headers):
    c = client.post("/api/ai/copywriting", headers=admin_headers, json={"keywords": "智能台灯"})
    assert c.status_code == 200 and c.json()["title"]
    i = client.post("/api/ai/image", headers=admin_headers, json={"prompt": "智能台灯"})
    assert i.status_code == 200 and i.json()["image_url"].startswith("/api/ai/cover/")
    a = client.post("/api/ai/analyze", headers=admin_headers, json={"description": "蓝牙耳机"})
    assert a.status_code == 200 and a.json()["category"] == "数码电子"
    w = client.post("/api/ai/workflow", headers=admin_headers, json={"keywords": "便携风扇"})
    assert w.status_code == 200 and len(w.json()["steps"]) >= 3


def test_channel_sync_and_async_job(client, admin_headers):
    r = client.post("/api/channels/sync", headers=admin_headers, json={"platform": "taobao", "direction": "pull"})
    assert r.status_code == 200 and r.json()["result"]["items"] > 0
    j = client.post("/api/jobs/channel-sync", headers=admin_headers, json={"platform": "douyin", "direction": "pull"})
    assert j.status_code == 202 and j.json()["status"] in ("queued", "running", "success")


def test_user_and_role_management(client, admin_headers):
    r = client.post("/api/users", headers=admin_headers, json={"username": "tester", "password": "Test@123456", "role_id": 4})
    assert r.status_code == 201
    uid = r.json()["id"]
    assert client.put(f"/api/users/{uid}", headers=admin_headers, json={"status": "disabled"}).json()["status"] == "disabled"
    assert client.delete(f"/api/users/{uid}", headers=admin_headers).status_code == 200
