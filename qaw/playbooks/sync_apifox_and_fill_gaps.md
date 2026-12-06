# Playbook：同步 Apifox 并补齐覆盖缺口（sync_apifox_and_fill_gaps）

> 目标：把 Apifox／OpenAPI 的最新接口快照同步进工作台，输出同步 Diff 与覆盖率缺口清单，
> 再按缺口逐个起草用例。同步本身只做增量 Diff，不清空重插。

## 适用场景

- 接口文档发布新版本后，需要知道新增／变更／删除了哪些接口。
- 覆盖率评审前，需要一份“哪些接口还没有用例”的缺口清单。

## Input Schema

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| project_id | string | 是 | 项目 ID（projects.id） |
| source_type | string | 否 | 快照来源：`apifox` 或 `openapi_file`，默认 `apifox` |
| version_label | string | 是 | 本次快照版本标签，如 `v1.2.0`，用于增量 Diff 对照 |
| file_path | string | 否 | `openapi_file` 来源时的本地文件路径；Apifox 来源时留空走在线拉取 |
| operator | string | 否 | 操作人，默认 `local` |

## Output Schema

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| snapshot_id | string | 本次快照 ID（api_snapshots.id） |
| endpoint_count | integer | 本次快照接口总数 |
| diff | object | 同步 Diff：`added`／`changed`／`removed` 三组接口清单（方法 + 路径 + 摘要） |
| coverage_gaps | object[] | 覆盖率缺口清单，每条含 `endpoint_id`、`method`、`path`、`change_status`、`reason`（如“无关联用例”／“仅有旧版用例”） |
| suggested_drafts | object[] | 建议起草的用例清单，每条含 `endpoint_id` 与建议标题，可直接转 `create_case_from_endpoint` |
| diff_summary | object | Diff 汇总：新增／变更／删除的数量统计 |

## 步骤

1. 拉取或读取接口文档，生成快照（`snapshot_id`、`version_label`、接口总数、内容哈希）。
2. 与上一版本快照做增量 Diff：只输出 added／changed／removed，不清空重插已有接口记录。
3. 对照用例语义索引（`linked_endpoints`），逐接口判定覆盖状态，输出缺口清单；
   变更接口即使有用例也列入缺口，标注“仅有旧版用例，需复核”。
4. 缺口按“新增接口 → 变更接口 → 长期无用例接口”排序，逐条走
   `create_case_from_endpoint` 起草用例草案。
5. 同步结论写入知识库（`contract_change` 主题）：版本号、变更接口数、影响到的用例。

## 红线

- 同步按快照版本增量 Diff，禁清空重插；删除接口只标记 `removed`，不删历史用例关联。
- 缺口清单以接口快照与用例索引为准，不凭印象补数。
- 起草用例仍走草案状态机与 4 道门禁，门禁全绿 + 人工确认前不写仓库。

## 相关入口

- 服务：`qaw/core/apifox_service.py`（同步与 Diff）、`qaw/core/catalog_service.py`（用例索引）
- Web：`/endpoints`（接口契约与覆盖）、`/cases`（用例语义树）
- MCP：Apifox 同步相关工具（见 `qaw/interfaces/mcp/server.py`）
- 关联 Playbook：`create_case_from_endpoint.md`
