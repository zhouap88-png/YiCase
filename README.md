# TestFlow

> 把 SOW 文档变成可执行、可追溯的测试用例;再顺着接口契约,产出能直接拿走跑的自动化脚本。

![status](https://img.shields.io/badge/status-demoable%20%C2%B7%20productionizing-yellow.svg) ![license](https://img.shields.io/badge/license-Apache%202.0-blue.svg)

TestFlow 是一个 AI 驱动的测试资产平台。它解决两件事:

1. **需求侧(已上线)** — 上传 SOW,AI 自动拆成需求点 → 测试点 → 测试用例,人只做确认与评审。
2. **接口侧(已上线)** — 导入 Swagger/OpenAPI,自动匹配需求点,生成场景清单 IR,渲染成 **pytest / Postman / Java** 三种自动化脚本打包导出。

---

## 核心流程

两条线最终在 **「需求点」** 这个节点合流 —— 需求点描述"业务要什么",接口描述"实现暴露了什么",二者一匹配就能生成可执行的脚本。

```
需求侧
  SOW 文档 ─[AI]→ 需求点 ─[AI]→ 测试点 ─[AI]→ 测试用例 ─[AI]→ 用例优化 ──→ 评审/导出

接口侧
  Swagger ─[程序解析]→ 端点清单 ─[程序匹配]→ 挂到需求点
                                              │
       ┌─ 程序:契约层场景(必填 / 边界 / 类型 / 错误码覆盖)
       └─ AI :业务层场景(业务断言 / 跨接口流程),复用已有测试点做种子
                                              ▼
                                  场景清单(语言无关的中间表示 IR)
                                              │
                         [程序模板] ───────────┼──→ pytest + httpx
                                              ├──→ Postman 集合(+ Newman)
                                              └──→ Java + RestAssured
                                              ▼
                         打包导出(zip:脚本 + 配置模板 + README + 测试数据)
                         客户在自己的 CI / 内网环境运行,执行不经过本平台
```

四个 AI 阶段全部接入:**需求拆分 → 测试点生成 → 用例设计 → 用例优化**。

---

## 领域模型

```
Project ─┬─ Module ─── RequirementPoint ─┬─ TestPoint ─── TestCase ─── TestCaseExecution
         │                               │                                      ▲
         └─ RequirementFile(SOW 原文)    ├─ EndpointMatch ── ApiEndpoint         │
                                              ▲                          评审/执行记录
                                    InterfaceSpec(Swagger 原文)
                                         └─ AutomationScenario(IR 场景)
```

---

## AI 的边界(为什么不全靠大模型)

设计原则:**能从 Swagger / HTTP 语义 / 固定规则推导的,一律程序做;只藏在自然语言业务描述里、需要"理解意思"的,才上 AI。**

| 环节 | 谁来做 |
|---|---|
| 解析 Swagger → 端点清单 | 纯程序 |
| 端点 ↔ 需求点 匹配 | 纯程序(tag/动词/关键词规则) |
| 契约层场景(必填 / 边界 / 类型 / 错误码) | 纯程序(从 schema 规则推导,零 token) |
| 业务层场景(业务断言 / 跨接口流程) | AI |
| 渲染成 pytest / Postman / Java | 纯程序(模板,同一份 IR 渲三种) |

好处:契约层全程序 → **即使 LLM 全挂也能产出一套契约测试**;程序匹配可解释;AI 只调用一次(出 IR),三种语言不翻倍 token。

---

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI · SQLModel · instructor · PostgreSQL 16 · Redis 7 |
| 前端 | Vue 3 · Tailwind · Vite |
| AI | OpenAI 兼容协议(GPT / Claude / DeepSeek / Qwen / MiniMax / 小米 MiMo 任选),DB 配置多厂商 + `.env` 兜底 |
| 部署 | Docker Compose · 5 service(postgres / redis / backend / worker / frontend) |

---

## 路线图

**已完成**
- [x] 后端骨架:auth(JWT)、projects、test-cases、executions、files、generation、ai-config
- [x] AI 流水线(4/4 智能体):SOW 上传 → 需求拆分 → 测试点 → 用例设计 → **用例优化**
- [x] AI 配置中心:厂商预设 + 多厂商模型库 + 任务映射 + 可编辑提示词 + 测试配置
- [x] 通用 Job 队列:Postgres + Redis + worker 容器,异步生成/取消/历史/进度轮询/重启对账
- [x] 用例导出:CSV / Excel(含完整步骤/前置条件/预期结果)
- [x] 用例评审:批量通过/打回 + 评审意见
- [x] 接口自动化 M1:Swagger/OpenAPI 上传 + 端点解析(Swagger 2.0 + OpenAPI 3.0)
- [x] 接口自动化 M2:端点 ↔ 需求点自动匹配(纯程序规则,132+ 匹配)
- [x] 接口自动化 M3:场景清单 IR(契约层 79 + 业务层 45 = 124 场景)
- [x] 接口自动化 M4:三语言渲染器(pytest+httpx / Postman / Java+RestAssured)+ ZIP 导出
- [x] 前端:Login / Dashboard / SOW 上传向导 / 用例工作台 / AI 设置 / 接口自动化工作区

**进行中 / 下一步**
- [ ] **Alembic 数据库迁移** — `create_all` 不能改已有表,客户升级必须靠迁移脚本
- [ ] **部署文档** — README 加私有化部署一节(环境变量清单、docker compose 步骤)
- [ ] **按项目隔离 LLM 配置** — 多团队共用时不同项目用不同模型/key
- [ ] 后端回归测试、RBAC 角色、Documents 列表

---

## 快速开始

```bash
docker compose up -d                       # postgres / redis / backend / worker / frontend
docker compose exec backend python seed_demo.py   # 可选:灌入演示数据
```

- 前端:`http://localhost:4280`   后端:`http://localhost:9087`(健康检查 `/health`)
- 演示账号:`alice`(或经 `POST /api/auth/register` 自助注册;登录为 form-encoded)
- 代码烘焙进镜像、**无热更新**:改完后 `docker compose build backend frontend worker && docker compose up -d backend frontend worker`

---

## 私有化部署

### 环境变量

在项目根目录创建 `.env` 文件:

```bash
# 数据库
POSTGRES_PASSWORD=your-secure-password
DATABASE_URL=postgresql+psycopg2://testflow:your-secure-password@postgres:5432/testflow

# Redis
REDIS_URL=redis://redis:6379/0

# 应用密钥(用于 JWT 签名,务必更换)
SECRET_KEY=your-random-secret-key

# LLM 接入(通过 one-api / 直连均可,OpenAI 兼容协议)
OPENAI_API_KEY=sk-your-api-key
OPENAI_BASE_URL=http://your-llm-gateway:port/v1
DEFAULT_MODEL=your-model-name
```

### 部署步骤

```bash
# 1. 克隆代码
git clone <repo-url> && cd testflow

# 2. 配置环境变量
cp .env.example .env   # 或手动创建
vim .env

# 3. 启动
docker compose up -d --build

# 4. 检查健康
curl http://localhost:9087/health   # → {"status":"ok"}

# 5. (可选)灌入演示数据
docker compose exec backend python seed_demo.py
```

### 升级

```bash
git pull
docker compose build backend frontend worker
docker compose up -d backend frontend worker
# 数据库迁移由后端启动时自动执行(alembic upgrade head)
```

### 反向代理(生产环境)

Nginx 配置示例:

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
        proxy_read_timeout 600s;  # AI 生成可能耗时
    }
}
```

### 常见问题

| 问题 | 解决 |
|---|---|
| AI 生成全部失败 | 检查 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY` 是否正确;测试:登录后在 AI 设置页点「测试配置」 |
| 升级后报列不存在 | 确认后端启动日志里有 `alembic upgrade head` 输出;如有问题,手动执行 `docker compose exec backend python -m alembic upgrade head` |
| 文件上传失败 | 检查 `backend/uploads/` 目录权限;Docker volume 挂载正确 |
| 前端 502 | 后端容器重建后 nginx 缓存了旧 IP:`docker compose restart frontend` |

---

## 协议

Apache 2.0

Apache 2.0
