# Playbook：从接口生成用例草案（create_case_from_endpoint）

> 目标：给定一个已同步的接口定义，生成一份 Spec-First 的 pytest 用例草案 spec，
> 走草案状态机（提交 → 确认 → 渲染 → 门禁 → 采纳），门禁全绿且人工批准前不写仓库。

## 适用场景

- Apifox / OpenAPI 同步后出现新增或变更接口，需要补用例覆盖。
- 覆盖率缺口清单里某个接口长期无用例，需要按模板快速起草。

## Input Schema

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| endpoint_id | string | 是 | 接口 ID（endpoints.id），须已在接口契约页可见 |
| project_id | string | 是 | 项目 ID（projects.id） |
| case_title | string | 否 | 用例标题，留空则按“接口方法 + 路径 + 预期”自动生成 |
| env | string | 否 | 试跑环境，默认项目第一个已声明环境；仅门禁通过后试跑时用 |
| operator | string | 否 | 操作人，默认 `local` |

## Output Schema

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| draft_id | string | 草案 ID（drafts.id），初始状态 `editing` |
| draft_type | string | 固定为 `pytest_case` |
| spec | object | 结构化草案：`target_file`、`function_name`、`title`、`action_call`（能力目录中的方法 + 参数）、`assertions`（表达式 + 提示） |
| target_file | string | 目标用例文件，如 `tests/api/test_order.py` |
| gate_report | object | 门禁报告：4 道机械门禁各自的通过情况与错误明细（渲染后才有） |
| diff_text | string | 渲染后的 Unified Diff 预览（采纳前必须人工核对） |

## 步骤

1. 按 `endpoint_id` 取接口定义：方法、路径、请求／响应 Schema、必填字段。
2. 查能力目录：优先复用已有封装（client／service 方法），禁止重复造轮子；
   无现成能力时先在草案里标注缺口，不要凭空编造调用。
3. 按请求 Schema 生成参数：必填字段全覆盖，边界值（空、超长、越界）各取一例；
   断言只写响应 Schema 能支撑的表达式，禁止断言文档之外的字段。
4. 提交草案（`draft_type=pytest_case`），在草案工作台确认 spec、渲染并跑 4 道门禁。
5. 门禁全绿后人工核对 Diff，勾选批准再采纳写入仓库；门禁失败回编辑态改 spec 重跑。

## 红线

- 门禁全绿 + 人工确认前，严禁写目标仓库正式目录；先在临时暂存区跑通并展示 Diff。
- 模板渲染用 `repr()` 序列化字符串／参数，禁裸拼；草案提交时校验 args 键名与断言表达式，
  拦截 `eval`／`exec`／`__import__`。
- 能力目录只索引公开具名函数／方法，跳过私有／魔法／局部函数。

## 相关入口

- 服务：`qaw/core/draft_service.py`（`submit_draft`、`render_and_check_draft`、`apply_draft`）
- 服务：`qaw/core/catalog_service.py`（能力目录查询）
- Web：`/endpoints/detail`、`/drafts`、`/drafts/{draft_id}`
- MCP：`submit_draft`、`render_and_check_draft`、`apply_draft`
