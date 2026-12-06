# Playbook：失败用例归因（triage_failure）

> 目标：对一次失败的 pytest 用例做归因，输出归因分类、证据与建议动作，
> 沉淀结论到知识库。只读分析 + 可选入队重跑，不直接改目标仓库代码。

## 适用场景

- 执行台出现 failed / error 用例，需要判断是环境问题、真实缺陷还是不稳定用例。
- 缺陷详情页需要根因分析与回归清单时，先跑本卡再落盘。

## Input Schema

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| run_id | string | 是 | 失败所在的执行记录 ID（runs.id） |
| nodeid | string | 是 | 失败用例的 pytest nodeid，如 `tests/api/test_order.py::test_create` |
| project_id | string | 是 | 项目 ID（projects.id） |
| operator | string | 否 | 操作人，默认 `local` |

## Output Schema

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| category | string | 归因分类：`env_block`（环境阻塞）／`flaky`（不稳定用例）／`bug`（真实缺陷）／`spec_gap`（需求缺口） |
| evidence_md | string | 证据 Markdown：执行摘要、失败断言、脱敏后的 HTTP 轨迹、错误摘要 |
| root_cause | string | 根因分析（未确认时为空字符串，由人工补写） |
| regression_list | string[] | 回归清单：原失败用例与同文件关联用例 nodeid，原失败用例排首位，用于一键重跑 |
| suggested_action | string | 建议动作：`retry_env`（修环境后重跑）／`create_defect`（生成 Bug 草稿）／`mark_flaky`（记不稳定判定入知识库）／`confirm_spec`（找产品确认需求） |
| defect_id | string \| null | 已生成 Bug 草稿时的缺陷 ID，否则为空 |

## 步骤

1. 用 `run_id` + `nodeid` 取逐条结果（断言轨迹、HTTP 轨迹、错误摘要）。
2. 调归因分类：错误含超时／连接拒绝等环境信号 → `env_block`；
   断言失败且可稳定复现 → `bug`；偶发失败且知识库已有 `flaky_verdict` → `flaky`；
   预期与需求描述冲突 → `spec_gap`，找产品确认。
3. 证据必须脱敏：密钥、Token、Authorization 头一律打码后才落盘与展示。
4. 需要 Bug 草稿时，调 `defect_service.create_defect_from_run` 生成，
   详情页展示证据预览与 Markdown 报告导出链接（`/runs/{run_id}/report.md`）。
5. 结论写入知识库（`save_knowledge`）：`flaky` 记 `flaky_verdict`，
   环境问题记 `env_quirk`，重复出现的失败模式记 `defect_pattern`。

## 红线

- 只读分析：本卡不改目标仓库、不直接跑 pytest，只通过执行队列入队重跑。
- 证据脱敏是强制项，未脱敏的证据不得写入缺陷与知识库。
- 分类不是最终结论：`flaky` 须有复现记录或知识库依据支撑，不得仅凭一次失败断言。

## 相关入口

- 服务：`qaw/core/defect_service.py`（`create_defect_from_run`、`export_run_report_md`）
- 服务：`qaw/core/knowledge_service.py`（`query_knowledge`、`save_knowledge`）
- Web：`/defects`（列表／生成 Bug 草稿）、`/defects/{defect_id}`（详情／回归重跑）
- MCP：`create_defect_draft`、`query_knowledge`、`save_knowledge`
