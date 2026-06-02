# TestFlow

> 把 SOW 文档变成可执行、可追溯的测试用例;再顺着接口契约,产出能直接拿走跑的自动化脚本。

![status](https://img.shields.io/badge/status-demoable%20%C2%B7%20productionizing-yellow.svg) ![license](https://img.shields.io/badge/license-Apache%202.0-blue.svg)

TestFlow 是一个 AI 驱动的测试资产平台。它解决两件事:

1. **需求侧(已上线)** — 上传 SOW,AI 自动拆成需求点 → 测试点 → 测试用例,人只做确认与评审。
2. **接口侧(规划中)** — 导入 Swagger/OpenAPI,把接口与需求点匹配,产出 **pytest / Postman / Java** 三种自动化脚本,交付给客户在自己的环境(含内网)里运行。

---

## 核心流程

两条线最终在 **「需求点」** 这个节点合流 —— 需求点描述"业务要什么",接口描述"实现暴露了什么",二者一匹配就能生成可执行的脚本。

```
需求侧(已上线)
  SOW 文档 ─[AI]→ 需求点 ─[AI]→ 测试点 ─[AI]→ 测试用例 ──→ 执行记录(人工)

接口侧(规划中)
  Swagger ─[程序解析]→ 端点清单 ─[程序召回 + AI 精排 + 人确认]→ 挂到需求点
                                                         │
       ┌─ 程序:契约层场景(必填 / 边界 / 类型 / 枚举 / 响应 schema / 错误码)
       └─ AI :业务层场景(业务断言 / 跨接口流程),并复用该需求点下的测试点做种子
                                                         ▼
                                             场景清单(语言无关的中间表示 IR)
                                                         │
                                  [程序模板] ────────────┼──→ pytest + httpx
                                                         ├──→ Postman 集合(+ Newman)
                                                         └──→ Java + RestAssured
                                                         ▼
                              打包导出(zip:脚本 + 配置模板 + README + 测试数据)
                              客户在自己的 CI / 内网环境运行,执行不经过本平台
```

四个 AI 阶段:**需求拆分 → 测试点生成 → 用例设计 → 用例优化**(前三者已接入,优化阶段提示词就绪、流水线待接)。

---

## 领域模型

```
Project ─┬─ Module ─── RequirementPoint ─┬─ TestPoint ─── TestCase ─── TestCaseExecution
         │                               │
         └─ RequirementFile(SOW 原文)    └─(规划)ApiEndpoint ── AutomationScript
                                              ▲
                                    InterfaceSpec(Swagger 原文)
```

`TestCase.automation`(`manual` / `automated`)与 `TestCaseExecution`(含 `environment` / `build_version` / `duration_seconds`)在初版 schema 就已预留,自动化脚本与回归结果可直接挂入,无需改表骨架。

---

## AI 的边界(为什么不全靠大模型)

设计原则:**能从 Swagger / HTTP 语义 / 固定规则推导的,一律程序做;只藏在自然语言业务描述里、需要"理解意思"的,才上 AI。**

| 环节 | 谁来做 |
|---|---|
| 解析 Swagger → 端点清单 | 纯程序 |
| 端点 ↔ 需求点 匹配 | 程序召回排序 → AI 精排 → 人确认 |
| 契约层场景(必填 / 边界 / 类型 / 枚举 / 响应 schema) | 纯程序(从 schema 规则推导,零 token) |
| 业务层场景(业务断言 / 跨接口流程) | AI |
| 测试数据 | 程序造骨架 + AI 补语义 + 真实数据留占位 |
| 渲染成 pytest / Postman / Java | 纯程序(模板,同一份 IR 渲三种) |

好处:契约层全程序 → **即使 LLM 全挂也能产出一套契约测试**;程序匹配可解释("命中了哪个 tag / 动词");AI 只调用一次(出 IR),三种语言不翻倍 token。

---

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI · SQLModel · instructor · PostgreSQL 16 · Redis 7 |
| 前端 | Vue 3 · Tailwind · Vite |
| AI | OpenAI 兼容协议(GPT / Claude / DeepSeek / Qwen 任选),DB 配置多厂商 + `.env` 兜底 |
| 部署 | Docker Compose · 4 service(postgres / redis / backend / frontend) |

---

## 路线图

**已完成**
- [x] 后端骨架:auth(JWT)、projects、test-cases、executions、files、generation、ai-config
- [x] AI 流水线:SOW 上传 → 需求拆分 → 测试点 → 用例设计(3/4 智能体)
- [x] AI 配置中心:多厂商模型库 + 任务映射 + 可编辑提示词
- [x] 前端:Login / Dashboard / SOW 上传向导 / 用例工作台 / AI 设置
- [x] 演示数据种子脚本

**进行中 / 下一步**
- [ ] **P1 生成异步化** — 改造成通用后台 Job 队列(Redis)+ 进度轮询;同时也是接口侧脚本生成的运行时
- [ ] **接口自动化(新增 epic)** — Swagger 导入 → 匹配需求点 → 场景清单(IR)→ 三语言渲染 → 打包导出
- [ ] P2 收尾 — one-api 连通持久化、Workbench 设置可编辑、批量操作接线
- [ ] P3 — 用例优化阶段接线、后端回归测试、密钥加密落盘(Fernet)、Documents 列表

---

## 快速开始

```bash
docker compose up -d                       # postgres / redis / backend / frontend
docker compose exec backend python seed_demo.py   # 可选:灌入演示数据
```

- 前端:`http://localhost:4280`   后端:`http://localhost:9087`(健康检查 `/health`)
- 演示账号:`alice`(或经 `POST /api/auth/register` 自助注册;登录为 form-encoded)
- 代码烘焙进镜像、**无热更新**:改完后 `docker compose build backend frontend && docker compose up -d backend frontend`

---

## 协议

Apache 2.0
