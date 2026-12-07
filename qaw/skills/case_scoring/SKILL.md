# Skill：用例打分（case_scoring）

> **版本：`case_scoring@1.0.0`（适用平台版本 0.1.0）**
>
> 修订记录：
>
> - `1.0.0`（2026-12-07）：首个版本化版本；`rubric.yaml` 与 `schema.json`
>   同步带版本；服务端校验 skill 版本；新增“知识库优先”强制步骤。
>
> 任务开始时在打分提交里声明所用版本（`skill_version`，如
> `case_scoring@1.0.0` 或 `1.0.0`）：缺省按当前版本处理并记录在落盘
> 结果里；明确传入不支持的版本时服务端返回中文错误，不静默按新版执行。
> 历史打分任务沿用提交时绑定的版本，skill 升级不改已落盘的打分结果。

> **一期工作台不提供内置 AI 打分，打分由外部 agent 执行。**
> 本 skill 是给外部 agent 的操作手册：工作台只提供“取打分上下文 +
> 提交打分结果”的入口（REST API 与 MCP 工具），不内置任何模型调用，
> 也不复用工作台内嵌的 /chat 助手做打分。

## 背景

通用工作台按需求文档确定性生成可执行测试用例（见第 2 步
`requirement_case_service.generate_cases`：每条规则至少 1 条正向用例，
边界信号额外生成 1 条边界用例，用例 id 稳定，如 `{slug}-r1-1`）。
生成用例的质量需要打分：逐条规则看覆盖、逐条用例看断言与边界、
整体看对应准确性与重复冗余。打分结果不写数据库，只落盘为需求文件夹
下的 `scores/` 文档（`<时间戳>.json` + 同名 `.md`），跟随项目仓库走 Git。

## 评分维度（rubric）

唯一口径在同目录的 `rubric.yaml`，服务层直接读它；下表是摘要，
分值以 `rubric.yaml` 为准。提交 payload 的机器可读 JSON Schema 见同目录
`schema.json`（与服务层 `case_scoring_service._validate_scores_payload`
同一份校验口径）。五项每项满分 20，总分 100：

| 维度 id | 维度 | 满分 | 看什么 |
| --- | --- | --- | --- |
| `rule_coverage` | 需求规则覆盖度 | 20 | 每条业务规则是否都有用例；无用例的规则即缺口 |
| `assertion_sufficiency` | 断言充分性 | 20 | 断言是否验证预期行为，而不只是“调用成功 / 返回非空” |
| `boundary_coverage` | 边界/异常覆盖 | 20 | 空值、非法值、不存在的资源、超限等边界/异常是否有用例 |
| `rule_mapping_accuracy` | 规则对应准确性 | 20 | 用例标题/步骤/关联接口是否真的对应它所标的那条规则 |
| `duplication` | 重复冗余度 | 20 | 用例间是否重复；重复越多分越低 |

扣分示例见 `rubric.yaml` 每个维度的 `deduction_examples`。打分时：
每项给 0–20 的整数分，五项之和必须等于总体分 `total_score`。

## 输入：打分上下文

先取同一份打分上下文（REST 与 MCP 返回同一份数据结构，任选其一）：

- 需求文档：`requirement`（`id` / 标题 / 状态 / `rules[]`，每条规则含
  `no` / `condition` / `expected` / `priority` / `linked_endpoints` /
  `case_hint` / `boundary`）
- 生成用例：`generated_cases[]`（`id` / `rule_no` / `kind` /
  `title` / `preconditions` / `steps` / `linked_endpoints` /
  `assertions[{expr, message}]` / `action_call{capability, args}` /
  `target_file` / `function_name`）
- 已有用例：`existing_cases[]`（`source`: `draft` / `case_item`、
  `id`、`case_id`、`title`、`rule_no`、`target_file`、`status`、
  `matched`、`match_reason`；关联不上的标 `matched: false`、
  `match_reason: unmatched`，不要当成生成用例的缺口）
- 覆盖关系：`coverage[]`（每条规则 → `generated_case_ids` +
  `existing_case_ids`）
- 评分维度：`rubric`（即 `rubric.yaml` 内容）

## 调用步骤（REST API，前缀 `/api/scoring`）

`project_id` 用查询参数传（如 `?project_id=xxx`）。

0. **先查知识库（强制，第 1 步之前做）**：
   `GET /api/agent/knowledge?project_id=xxx&q=<需求 topic 或关键词>`（或
   MCP `query_knowledge`），按需求 topic/关键词检索知识库；把检索到的
   业务规则、环境怪癖、术语条目作为上下文的一部分进入打分。
   **无相关知识条目时，要在打分缺口（`gaps`）里注明**（如“知识库中无
   R2 边界情形的相关条目，边界判定仅依据需求文档”）。
   知识库读入口对外部 agent 开放；执行中发现的新结论可经 MCP
   `save_knowledge` 写回，但须带来源。**需求文档写入口永久不对外部
   agent 开放**，与知识库写入口不要混淆：需求文档是测试 oracle，
   只能读不能改。
1. `GET /api/scoring/requirements/{slug}/doc?project_id=xxx` — 需求文档
2. `GET /api/scoring/requirements/{slug}/cases/generated?project_id=xxx` — 生成用例
3. `GET /api/scoring/requirements/{slug}/cases/existing?project_id=xxx` — 已有用例与覆盖关系
4. `GET /api/scoring/rubric` — 评分维度（含 `version`）
5. 按 rubric 打分，调 `POST /api/scoring/requirements/{slug}/scores?project_id=xxx`
   提交结果（请求体见下；可带 `skill_version` 声明所用版本，缺省为当前版本）
6. `GET /api/scoring/requirements/{slug}/scores?project_id=xxx` — 核对历史打分记录

## 调用步骤（MCP 工具）

工具名：`query_knowledge`（第 0 步先查知识库，强制）、`get_requirement_doc`、
`list_generated_cases`、`list_existing_cases`、`get_scoring_rubric`、
`submit_case_scores`、`list_score_reports`。参数均为 `project_id` + `slug`（`get_scoring_rubric`
除外，无参数；`submit_case_scores` 另加 `payload`，`payload` 内可带
`skill_version`）。返回包为
`{"ok": true, "data": ...}`，与 API 的 `data` 部分是同一份数据结构。

## 输出：提交打分结果的 JSON Schema

`POST /scores` 的请求体（即 MCP `submit_case_scores` 的 `payload` 参数）：

```json
{
  "skill_version": "case_scoring@1.0.0",
  "total_score": 98,
  "dimension_scores": {
    "rule_coverage": 20,
    "assertion_sufficiency": 20,
    "boundary_coverage": 18,
    "rule_mapping_accuracy": 20,
    "duplication": 20
  },
  "case_scores": [
    {
      "case_id": "pet-find-status-r1-1",
      "score": 95,
      "deductions": [
        {"dimension": "boundary_coverage", "points": 2, "reason": "边界说明为空，边界用例仅由查询参数触发"}
      ]
    }
  ],
  "gaps": [
    {"rule_no": "R4", "description": "规则 R4 的边界说明为空", "severity": "low"}
  ],
  "scorer": "external-agent",
  "notes": "总体较好，边界说明待补。"
}
```

字段说明：

| 字段 | 类型 | 必填 | 校验规则 |
| --- | --- | --- | --- |
| `skill_version` | string | 否 | 所用 skill 版本，如 `case_scoring@1.0.0` 或 `1.0.0`；缺省按当前版本处理并记录；不支持的版本会被服务端拒绝 |
| `total_score` | int | 是 | 0–100，且必须等于五项 `dimension_scores` 之和 |
| `dimension_scores` | object | 是 | 五个维度 id 全有，每项 0–20 的整数 |
| `case_scores` | array | 是 | **每条生成用例都要有一项**（`case_id` 必须是本次生成的用例 id，不可重复；`score` 0–100 的整数；`deductions[]` 每项含 `dimension`（须为 rubric 维度 id）、`points`（0–该维度满分）、`reason`（非空）） |
| `gaps` | array | 是 | 缺口清单，可为空；每项 `description` 必填，`rule_no` 若填须是需求里的规则编号，`severity` 若填须为 `high` / `medium` / `low` |
| `scorer` | string | 否 | 打分方标识，如外部 agent 名 |
| `notes` | string | 否 | 总体备注 |

## 结果写回方式

提交成功返回 `{json_path, md_path, summary}`。工作台把结果写到
`.qaw/requirements/<slug>/scores/<时间戳>.json`（机器可读全量，
时间戳格式 `YYYYMMDD-HHMMSS`，UTC）与同名 `.md`（人类可读摘要：
总体分、各维度小结、每条用例分数与扣分原因、缺口清单）。
写盘只发生在需求文件夹内，不写数据库、不写仓库其他位置；
同一秒内重复提交时文件名自动加 `-2`、`-3` 后缀，不覆盖已有报告。
用 `GET .../scores` 或 MCP `list_score_reports` 可读回历史记录
（按时间戳倒序，含总体分、时间、文件路径）。

## 注意事项

- 打分前必须先查知识库（见“调用步骤”第 0 步）；无相关知识条目时在
  `gaps` 里注明，不要假装查过。
- 提交的打分结果落盘时带 `skill_version`（本次任务绑定的版本）与
  `rubric_version`；历史记录沿用提交时的版本，skill 升级不改旧记录。
- 一期工作台不提供内置 AI 打分，打分由外部 agent 执行；不要在工作台里
  接模型调用，也不要复用 /chat 助手做打分。
- 不要凭印象编用例 id 或规则编号：`case_id` 只能取 `generated_cases`
  里返回的 id，`rule_no` 只能取需求规则表里的编号；未知的 id / 编号
  会被服务端拒绝。
- `case_scores` 必须覆盖全部生成用例，漏一条即被拒绝；分数越界、
  维度之和与总体分不一致、缺字段同样会被拒绝。
- 已有用例（`existing_cases`）只作参考：它说明“这条需求以前有没有人
  写过用例”，不参与生成用例的打分；`matched: false` 的条目不要误判为
  生成用例的缺口。
- 打分只读需求文档与生成用例，不改需求文档、不改用例、不写数据库。
