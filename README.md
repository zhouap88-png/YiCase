# TestFlow

**AI 驱动的测试资产平台 —— 从需求文档到可执行用例,从接口契约到自动化脚本。**

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Docker](https://img.shields.io/badge/docker-compose-blue?logo=docker)](docker-compose.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green?logo=fastapi)](https://fastapi.tiangolo.com)
[![Vue](https://img.shields.io/badge/Vue%203-3.5-brightgreen?logo=vuedotjs)](https://vuejs.org)

---

## 它做什么

**需求侧:** 上传 SOW / PRD 文档,AI 自动拆成 需求点 → 测试点 → 测试用例 → 用例优化,测试人员只需确认和评审。

**接口侧:** 导入 Swagger/OpenAPI,自动匹配需求点,生成测试场景,渲染成 **pytest / Postman / Java** 三种可执行脚本打包带走。

两条线在**需求点**合流:需求点描述"业务要什么",接口描述"实现暴露了什么",一匹配就能出脚本。

```
SOW 文档 ─[AI]→ 需求点 ─[AI]→ 测试点 ─[AI]→ 用例 ─[AI]→ 优化 ──→ 评审 / 导出(CSV/Excel/PDF)
                              ↕ 匹配
Swagger ─[程序]→ 端点 ─[规则]→ 需求点 ─[程序+AI]→ 场景 IR ─[模板]→ pytest / Postman / Java → ZIP
```

---

## 为什么不用其他工具

| | TestFlow | 传统测试平台 | 纯 AI 工具 |
|---|---|---|---|
| 需求→用例 | ✅ AI 自动拆,人只评审 | ❌ 手写 | ✅ 但无法规约束 |
| 接口→脚本 | ✅ 契约层零 token + AI 业务层 | ❌ 手写 | ❌ 每次重跑 |
| 语言 | ✅ 一份 IR 模板渲染三种 | ❌ 一种 | ❌ 绑定一种 |
| LLM 挂了 | ✅ 契约测试照样出 | ✅ 不依赖 | ❌ 完全不可用 |
| 部署 | ✅ Docker Compose 一键起 | 各种 | SaaS |

**核心设计原则:** 能从 schema/HTTP 语义推导的——程序做(零 token);只有藏在业务描述里的——才上 AI。契约层全程序保证 LLM 挂了也能出东西;AI 只调一次出 IR,三种语言不翻倍 token。

---

## 快速开始

```bash
git clone https://github.com/<your-org>/testflow.git && cd testflow
docker compose up -d
```

打开 **http://localhost:4280** → 点「一键体验」→ 自动登录进入工作台,直接看到已生成的测试用例。

或者手动登录:用户名 `alice` / 密码 `alice123`。

> 一键体验会自动创建演示用户 + 项目 + 灌入测试数据。`docker compose up -d` 就是全部。

---

## 功能

### 需求侧:用例生成

- **SOW 上传向导:** 支持 PDF / DOCX / MD / TXT,AI 自动识别章节和需求点
- **四阶段 AI 流水线:** 需求拆分 → 测试点生成 → 用例设计 → 用例优化(全部可配置模型和提示词)
- **异步 Job 队列:** 后台生成,进度实时轮询,刷新不丢,支持取消
- **用例工作台:** 多维过滤、详情抽屉、执行记录、批量操作
- **用例评审:** 批量通过/打回 + 评审意见
- **导出:** CSV / Excel(含完整步骤) / PDF

### 接口侧:自动化脚本

- **Swagger 解析:** 支持 Swagger 2.0 + OpenAPI 3.0 JSON/YAML
- **智能匹配:** 端点 ↔ 需求点自动匹配(tag/动词/关键词规则,可手动调整)
- **场景清单 IR:** 契约层(必填/边界/类型/错误码,纯程序) + 业务层(AI 生成业务断言/跨接口流程)
- **三语言渲染:** pytest+httpx / Postman 集合 / Java+RestAssured,同一份 IR 模板渲染
- **ZIP 导出:** 脚本 + 配置模板 + README,拿到就能跑

### AI 配置中心

- **多厂商支持:** OpenAI / DeepSeek / 通义 / 智谱 / Moonshot / MiniMax / 小米 MiMo — 厂商预设一键选
- **任务级映射:** 每个 AI 任务(需求拆分/测试点/用例/优化)独立配置模型和提示词
- **测试配置:** 一键验证当前配置是否能通

---

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | Python · FastAPI · SQLModel · instructor · PostgreSQL 16 · Redis 7 |
| 前端 | Vue 3 · TypeScript · Tailwind CSS · Vite |
| AI | OpenAI 兼容协议(GPT / Claude / DeepSeek / Qwen / MiniMax / 小米 MiMo),多厂商 DB 配置 |
| 部署 | Docker Compose · 5 容器(postgres / redis / backend / worker / frontend) |
| 数据库迁移 | Alembic(启动时自动 `upgrade head`) |

---

## 架构

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   Frontend   │────▶│   Backend    │────▶│   Worker     │
│  Vue 3 SPA   │     │  FastAPI     │     │  Job 消费者  │
│  :4280       │     │  :9087       │     │  (无端口)    │
└──────────────┘     └──────┬───────┘     └──────┬───────┘
                            │                     │
                     ┌──────┴───────┐      ┌──────┴───────┐
                     │  PostgreSQL  │      │    Redis     │
                     │  :5432       │      │  :6379       │
                     └──────────────┘      └──────────────┘
```

- **Backend:** API 层 + 鉴权 + 同步端点(向后兼容)
- **Worker:** 后台 Job 消费(生成/优化/场景),独立容器,复用 backend 镜像
- **Postgres:** 所有数据的持久化真相源
- **Redis:** Job 队列投递(LPUSH/BRPOP),重启不丢任务(对账机制)

---

## 配置

### 环境变量

在项目根目录创建 `.env`:

```bash
POSTGRES_PASSWORD=your-secure-password
DATABASE_URL=postgresql+psycopg2://testflow:your-secure-password@postgres:5432/testflow
REDIS_URL=redis://redis:6379/0
SECRET_KEY=your-random-secret-key        # JWT 签名密钥

# LLM 接入(OpenAI 兼容协议)
OPENAI_API_KEY=sk-your-api-key
OPENAI_BASE_URL=http://your-llm-gateway/v1
DEFAULT_MODEL=your-model-name
```

### AI 配置

启动后在 **http://localhost:4280/ai-settings** 配置:
1. 添加接入点(URL + Key)——厂商预设自动填 Base URL
2. 点「测试配置」验证连通
3. 在「任务映射」里为每个 AI 任务指定模型

支持按任务覆盖提示词。

---

## 升级

```bash
git pull
docker compose build backend frontend worker
docker compose up -d backend frontend worker
# 数据库迁移由后端启动时自动执行(alembic upgrade head)
```

---

## 反向代理(Nginx)

```nginx
server {
    listen 443 ssl;
    server_name testflow.example.com;
    ssl_certificate     /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://localhost:4280;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
    location /api/ {
        proxy_pass http://localhost:9087/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 600s;
    }
}
```

---

## 常见问题

| 问题 | 解决 |
|---|---|
| AI 生成全部失败 | 检查 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY`;在 AI 设置页点「测试配置」验证 |
| 升级后报列不存在 | `docker compose exec backend python -m alembic upgrade head` |
| 前端 502 | 后端容器重建后 nginx 缓存了旧 IP: `docker compose restart frontend` |
| 生成很慢 | 每个 LLM 调用 5-10 秒,大 SOW(10+ 模块)需要 10-30 分钟;异步执行不影响页面 |

---

## 贡献

欢迎 PR!请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

```bash
# 开发环境
docker compose up -d postgres redis   # 只起基础设施
cd backend && uvicorn app.main:app --reload --port 9000
cd frontend && npm run dev
```

## 联系方式

微信: **KingSSS7** — 欢迎交流、反馈 Bug、讨论需求。

---

## 协议

[Apache 2.0](LICENSE)
