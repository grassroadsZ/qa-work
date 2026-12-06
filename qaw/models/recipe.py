"""造数与非 Case 工具脚本（Recipe）模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

RecipeCategory = Literal["seed", "cleanup", "probe", "flow"]
RecipeExecType = Literal["python_script", "pytest_nodeid", "python_callable"]
ParamType = Literal["string", "number", "integer", "boolean", "array"]


class RecipeParamSpec(BaseModel):
    name: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    type: ParamType = "string"
    default: Any = None
    required: bool = False
    enum: list[Any] | None = None
    min: float | None = None
    max: float | None = None
    description: str = ""


class RecipeExposeField(BaseModel):
    key: str
    label: str


class RecipeOutputSpec(BaseModel):
    format: Literal["json_stdout_last_line", "regex", "raw"] = "json_stdout_last_line"
    expose_fields: list[RecipeExposeField] = Field(default_factory=list)


class RecipeOut(BaseModel):
    id: str
    project_id: str
    name: str
    category: RecipeCategory = "seed"
    description: str = ""
    exec_type: RecipeExecType
    entrypoint: str
    allowed_envs: list[str] = Field(default_factory=list)
    params: list[RecipeParamSpec] = Field(default_factory=list)
    output: RecipeOutputSpec = Field(default_factory=RecipeOutputSpec)
    is_dangerous: bool = False
    source_file: str = ""
    updated_at: str = ""
