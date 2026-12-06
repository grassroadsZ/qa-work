"""项目与适配器配置模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AdapterType = Literal["generic_pytest", "builtin_scaffold", "testframework"]


class EnvironmentConfig(BaseModel):
    pytest_args: list[str] = Field(default_factory=list)
    default_exclude_markers: list[str] = Field(default_factory=lambda: ["ui", "defect"])
    parallel_args: list[str] = Field(default_factory=list)
    allow_write: bool = True


class DiscoveryConfig(BaseModel):
    case_dirs: list[str] = Field(default_factory=lambda: ["tests"])
    capability_dirs: list[str] = Field(default_factory=list)
    recipe_dirs: list[str] = Field(default_factory=lambda: [".qaw/recipes"])
    catalog_file: str | None = None


class GateConfig(BaseModel):
    ruff_enabled: bool = True
    collect_only: bool = True
    forbid_raw_sleep: bool = True
    require_docstring_title: bool = True
    require_assertion: bool = True


class ProjectConfig(BaseModel):
    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    adapter: AdapterType = "generic_pytest"
    python_bin: str = ".venv/bin/python"
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    environments: dict[str, EnvironmentConfig] = Field(default_factory=dict)
    gates: GateConfig = Field(default_factory=GateConfig)


class ProjectOut(BaseModel):
    id: str
    name: str
    root_path: str
    adapter_type: AdapterType
    config: ProjectConfig
    last_synced_at: str | None = None
    created_at: str
