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

## 2. AI 助手与 MCP

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P1 | `create_app(custom_config)` 配置独立数据目录，聊天调用 `list_projects` | 工具从进程 `QAW_DATA_DIR` 打开另一份库，返回空项目或其他实例数据 | 每轮工具调用通过 ContextVar 使用当前应用配置，线程池之间相互隔离 |
| P1 | 模型调用 `run_recipe` / `run_suite` 并传 `confirmed=true` | 模型自行满足人工确认条件 | 聊天循环返回 `CONFIRMATION_REQUIRED`；危险操作转 Recipe 或套件页面确认 |
| P1 | 模型生成参数 `params={"token":"<测试值>"}` | HTTP 客户端先脱敏，真实执行收到 `***REDACTED***` | 执行使用原始参数，展示、落盘和返回模型的结果继续脱敏 |
| P2 | 聊天查套件或同步 Apifox | 助手 17 个工具，MCP 21 个工具 | 21 个工具全部使用同一个函数对象；去掉扩展工具重复的 DB/错误处理 |
| P2 | 可空 `dict` / `str` 参数及 `targets="tests"` | PEP 604 Union 退成空 Schema，错误类型流入服务层 | Union 明确输出 `anyOf`，调用前按函数类型严格校验并返回结构化错误 |
| P2 | 模型返回截断参数 JSON | 参数被替换成 `{}`，可能按默认值执行 | 保留解析错误，返回 `INVALID_ARGUMENTS`，本轮继续让模型修正 |
| P2 | `POST /chat` 传 `session_id="../escape"` | 原始 ValueError 导致 500 | 路由转成中文 `QawError` 400；模型循环在线程池执行 |
| P2 | 助手 `create_defect_draft` 返回缺陷 ID | 页面链接错误指向 `/drafts` | 按缺陷和套件类型分别指向 `/defects` 与 `/suites` |

5 个新增复现在修复前全部失败；针对助手、MCP、Apifox、套件的 79 个测试已通过。

## 3. 本地凭证加密

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P1 | Web 保存模型 Key 或 Apifox Access Token，读取 `instance/keys/` 对应文件 | 文件权限为 0600，但内容为明文，与 DESIGN §5.1 / §10 的加密要求有差距 | 两类凭证统一采用 Fernet 加密，原子替换写入；主密钥 `keys/master.key` 权限 0600，目录 0700 |
| P2 | 升级后读取既有明文配置 | 原格式缺少迁移路径 | 首次读取自动迁移；环境变量仍优先；缺少或损坏主密钥返回中文结构化错误 |

4 个加密与迁移断言在修复前全部失败。验证命令：

```bash
uv sync --locked --extra dev --extra mcp
.venv/bin/pytest tests/test_phase2b_assistant.py tests/test_phase2b_apifox_sync.py -q
```

迁移、备份与恢复：

- 安装本批依赖后正常启动工作台，首次读取旧模型 Key / Apifox 配置时自动加密。
- 备份实例时保留完整 `instance/keys/` 目录；主密钥和密文文件必须配对恢复。
- 读取密文时若主密钥缺失，保留文件并报告恢复路径；主密钥与凭证均受当前操作系统账号的文件权限保护。
- 接口和页面继续只返回掩码；环境变量中的 Key 使用原有优先级，执行时解密，落盘、日志和展示继续脱敏。

## 4. 接口覆盖缺口

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P2 | 无关联用例，连续同步同一份包含 3 个接口的 OpenAPI | 第二次 Diff 无变化，覆盖缺口从 3 变成 0；删除一个接口后，剩余两个未覆盖接口也消失 | 缺口按当前快照与用例关联计算，与 Diff 状态分开；第二次仍为 3，删除后为 2 |
| P2 | 已有关联用例，重复导入同一份 Swagger，再清空 `linked_endpoints` | 未变化接口始终没有缺口 | 有关联时缺口为 0；清空关联后恢复为 1，指定不存在快照仍返回 NOT_FOUND |

上述 4 个复现在修复前均失败。Web 缺口标题和助手工具说明同步改为“当前快照中尚未关联用例”，避免把静态关联计数表述成字段级回归验收。

```bash
.venv/bin/pytest tests/test_lane_a_apifox.py tests/test_phase2b_apifox_sync.py -q
.venv/bin/ruff check .
.venv/bin/pytest
```

## 5. 缺陷入口与回归重跑

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P2 | Web `POST /defects/from-run`，选择 `outcome=passed` 或 `skipped` 的 nodeid | 返回 303 并新增“用例执行失败”缺陷 | 服务层仅允许 failed / error；其余结果返回中文 400，缺陷表记录数保持原值；MCP 与助手复用同一校验 |
| P1 | 缺陷详情点击重跑，失败用例在文件中还有其他用例 | 只重跑其他用例，原失败用例始终漏跑 | 回归清单首项包含原失败 nodeid，同文件关联项随后保留 |
| P2 | 单用例文件生成缺陷，或读取历史上空清单的缺陷 | 页面没有重跑入口，提交重跑返回 400 | 单用例可以重跑；读取既有缺陷时补齐原 nodeid 并去重，无需改表或手工迁移 |

6 个入口与重跑复现在修复前全部失败。验证直接检查队列中的 `params_json.targets`，确保原失败用例实际进入执行目标。

```bash
.venv/bin/pytest tests/test_lane_b_defect_knowledge.py tests/test_phase2b_defect_knowledge.py -q
```

## 6. 安装包任务卡资源

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P2 | `uv build --wheel --offline` 后检查 wheel 的 `qaw/playbooks/` | 包配置只包含 `*.yaml`，3 张 Markdown 任务卡全部遗漏；源码测试通过，安装包缺资源 | 包配置改为包含 `playbooks/*.md`，以实际 wheel 归档核验 3 张任务卡及其 Input / Output Schema |

复现使用 `/tmp/qaw-phase2b-review-wheel-before/`，其中任务卡数量为 0；修复后使用独立输出目录重新构建。

```bash
uv build --wheel --offline --out-dir /tmp/qaw-phase2b-review-wheel
.venv/bin/python - <<'PY'
from pathlib import Path
from zipfile import ZipFile

wheel = next(Path("/tmp/qaw-phase2b-review-wheel").glob("*.whl"))
with ZipFile(wheel) as archive:
    names = sorted(name for name in archive.namelist() if name.startswith("qaw/playbooks/"))
    assert len(names) == 3, names
    for name in names:
        text = archive.read(name).decode("utf-8")
        assert "## Input Schema" in text and "## Output Schema" in text, name
    print(wheel.name, names)
PY
```

## 7. 浏览器复验发现的表格溢出

| 级别 | 触发操作与参数 | 原实际结果 | 预期与整改 |
| --- | --- | --- | --- |
| P2 | 1200px 宽浏览器打开含 `tests/api/order/test_order_create.py::test_create_order_returns_created_status` 的套件详情 | 步骤引用连续长字符串撑开表格，显示名与参数列挤压，末列超出面板 | 引用与参数单元格复用现有 `preview` 换行样式，保留完整 nodeid 与执行链接 |

## 8. 真实浏览器验收与复现步骤

验收使用 sample_repo 的独立临时副本，数据目录、SQLite 与运行产物均保存在临时目录；真实 TestFramework 与产品接口保持原状。浏览器访问 `127.0.0.1:8804`，套件详情使用 1200px 宽窗口检查换行与列宽。

| 操作 | 输入与实际结果 | 截图 |
| --- | --- | --- |
| 两步套件执行 | `suite-74fe585d5a09`，环境 `test`，先执行 `sample-seed-order`（`amount=100`、`channel_order=["vx","zfb"]`），再运行订单 pytest；run `40afffb5654f45ee90310dc86d98fd30` 通过 | [套件通过](evidence/phase2b-review/suite-passed.png) |
| 注入断言失败 | 副本订单状态由 `CREATED` 改为 `REJECTED`，执行同一 nodeid；run `588b444e710e45f6b9aba927d0ccae30` 为 failed，页面保留实际值与预期值 | [失败证据](evidence/phase2b-review/failed-run.png) |
| 创建缺陷 | 从失败运行创建缺陷，回归清单包含原始 `tests/api/order/test_order_create.py::test_create_order_returns_created_status` | [缺陷与回归目标](evidence/phase2b-review/defect-regression.png) |
| 恢复并回归 | 副本恢复 `CREATED`，从缺陷页发起重跑；run `8251c6c7dae642e1a1e316bf996b5615` 通过 | [回归通过](evidence/phase2b-review/regression-passed.png) |
| 编辑知识库 | 通过 `/knowledge` 编辑并保存条目，页面显示更新后的内容 | [知识条目](evidence/phase2b-review/knowledge-edited.png) |
| 助手配置边界 | `/chat` 展示全部 21 个工具及模型未配置提示；真实模型调用待凭据验收 | [助手工具](evidence/phase2b-review/assistant-tools.png) |

从仓库根目录准备独立验证实例：

```bash
uv sync --locked --extra dev --extra mcp
export QAW_REVIEW_ROOT="$(mktemp -d /tmp/qaw-phase2b-review-XXXXXX)"
export QAW_DATA_DIR="$QAW_REVIEW_ROOT/data"
cp -R tests/fixtures/sample_repo "$QAW_REVIEW_ROOT/repo"
.venv/bin/python - <<'PY'
import os
import sys
from pathlib import Path

config = Path(os.environ["QAW_REVIEW_ROOT"]) / "repo/.qaw/project.yaml"
config.write_text(
    config.read_text(encoding="utf-8").replace("python_bin: python3", f"python_bin: {sys.executable}"),
    encoding="utf-8",
)
PY
.venv/bin/qaw init
.venv/bin/qaw project add "$QAW_REVIEW_ROOT/repo"
.venv/bin/qaw index sync sample-shop
.venv/bin/qaw web --host 127.0.0.1 --port 8804
```

浏览器选择 `sample-shop` → `/suites` 新建“Recipe + pytest”两步套件，使用上表参数与 nodeid → 执行并确认两步通过。随后仅在临时副本中修改订单夹具返回状态，执行失败后从运行页创建缺陷，恢复夹具再从缺陷页重跑。新实例会生成新的套件与运行 ID。Web 自带后台 Worker，终止该服务即可结束本次实例验证。

## 9. 提交门禁与剩余验收边界

```bash
.venv/bin/ruff check .
.venv/bin/pytest
git diff --check
```

结果：Ruff `All checks passed!`，pytest **183 passed、1 warning**，Diff 空白检查通过。唯一 Warning 为 Phase 1 既有 `fastapi/testclient.py` 的 `StarletteDeprecationWarning`，新增 Warning 为 0。推前评审包会再次运行门禁并记录完整输出。

本次修复已拆为 7 个中文提交：

| 提交 | 内容 |
| --- | --- |
| `df545a3` | `fix(套件): 修复超时残留任务与页面阻塞并补齐步骤校验` |
| `3862a39` | `fix(助手): 统一完整工具集并校验参数与人工确认边界` |
| `40b667e` | `fix(凭证): 加密模型密钥与同步令牌并迁移旧配置` |
| `47bd0d0` | `fix(接口): 保留重复同步后的未覆盖接口缺口` |
| `7a74fa8` | `fix(缺陷): 校验失败结果并补齐原用例回归目标` |
| `e7c45dd` | `fix(打包): 将三张 Markdown 任务卡纳入安装包` |
| `8d2bf78` | `fix(页面): 修复套件详情长引用与参数列溢出` |

剩余边界：`.qa/` 文件同步、Flaky / spec_gap 自动分类和套件级历史独立持久化尚未实现；真实模型与 Apifox 成功链路待有效凭据验收。步骤 run 已持久化，保留详情页 `?run_ids=` 刷新仍能回显结果。完整范围以 [Phase 2B 交付报告](phase2b.md) 为准。
