from pydantic import BaseModel


class ProjectCreate(BaseModel):
    name: str
    asset_repo_path: str
    apifox_services: dict = {}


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
