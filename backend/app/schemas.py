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
