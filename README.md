# AI 电商平台（后端驱动全栈项目）

依据「后端开发工程师（电商方向）」岗位要求实现的完整可运行项目：FastAPI + SQLAlchemy + MySQL 8 / SQLite + Redis（自动降级）+ 异步任务与定时调度 + AI 大模型/生图/多模态/自动化工作流 + 淘宝/天猫/抖音/拼多多渠道适配 + RBAC + 数据看板 + 运营中台与商城前台。

## 在线演示

无需安装环境，直接打开：**https://ai-ecommerce-demo.app.workbuddy.host/?sharecode=GVIK44XPME**

使用 `admin / Admin@123456` 登录，即可体验数据看板、商品/订单/店铺管理、AI 工作台（文案/生图/一键上架）、多渠道同步与商城前台；登录页可一键切换 `operator`、`analyst`、`viewer` 账号验证 RBAC 权限差异。

![AI 电商平台项目简介](docs/project-intro.png)

## 快速启动（本地零配置）

```bash
cd ai-ecommerce
pip install -r requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

浏览器打开：
- 运营中台 / 商城前台：http://localhost:8000
- Swagger API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

首次启动自动建表并写入演示数据（3 家店铺、12 件商品、48 笔订单、4 个角色、4 个演示账号、4 个渠道账号）。

### 演示账号

| 账号 | 密码 | 角色 | 权限范围 |
|---|---|---|---|
| admin | Admin@123456 | 超级管理员 | 全部权限 |
| operator | Op@123456 | 运营专员 | 商品/订单/店铺/AI/渠道 |
| analyst | An@123456 | 数据分析师 | 看板/只读查询 |
| viewer | View@123456 | 访客 | 看板/商品只读 |

## Docker 一键部署（MySQL 8 + Redis + API）

```bash
cp .env.example .env
# 在 .env 中填写 JWT_SECRET、LLM_API_KEY 等
docker compose up -d --build
```

- API：http://localhost:8000
- MySQL 8：`ecommerce / ecommerce123@127.0.0.1:3306/ai_ecommerce`，启动时自动执行 `backend/sql/schema.sql`
- Redis：`127.0.0.1:6379`

## 岗位要求实现对照

| 岗位要求 | 项目实现 |
|---|---|
| 商品/店铺/用户/权限/数据分析核心模块 | `routers/products.py`、`stores.py`、`users.py`、`orders.py`、`analytics.py`；RBAC 权限矩阵 + JWT |
| AI 生图、大语言模型、多模态、AI 自动化工作流 | `ai/provider.py`（OpenAI 兼容协议 + 演示引擎）、`ai/workflow.py` 一键上架流水线；调用审计 `ai_tasks` |
| 第三方平台 API 对接、数据同步、流程自动化 | `channels/adapters.py` 统一适配契约 + HMAC-SHA256 签名 + 幂等同步与日志 |
| 数据库表结构、接口设计、性能优化 | `backend/sql/schema.sql`（MySQL 8 索引与外键）、SQLAlchemy ORM、Redis/内存缓存、分页与条件索引 |
| Redis、异步任务、消息队列、定时任务 | `cache.py`（Redis 优先自动降级）、`tasks.py`（线程池队列 + 定时渠道同步） |
| RESTful API、第三方接口对接 | 统一 `/api/*` 资源化接口，OpenAPI 文档，状态机校验与统一异常处理 |
| Linux / Git / Docker | `Dockerfile`、`docker-compose.yml`、`.env.example` |
| 独立需求分析至交付 | 完整模块划分、单元测试 `backend/tests/test_api.py`、端到端演示流程 |

## 目录结构

```
ai-ecommerce/
├── requirements.txt / .env.example / Dockerfile / docker-compose.yml
├── backend/
│   ├── sql/schema.sql          # MySQL 8 DDL（含索引、外键、注释）
│   ├── tests/test_api.py       # 9 项核心回归测试
│   └── app/
│       ├── config.py database.py models.py schemas.py security.py pwd.py cache.py tasks.py
│       ├── ai/                 # provider.py（LLM/生图/多模态）+ workflow.py
│       ├── channels/adapters.py# 淘宝/天猫/抖音/拼多多适配器
│       ├── routers/            # 认证、用户、店铺、商品、订单、分析、AI、渠道、任务
│       └── main.py             # FastAPI 入口与静态站点挂载
├── frontend/
│   └── index.html styles.css app.js   # 运营中台 + 商城前台（无构建依赖）
└── docs/
    └── project-intro.png              # 一页式项目简介图（可直接发给 HR）
```

## 接入真实 AI 与开放平台

复制 `.env.example` 为 `.env` 并填入：
- `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL`：接入任意 OpenAI 兼容大模型（如 OpenAI、DeepSeek、通义等）
- `IMAGE_API_KEY` / `IMAGE_BASE_URL` / `IMAGE_MODEL`：接入生图 API（如 `dall-e-3`）
- `TAOBAO_APP_KEY` / `TAOBAO_APP_SECRET`、`DOUYIN_APP_KEY` 等：切换为真实渠道请求签名模式

留空时自动进入演示模式（内置文案引擎 + SVG 主图 + 沙箱渠道数据），所有业务流程均可完整体验。

## 运行测试

```bash
cd ai-ecommerce/backend
python -m pytest tests/test_api.py -q
```
