-- QAWorkbench SQLite 完整数据模型（WAL 模式）
-- 任何修改需同步更新 docs/DESIGN.md 并经各泳道确认。

CREATE TABLE IF NOT EXISTS schema_version (
    version         INTEGER PRIMARY KEY,
    applied_at      TEXT NOT NULL
);

-- 1. 挂载的项目配置
CREATE TABLE IF NOT EXISTS projects (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    root_path       TEXT NOT NULL,
    adapter_type    TEXT NOT NULL,
    config_json     TEXT NOT NULL,
    last_synced_at  TEXT,
    created_at      TEXT NOT NULL
);

-- 2. 接口文档版本快照（Apifox / OpenAPI）
CREATE TABLE IF NOT EXISTS api_snapshots (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_type     TEXT NOT NULL,
    version_label   TEXT NOT NULL,
    raw_sha256      TEXT NOT NULL,
    endpoint_count  INTEGER NOT NULL DEFAULT 0,
    diff_summary    TEXT,
    created_at      TEXT NOT NULL
);

-- 3. 标准化接口定义
CREATE TABLE IF NOT EXISTS endpoints (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    snapshot_id     TEXT NOT NULL REFERENCES api_snapshots(id) ON DELETE CASCADE,
    method          TEXT NOT NULL,
    path            TEXT NOT NULL,
    folder          TEXT NOT NULL DEFAULT '',
    summary         TEXT NOT NULL DEFAULT '',
    request_schema  TEXT NOT NULL DEFAULT '{}',
    response_schema TEXT NOT NULL DEFAULT '{}',
    required_fields TEXT NOT NULL DEFAULT '[]',
    tags_json       TEXT NOT NULL DEFAULT '[]',
    change_status   TEXT NOT NULL DEFAULT 'unchanged'
);
CREATE INDEX IF NOT EXISTS idx_endpoints_proj_path ON endpoints(project_id, method, path);

-- 4. 用例语义索引（AST 静态扫描产出，代码为唯一事实源）
CREATE TABLE IF NOT EXISTS case_items (
    id               TEXT PRIMARY KEY,
    project_id       TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    nodeid           TEXT NOT NULL,
    file_path        TEXT NOT NULL,
    line_no          INTEGER NOT NULL,
    module_path      TEXT NOT NULL,
    module_label     TEXT NOT NULL DEFAULT '',
    title            TEXT NOT NULL,
    expected         TEXT NOT NULL DEFAULT '',
    notes            TEXT NOT NULL DEFAULT '',
    markers_json     TEXT NOT NULL DEFAULT '[]',
    fixtures_json    TEXT NOT NULL DEFAULT '[]',
    called_methods   TEXT NOT NULL DEFAULT '[]',
    assertions_json  TEXT NOT NULL DEFAULT '[]',
    linked_endpoints TEXT NOT NULL DEFAULT '[]',
    file_sha256      TEXT NOT NULL,
    last_status      TEXT NOT NULL DEFAULT 'unrun',
    flaky_score      REAL NOT NULL DEFAULT 0.0,
    updated_at       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cases_proj_mod ON case_items(project_id, module_path);

-- 5. 项目能力目录（供 AI 复用，禁止重复造轮子）
CREATE TABLE IF NOT EXISTS capabilities (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    kind            TEXT NOT NULL,
    module_name     TEXT NOT NULL,
    symbol_name     TEXT NOT NULL,
    signature       TEXT NOT NULL,
    summary         TEXT NOT NULL DEFAULT '',
    file_path       TEXT NOT NULL,
    line_no         INTEGER NOT NULL,
    is_write_op     INTEGER NOT NULL DEFAULT 0,
    updated_at      TEXT NOT NULL
);

-- 6. 造数与非 Case 工具脚本注册表（Recipe）
CREATE TABLE IF NOT EXISTS recipes (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    category        TEXT NOT NULL DEFAULT 'seed',
    description     TEXT NOT NULL DEFAULT '',
    exec_type       TEXT NOT NULL,
    entrypoint      TEXT NOT NULL,
    allowed_envs    TEXT NOT NULL DEFAULT '[]',
    params_schema   TEXT NOT NULL DEFAULT '{}',
    output_spec     TEXT NOT NULL DEFAULT '{}',
    is_dangerous    INTEGER NOT NULL DEFAULT 0,
    source_file     TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

-- 7. 统一执行任务队列与历史
CREATE TABLE IF NOT EXISTS runs (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    run_type        TEXT NOT NULL,
    target_ref      TEXT NOT NULL,
    environment     TEXT NOT NULL,
    operator        TEXT NOT NULL DEFAULT 'local',
    lock_key        TEXT,
    params_json     TEXT NOT NULL DEFAULT '{}',
    command_text    TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL,
    summary_json    TEXT NOT NULL DEFAULT '{}',
    output_json     TEXT NOT NULL DEFAULT '{}',
    log_path        TEXT,
    created_at      TEXT NOT NULL,
    started_at      TEXT,
    finished_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status, created_at);

-- 8. 单条用例执行明细
CREATE TABLE IF NOT EXISTS run_case_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    nodeid          TEXT NOT NULL,
    outcome         TEXT NOT NULL,
    duration_ms     INTEGER NOT NULL DEFAULT 0,
    failure_kind    TEXT,
    error_summary   TEXT NOT NULL DEFAULT '',
    assertions_log  TEXT NOT NULL DEFAULT '[]',
    http_trace_json TEXT NOT NULL DEFAULT '[]'
);

-- 9. 无代码编排套件
CREATE TABLE IF NOT EXISTS suites (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    environment     TEXT NOT NULL,
    steps_json      TEXT NOT NULL,
    created_by      TEXT NOT NULL DEFAULT 'local',
    updated_at      TEXT NOT NULL
);

-- 10. Spec-First 代码生成草案
CREATE TABLE IF NOT EXISTS drafts (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    draft_type      TEXT NOT NULL,
    status          TEXT NOT NULL,
    spec_json       TEXT NOT NULL,
    rendered_files  TEXT NOT NULL DEFAULT '{}',
    diff_text       TEXT NOT NULL DEFAULT '',
    gate_report     TEXT NOT NULL DEFAULT '{}',
    created_by      TEXT NOT NULL DEFAULT 'local',
    updated_at      TEXT NOT NULL
);

-- 11. 缺陷与失败归因记录
CREATE TABLE IF NOT EXISTS defects (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    run_id          TEXT REFERENCES runs(id),
    nodeid          TEXT,
    title           TEXT NOT NULL,
    severity        TEXT NOT NULL DEFAULT 'P2',
    category        TEXT NOT NULL DEFAULT 'bug',
    status          TEXT NOT NULL DEFAULT 'open',
    evidence_md     TEXT NOT NULL DEFAULT '',
    root_cause      TEXT NOT NULL DEFAULT '',
    regression_list TEXT NOT NULL DEFAULT '[]',
    owner           TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

-- 12. 跨会话知识库
CREATE TABLE IF NOT EXISTS knowledge_entries (
    id              TEXT PRIMARY KEY,
    project_id      TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    topic           TEXT NOT NULL,
    title           TEXT NOT NULL,
    content_md      TEXT NOT NULL,
    tags_json       TEXT NOT NULL DEFAULT '[]',
    verified_by     TEXT NOT NULL DEFAULT '',
    updated_at      TEXT NOT NULL
);
