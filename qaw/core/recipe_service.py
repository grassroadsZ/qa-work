"""造数与非 Case 工具脚本（Recipe）服务。"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from qaw.core.errors import ENV_FORBIDDEN, NOT_FOUND, VALIDATION_ERROR, QawError
from qaw.core.project_service import get_project
from qaw.models import (
    RecipeOut,
    RecipeOutputSpec,
    RecipeParamSpec,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _params_to_schema(params: list[RecipeParamSpec]) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []
    for param in params:
        definition: dict[str, Any] = {
            "type": param.type,
            "title": param.label,
        }
        if param.description:
            definition["description"] = param.description
        if param.default is not None:
            definition["default"] = param.default
        if param.enum is not None:
            definition["enum"] = param.enum
        if param.min is not None:
            definition["minimum"] = param.min
        if param.max is not None:
            definition["maximum"] = param.max
        properties[param.name] = definition
        if param.required:
            required.append(param.name)
    schema: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "required": required,
    }
    return schema


def _schema_to_params(schema: Any) -> list[RecipeParamSpec]:
    if isinstance(schema, list):
        try:
            return [RecipeParamSpec.model_validate(item) for item in schema]
        except (TypeError, ValidationError):
            return []
    if not isinstance(schema, dict):
        return []
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return []
    required = set(schema.get("required", []))
    params: list[RecipeParamSpec] = []
    for name, definition in properties.items():
        if not isinstance(definition, dict):
            continue
        params.append(
            RecipeParamSpec(
                name=str(name),
                label=str(definition.get("title") or name),
                type=definition.get("type", "string"),
                default=definition.get("default"),
                required=name in required,
                enum=definition.get("enum"),
                min=definition.get("minimum"),
                max=definition.get("maximum"),
                description=str(definition.get("description", "")),
            )
        )
    return params


def _output_from_json(value: str) -> RecipeOutputSpec:
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return RecipeOutputSpec()
    if not isinstance(parsed, dict):
        return RecipeOutputSpec()
    try:
        return RecipeOutputSpec.model_validate(parsed)
    except ValidationError:
        return RecipeOutputSpec()


def _recipe_from_row(row: sqlite3.Row) -> RecipeOut:
    return RecipeOut(
        id=row["id"],
        project_id=row["project_id"],
        name=row["name"],
        category=row["category"],
        description=row["description"],
        exec_type=row["exec_type"],
        entrypoint=row["entrypoint"],
        allowed_envs=json.loads(row["allowed_envs"] or "[]"),
        params=_schema_to_params(json.loads(row["params_schema"] or "{}")),
        output=_output_from_json(row["output_spec"]),
        is_dangerous=bool(row["is_dangerous"]),
        source_file=row["source_file"],
        updated_at=row["updated_at"],
    )


def _validation_message(exc: ValidationError) -> str:
    parts = []
    for item in exc.errors(include_url=False):
        location = ".".join(str(value) for value in item.get("loc", ()))
        message = item.get("msg", "配置值无效")
        parts.append(f"{location}: {message}" if location else str(message))
    return "；".join(parts)


def _recipe_files(root: Path, directories: list[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for directory in directories:
        base = Path(directory).expanduser()
        if not base.is_absolute():
            base = root / base
        base = base.resolve()
        try:
            base.relative_to(root)
        except ValueError as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"Recipe 目录越出项目根目录: {directory}",
            ) from exc
        if not base.is_dir():
            continue
        for path in [*base.rglob("*.yaml"), *base.rglob("*.yml")]:
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(resolved)
    return sorted(files)


def _load_recipe(path: Path, root: Path, project_id: str) -> RecipeOut:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"Recipe YAML 读取失败: {path}",
            {"error": str(exc)},
        ) from exc
    if not isinstance(raw, dict):
        raise QawError(VALIDATION_ERROR, f"Recipe YAML 必须为对象: {path}")
    payload = {
        **raw,
        "project_id": project_id,
        "source_file": path.relative_to(root).as_posix(),
        "updated_at": _now(),
    }
    try:
        return RecipeOut.model_validate(payload)
    except ValidationError as exc:
        raise QawError(
            VALIDATION_ERROR,
            f"Recipe 配置校验失败 {path}: {_validation_message(exc)}",
            {"file": str(path), "errors": [str(error) for error in exc.errors(include_url=False)]},
        ) from exc


def _upsert_recipe(conn: sqlite3.Connection, recipe: RecipeOut) -> None:
    conn.execute(
        """
        INSERT INTO recipes (
            id, project_id, name, category, description, exec_type, entrypoint,
            allowed_envs, params_schema, output_spec, is_dangerous, source_file, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            project_id = excluded.project_id,
            name = excluded.name,
            category = excluded.category,
            description = excluded.description,
            exec_type = excluded.exec_type,
            entrypoint = excluded.entrypoint,
            allowed_envs = excluded.allowed_envs,
            params_schema = excluded.params_schema,
            output_spec = excluded.output_spec,
            is_dangerous = excluded.is_dangerous,
            source_file = excluded.source_file,
            updated_at = excluded.updated_at
        """,
        (
            recipe.id,
            recipe.project_id,
            recipe.name,
            recipe.category,
            recipe.description,
            recipe.exec_type,
            recipe.entrypoint,
            json.dumps(recipe.allowed_envs, ensure_ascii=False),
            json.dumps(_params_to_schema(recipe.params), ensure_ascii=False),
            json.dumps(recipe.output.model_dump(mode="json"), ensure_ascii=False),
            int(recipe.is_dangerous),
            recipe.source_file,
            recipe.updated_at,
        ),
    )


def sync_recipes(conn: sqlite3.Connection, project_id: str) -> int:
    """扫描项目 recipe_dirs 下的 YAML 注册表并同步到 SQLite，返回同步条数。"""
    project = get_project(conn, project_id)
    root = Path(project.root_path).expanduser().resolve()
    files = _recipe_files(root, project.config.discovery.recipe_dirs)
    recipes: list[RecipeOut] = []
    seen_ids: set[str] = set()
    for path in files:
        recipe = _load_recipe(path, root, project_id)
        if recipe.id in seen_ids:
            raise QawError(
                VALIDATION_ERROR,
                f"Recipe id 重复: {recipe.id}",
                {"recipe_id": recipe.id, "file": str(path)},
            )
        seen_ids.add(recipe.id)
        recipes.append(recipe)
    with conn:
        existing = {
            row["id"]
            for row in conn.execute(
                "SELECT id FROM recipes WHERE project_id = ?",
                (project_id,),
            ).fetchall()
        }
        for recipe in recipes:
            _upsert_recipe(conn, recipe)
        for recipe_id in sorted(existing - seen_ids):
            conn.execute(
                "DELETE FROM recipes WHERE project_id = ? AND id = ?",
                (project_id, recipe_id),
            )
    return len(recipes)


def list_recipes(
    conn: sqlite3.Connection,
    project_id: str,
    *,
    category: str = "",
) -> list[RecipeOut]:
    """列出已注册的造数与工具脚本。"""
    clauses = ["project_id = ?"]
    values: list[Any] = [project_id]
    if category.strip():
        clauses.append("category = ?")
        values.append(category.strip())
    rows = conn.execute(
        f"""
        SELECT * FROM recipes
        WHERE {' AND '.join(clauses)}
        ORDER BY name, id
        """,
        values,
    ).fetchall()
    return [_recipe_from_row(row) for row in rows]


def _parameter_type_valid(spec: RecipeParamSpec, value: Any) -> bool:
    if spec.type == "string":
        return isinstance(value, str)
    if spec.type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if spec.type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if spec.type == "boolean":
        return isinstance(value, bool)
    if spec.type == "array":
        return isinstance(value, list)
    return False


def _enum_valid(spec: RecipeParamSpec, value: Any) -> bool:
    if spec.enum is None:
        return True
    if spec.type == "array":
        return all(item in spec.enum for item in value)
    return value in spec.enum


def validate_recipe_params(
    conn: sqlite3.Connection,
    project_id: str,
    recipe_id: str,
    env: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """校验环境白名单与入参 Schema，返回补齐默认值后的干净参数字典。"""
    row = conn.execute(
        "SELECT * FROM recipes WHERE project_id = ? AND id = ?",
        (project_id, recipe_id),
    ).fetchone()
    if row is None:
        raise QawError(
            NOT_FOUND,
            f"Recipe 不存在: {recipe_id}",
            {"project_id": project_id, "recipe_id": recipe_id},
        )
    recipe = _recipe_from_row(row)
    if env not in recipe.allowed_envs:
        raise QawError(
            ENV_FORBIDDEN,
            f"Recipe {recipe_id} 不允许在环境 {env} 执行",
            {
                "recipe_id": recipe_id,
                "env": env,
                "allowed_envs": recipe.allowed_envs,
            },
        )
    specs = {spec.name: spec for spec in recipe.params}
    unknown = sorted(set(params) - set(specs))
    if unknown:
        raise QawError(
            VALIDATION_ERROR,
            f"存在未知参数: {', '.join(unknown)}",
            {"recipe_id": recipe_id, "unknown_params": unknown},
        )
    values: dict[str, Any] = {}
    for name, spec in specs.items():
        if name in params:
            value = params[name]
        elif spec.default is not None:
            value = spec.default
        elif spec.required:
            raise QawError(
                VALIDATION_ERROR,
                f"缺少必填参数: {name}",
                {"recipe_id": recipe_id, "param": name},
            )
        else:
            continue
        if value is None and spec.required:
            raise QawError(
                VALIDATION_ERROR,
                f"必填参数不能为空: {name}",
                {"recipe_id": recipe_id, "param": name},
            )
        if not _parameter_type_valid(spec, value):
            raise QawError(
                VALIDATION_ERROR,
                f"参数 {name} 类型必须为 {spec.type}",
                {"recipe_id": recipe_id, "param": name, "type": spec.type},
            )
        if not _enum_valid(spec, value):
            raise QawError(
                VALIDATION_ERROR,
                f"参数 {name} 的值不在枚举范围内",
                {"recipe_id": recipe_id, "param": name, "enum": spec.enum},
            )
        if (
            spec.min is not None
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value < spec.min
        ):
            raise QawError(
                VALIDATION_ERROR,
                f"参数 {name} 不能小于 {spec.min}",
                {"recipe_id": recipe_id, "param": name, "min": spec.min},
            )
        if (
            spec.max is not None
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
            and value > spec.max
        ):
            raise QawError(
                VALIDATION_ERROR,
                f"参数 {name} 不能大于 {spec.max}",
                {"recipe_id": recipe_id, "param": name, "max": spec.max},
            )
        values[name] = value
    return values
