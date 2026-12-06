# Phase 2B 提交复查与整改记录

- 日期：2026-12-06
- 评审基线：`81f79b8`（Phase 2B 合并提交，相对第一父提交 `1eaf595`）
- 基线验证：`.venv/bin/ruff check .` 通过；`.venv/bin/pytest` 为 167 passed、1 条既有 Starlette 弃用提示。
- 复查范围：套件服务及三端入口、缺陷与知识库页面、助手工具调用、Apifox 同步、打包资源和交付声明。

> <span style="color:#b91c1c">验收边界：原报告宣称 Phase 2 全部完成，但 `.qa/` 文件同步、完整缺陷归因和套件运行历史持久化仍有缺口。各项整改及剩余范围以本记录为准。</span>

## 1. 套件编排

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P1 | Web `POST /suites/{id}/run`，Worker 尚未结束当前步骤 | `async` 路由直接执行同步轮询及 `time.sleep`，其他请求被阻塞 | 轮询交给线程池，原有 Worker 队列继续执行；并发静态资源请求测试覆盖 |
| P1 | 无 Worker，步骤超时；该步骤 `stop_on_fail=false` | 当前 run 留在 queued，下一步仍入队；稍后启动 Worker 会执行已报告失败的操作 | 超时取消当前 run 并停止套件；验证 Worker 后启时没有遗留任务可领取 |
| P2 | 只更新套件环境，test → staging，已有 Recipe 仅允许 test | 保存成功，运行到 Recipe 时才失败 | 更新环境时重新校验全部原有步骤，失败时保留旧配置 |
| P2 | pytest 步骤 `params={"markers":["write"]}` | 创建成功，执行时静默把列表转为字符串；前置造数可能已执行 | 创建和执行前校验 pytest 参数及适配器环境限制 |
| P2 | 当前项目 cookie 与套件所属项目不同，打开套件详情 | 环境选项取自 cookie 指向项目 | 环境与项目上下文取自套件所属项目 |

复现与回归：

```bash
.venv/bin/pytest tests/test_phase2b_suites.py -q
.venv/bin/ruff check .
.venv/bin/pytest
```

新增的 4 个状态与参数回归在修复前全部失败；最终门禁结果见本记录末尾。
