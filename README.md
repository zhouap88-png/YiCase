# TestFlow

> 把 SOW 文档变成可执行、可追溯的测试用例。

![status](https://img.shields.io/badge/status-rebuilding-orange.svg) ![license](https://img.shields.io/badge/license-Apache%202.0-blue.svg)

---

## 当前状态

**重写中**。

`master` 分支保留旧代码作为参考,所有新工作在 `rebuild` 分支推进。预计 4-5 周完成首个可用版本。

旧版本(`master`)仍可通过 `docker-compose up` 启动,但已停止维护新功能。

---

## 流程

```
SOW 文档  ──►  章节 / 模块  ──►  需求点  ──►  测试点  ──►  测试用例  ──►  执行记录
                └─── AI 自动 ───┘     └────── AI 自动 ──────┘            └ 人工
```

四个 AI 阶段:**需求拆分 → 测试点生成 → 用例设计 → 用例优化**。
用户的工作集中在:**章节确认、用例评审、执行结果记录**。

---

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI · SQLModel · instructor · PostgreSQL 16 · Redis 7 |
| 前端 | Vue 3 · Tailwind · Vite |
| AI | OpenAI 兼容协议(GPT-4 / Claude / DeepSeek / Qwen 任选) |
| 部署 | Docker Compose · 4 service(postgres / redis / backend / frontend) |

---

## 为什么重写

旧版本(`master`)的几个根本问题让小修小补成本高于重写:

- **流程是反的**:必须先手动建模块才能上传文件。正确顺序是 SOW 进来 → AI 推断章节 → 用户确认即模块。
- **用例执行没有闭环**:`TestCaseExecution` 表已经设计但完全没接入 API,用例测了没测、结果如何全凭脑子。
- **数据模型双轨**:`module_id` 与 `file_id` 并存,旧迁移没收尾,新功能挂上去越来越痛。
- **测试覆盖几乎为零**:整个后端 service 层没有任何回归测试,AI 输出本就不稳定的场景下尤其危险。
- **单进程 + 内存任务管理**:容器重启即丢失所有进行中的批量生成任务。

重写只保留旧版本里真正"调出来"的资产:**AI 提示词**(`prompts.py`)。其他全部按新流程重新设计。

---

## 路线图

- [ ] **Week 1** — 后端骨架:数据库 schema、auth、projects、test-cases、executions API
- [ ] **Week 2** — AI 流水线:SOW 上传 → 章节解析 → 模块批量创建 → 全流程生成
- [ ] **Week 3** — 前端核心:用例工作台(项目级 + 过滤侧栏 + 抽屉详情)、SOW 上传 Wizard
- [ ] **Week 4** — 前端收尾:Dashboard、AI 配置合并页、系统设置

---

## 快速开始

待 Week 1 后端骨架完成后补充。届时一行命令启动:

```bash
docker-compose up -d
```

---

## 协议

Apache 2.0
