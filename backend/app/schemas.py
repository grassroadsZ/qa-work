from __future__ import annotations
from pydantic import BaseModel


class ProjectCreate(BaseModel):
    name: str
    asset_repo_path: str = ""  # 留空自动建到 平台 data/projects/<项目名slug>/
    apifox_services: dict = {}


class ProjectUpdate(BaseModel):
    name: str | None = None
    asset_repo_path: str | None = None  # 改路径初始化新目录，旧目录保留不动


class EnvironmentCreate(BaseModel):
    name: str
    base_urls: dict[str, str]  # 服务名 -> 地址，如 {"vonci": "http://127.0.0.1:9001"}
    headers: dict = {}
    login_config: dict | None = None
    db_config: dict | None = None
    account_pool: dict = {}
    webhook_url: str | None = None


class EnvironmentUpdate(BaseModel):
    name: str | None = None
    base_urls: dict[str, str] | None = None
    headers: dict | None = None
    login_config: dict | None = None
    db_config: dict | None = None
    account_pool: dict | None = None
    webhook_url: str | None = None
    version: int | None = None  # 乐观锁：打开编辑时的环境版本，冲突回 409


class ExecutionCreate(BaseModel):
    api_case_id: str
    environment_id: int


class ConversationCreate(BaseModel):
    project_id: int
    title: str = ""
    auto_confirm_plan: bool = False


class ConversationPatch(BaseModel):
    title: str | None = None
    auto_confirm_plan: bool | None = None


class MessageCreate(BaseModel):
    content: str


class DraftCreate(BaseModel):
    kind: str
    payload: dict
    conversation_id: int | None = None


class DraftEdit(BaseModel):
    payload: dict | None = None
    yaml_text: str | None = None


class AdoptRequest(BaseModel):
    confirm_warnings: bool = False


class ExecutionBatchCreate(BaseModel):
    environment_id: int
    concurrency: int = 2
    ac_ids: list[str] = []
    fc_ids: list[str] = []
    tags: list[str] = []
    callback_url: str | None = None  # M6 CI：批次完成后 POST 结果摘要到此地址
    trigger_type: str = "manual"  # manual/ci/schedule


class MessageCreateV2(MessageCreate):
    referenced_files: list[str] = []  # @ 引用的资产文件（requirements/functional-cases/knowledge）
    context_budget: int | None = None  # 上下文预算字符数覆盖（默认 config context.budget_chars）


class ScheduleCreate(BaseModel):
    environment_id: int
    name: str = "定时回归"
    cron_expr: str | None = None  # 5 段 cron（分 时 日 月 周），与 interval_seconds 二选一
    interval_seconds: int | None = None
    concurrency: int = 2
    ac_ids: list[str] = []
    fc_ids: list[str] = []
    tags: list[str] = []
    enabled: bool = True


class ScheduleUpdate(BaseModel):
    name: str | None = None
    cron_expr: str | None = None
    interval_seconds: int | None = None
    concurrency: int | None = None
    ac_ids: list[str] | None = None
    fc_ids: list[str] | None = None
    tags: list[str] | None = None
    enabled: bool | None = None


class PlanAnswer(BaseModel):
    id: str
    answer: str = ""
    status: str = "answered"  # answered / default_accepted / deferred


class PlanRequirementPoint(BaseModel):
    key: str = ""
    title: str
    rule: str = ""
    boundary: str = ""
    source_excerpt: str = ""
    requirement: str = ""


class PlanConfirm(BaseModel):
    answers: list[PlanAnswer] = []
    force: bool = False  # 带疑问继续：显式跳过高严重未答阻断，留痕
    requirement_points: list[PlanRequirementPoint] | None = None  # 计划卡增删改后的需求点


class RequirementPointCreate(BaseModel):
    title: str
    rule: str = ""
    boundary: str = ""
    requirement: str = ""  # 来源需求文件
    source_excerpt: str = ""
    clarifications: str = ""
    knowledge: list[str] = []


class RequirementPointUpdate(BaseModel):
    title: str | None = None
    rule: str | None = None
    boundary: str | None = None
    requirement: str | None = None
    status: str | None = None  # active / deprecated
    source_excerpt: str | None = None
    clarifications: str | None = None
    knowledge: list[str] | None = None
    base_hash: str | None = None  # 乐观锁：打开编辑时的需求点文件哈希，冲突回 409


class RequirementPointSuggest(BaseModel):
    text: str
    requirement: str = ""


class TaskConfirm(BaseModel):
    environment_id: int | None = None  # 覆盖计划里执行步骤的环境
    confirm_write_methods: bool = False  # 写接口巡检单独勾选确认
    confirm_production: bool = False  # 生产环境二次确认
    answers: list[PlanAnswer] = []  # 计划 questions 的回答
