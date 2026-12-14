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
