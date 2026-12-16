from __future__ import annotations
"""运行时数据表。功能用例/接口用例/接口库/知识库正文绝不落库，只存 Git 文件。"""
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def _now():
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    asset_repo_path: Mapped[str] = mapped_column(String(500), unique=True)
    # {"vonci": {"share_url": "...", "password_enc": "..."}} 密码用 QA_WORK_SECRET_KEY 加密后存
    apifox_services_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Environment(Base):
    __tablename__ = "environments"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    name: Mapped[str] = mapped_column(String(100))
    # 定死为服务名到地址的 JSON 映射：{"vonci": "http://127.0.0.1:9001", ...}
    base_urls_json: Mapped[str] = mapped_column(Text, default="{}")
    headers_json: Mapped[str] = mapped_column(Text, default="{}")
    # 定死结构示例：
    # {"api": "vonci POST /api/login",
    #  "params": {"cust_id": "100001", "password": "${ENV_LOGIN_PASSWORD}"},
    #  "token_path": "data.token", "header_name": "Authorization", "header_prefix": "Bearer "}
    login_config_json: Mapped[str] = mapped_column(Text, nullable=True)
    db_config_json: Mapped[str] = mapped_column(Text, nullable=True)  # 只读连接，密码走环境变量引用
    account_pool_json: Mapped[str] = mapped_column(Text, default="{}")
    webhook_url: Mapped[str] = mapped_column(String(500), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)  # 乐观锁：并发编辑后写不静默覆盖先写
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class AccountLease(Base):
    __tablename__ = "account_leases"
    __table_args__ = (UniqueConstraint("environment_id", "pool_name", "account_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    environment_id: Mapped[int] = mapped_column(ForeignKey("environments.id"))
    pool_name: Mapped[str] = mapped_column(String(100))
    account_key: Mapped[str] = mapped_column(String(100))
    execution_id: Mapped[int] = mapped_column(Integer)
    leased_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)  # 默认 leased_at+600s，过期视为空闲


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str] = mapped_column(String(200), default="")
    stage: Mapped[str] = mapped_column(String(50), default="idle")  # idle/awaiting_plan_confirm/reviewing_draft/awaiting_task_confirm/task_running
    intent: Mapped[str] = mapped_column(String(50), nullable=True)
    pending_plan_json: Mapped[str] = mapped_column(Text, nullable=True)
    active_draft_id: Mapped[int] = mapped_column(Integer, nullable=True)
    auto_confirm_plan: Mapped[bool] = mapped_column(Boolean, default=False)  # 计划自动确认开关，默认关
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    referenced_files_json: Mapped[str] = mapped_column(Text, default="[]")
    agent_run_id: Mapped[int] = mapped_column(Integer, nullable=True)
    draft_id: Mapped[int] = mapped_column(Integer, nullable=True)
    task_id: Mapped[int] = mapped_column(Integer, nullable=True)  # 任务计划/进度卡绑定
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(Integer, nullable=True)
    agent_name: Mapped[str] = mapped_column(String(100))
    model_name: Mapped[str] = mapped_column(String(100), default="")
    prompt_version: Mapped[str] = mapped_column(String(100), default="")
    tool_calls_json: Mapped[str] = mapped_column(Text, default="[]")
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), default="success")
    error_message: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Draft(Base):
    __tablename__ = "drafts"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    conversation_id: Mapped[int] = mapped_column(Integer, nullable=True)
    kind: Mapped[str] = mapped_column(String(50))  # functional_case/api_case/custom_function/knowledge
    target_asset_id: Mapped[str] = mapped_column(String(50), nullable=True)
    payload_json: Mapped[str] = mapped_column(Text)
    gate_result_json: Mapped[str] = mapped_column(Text, default="{}")
    diff_json: Mapped[str] = mapped_column(Text, nullable=True)
    review_status: Mapped[str] = mapped_column(String(50), default="pending")
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending/adopted/superseded/discarded
    version: Mapped[int] = mapped_column(Integer, default=1)
    parent_draft_id: Mapped[int] = mapped_column(Integer, nullable=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str] = mapped_column(String(100), nullable=True)
    references_json: Mapped[str] = mapped_column(Text, default="[]")
    adopted_commit_hash: Mapped[str] = mapped_column(String(100), nullable=True)
    # 草案创建时目标资产文件哈希（""=当时不存在，NULL=存量草案未知不校验）：
    # 采纳时资产已被其他草案/编辑改过则 409，不静默覆盖
    base_asset_hash: Mapped[str] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ReviewFinding(Base):
    __tablename__ = "review_findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("drafts.id"))
    category: Mapped[str] = mapped_column(String(50))
    target: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="open")


class ExecutionBatch(Base):
    __tablename__ = "execution_batches"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    environment_id: Mapped[int] = mapped_column(Integer)
    trigger_type: Mapped[str] = mapped_column(String(50), default="manual")
    filter_json: Mapped[str] = mapped_column(Text, default="{}")
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    passed_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), default="running")
    callback_url: Mapped[str] = mapped_column(String(500), nullable=True)
    callback_status: Mapped[str] = mapped_column(String(50), nullable=True)  # sent/failed（M6 CI 回调）
    callback_error: Mapped[str] = mapped_column(Text, nullable=True)
    schedule_id: Mapped[int] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class Execution(Base):
    __tablename__ = "executions"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    batch_id: Mapped[int] = mapped_column(Integer, nullable=True)
    environment_id: Mapped[int] = mapped_column(Integer)
    api_case_id: Mapped[str] = mapped_column(String(50))
    trigger_type: Mapped[str] = mapped_column(String(50), default="manual")
    status: Mapped[str] = mapped_column(String(50), default="running")
    failure_phase: Mapped[str] = mapped_column(String(50), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    report_path: Mapped[str] = mapped_column(String(500), nullable=True)  # data/reports 下，不进 Git
    summary_json: Mapped[str] = mapped_column(Text, nullable=True)


class ContractSync(Base):
    __tablename__ = "contract_syncs"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    service_name: Mapped[str] = mapped_column(String(100))
    commit_hash: Mapped[str] = mapped_column(String(100), nullable=True)
    diff_summary_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Impact(Base):
    """只存变更事件记录；覆盖状态永远实时计算，界面以实时计算为准。"""
    __tablename__ = "impacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    source_type: Mapped[str] = mapped_column(String(50))
    source_id: Mapped[str] = mapped_column(String(300))
    affected_asset_type: Mapped[str] = mapped_column(String(50))
    affected_asset_id: Mapped[str] = mapped_column(String(50))
    is_breaking: Mapped[bool] = mapped_column(Boolean, default=False)
    change_detail_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(50), default="pending")
    resolved_by_commit: Mapped[str] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    action: Mapped[str] = mapped_column(String(100))
    target_type: Mapped[str] = mapped_column(String(50))
    target_id: Mapped[str] = mapped_column(String(100))
    file_path: Mapped[str] = mapped_column(String(500), nullable=True)
    commit_hash: Mapped[str] = mapped_column(String(100), nullable=True)
    detail_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Conflict(Base):
    """冲突待确认项（M6）：新需求与知识/历史口径矛盾，双方口径+出处，用户裁决后生成知识草案。"""
    __tablename__ = "conflicts"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    conversation_id: Mapped[int] = mapped_column(Integer, nullable=True)
    topic: Mapped[str] = mapped_column(String(200), default="")
    new_claim: Mapped[str] = mapped_column(Text)
    new_source: Mapped[str] = mapped_column(String(500), default="")
    existing_claim: Mapped[str] = mapped_column(Text)
    existing_source: Mapped[str] = mapped_column(String(500), default="")
    existing_kb_id: Mapped[str] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending/ruled/dismissed
    ruling: Mapped[str] = mapped_column(Text, nullable=True)
    ruling_draft_id: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    ruled_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class Schedule(Base):
    """定时回归（M6）：项目+环境级，cron 表达式或 interval 秒，后台调度线程触发批次。"""
    __tablename__ = "schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    environment_id: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(100), default="定时回归")
    cron_expr: Mapped[str] = mapped_column(String(100), nullable=True)
    interval_seconds: Mapped[int] = mapped_column(Integer, nullable=True)
    filter_json: Mapped[str] = mapped_column(Text, default="{}")  # ac_ids/fc_ids/tags/concurrency
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    last_batch_id: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class NotificationLog(Base):
    """通知/回调发送记录（M6）：企微/飞书 Webhook 与 CI callback，失败记录不阻塞执行。"""
    __tablename__ = "notification_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    batch_id: Mapped[int] = mapped_column(Integer, nullable=True)
    execution_id: Mapped[int] = mapped_column(Integer, nullable=True)
    channel: Mapped[str] = mapped_column(String(50))  # wecom/feishu/generic/callback
    url_masked: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(50))  # sent/failed
    error: Mapped[str] = mapped_column(Text, nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class PlatformSetting(Base):
    """平台级设置 KV（设置页）：如 ai.base_url / ai.api_key_enc / ai.model。

    api_key 加密后存（环境变量密钥优先，未设置自动生成 data/.secret_key），不进 Git。
    """
    __tablename__ = "platform_settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class ConversationJob(Base):
    """对话长任务后台 job：评审/生成/任务规划等模型调用异步执行，前端轮询。

    kind: message（发消息处理）/ confirm_plan（确认计划生成草案）；
    status: running/done/failed，failed 带 error 且可经 retry-job 重跑同一 payload。
    payload_json 存重跑所需入参（消息文本/引用文件/force），不存模型产出。
    """
    __tablename__ = "conversation_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    kind: Mapped[str] = mapped_column(String(50))
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(50), default="running")
    error: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class TaskRun(Base):
    """通用任务 Agent 一次任务：计划全文/状态落库，步骤在 task_steps。

    资产仍以 Git 为事实源；这里只存运行时计划、进度与汇总。
    status: awaiting_confirm/running/done/failed/cancelled/partial
    """
    __tablename__ = "task_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"))
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    task_text: Mapped[str] = mapped_column(Text, default="")
    plan_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(50), default="awaiting_confirm")
    current_step: Mapped[str] = mapped_column(String(50), nullable=True)
    result_summary: Mapped[str] = mapped_column(Text, nullable=True)
    model_calls: Mapped[int] = mapped_column(Integer, default=0)  # 任务级模型调用（规划/汇总），上限 20
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    queued_messages_json: Mapped[str] = mapped_column(Text, default="[]")  # 运行中排队消息，步骤间读取
    confirm_json: Mapped[str] = mapped_column(Text, default="{}")  # 环境覆盖/写接口/生产确认留痕
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)


class TaskStep(Base):
    """任务步骤：pending/running/done/failed/skipped；大报告存文件，result_json 只存汇总+引用。"""
    __tablename__ = "task_steps"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_run_id: Mapped[int] = mapped_column(ForeignKey("task_runs.id"))
    step_key: Mapped[str] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(300), default="")
    tool: Mapped[str] = mapped_column(String(100))
    args_json: Mapped[str] = mapped_column(Text, default="{}")
    kind: Mapped[str] = mapped_column(String(50), default="readonly")  # readonly/draft/execute/model
    status: Mapped[str] = mapped_column(String(50), default="pending")
    progress_current: Mapped[int] = mapped_column(Integer, default=0)
    progress_total: Mapped[int] = mapped_column(Integer, default=0)
    result_json: Mapped[str] = mapped_column(Text, nullable=True)
    error: Mapped[str] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
