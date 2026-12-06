"""造数与工具中心页面：分类、参数表单与执行。"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from qaw.core import NOT_FOUND, VALIDATION_ERROR, QawError, recipe_service, runner_service
from qaw.interfaces.web.common import (
    DbConn,
    current_operator,
    render_page,
    resolve_project,
)
from qaw.models import RecipeOut, RecipeParamSpec

router = APIRouter(prefix="/recipes", tags=["recipes"])


def _group_by_category(recipes: list[RecipeOut]) -> dict[str, list[RecipeOut]]:
    groups: dict[str, list[RecipeOut]] = {}
    for recipe in recipes:
        groups.setdefault(recipe.category, []).append(recipe)
    return groups


def _find_recipe(conn: sqlite3.Connection, project_id: str, recipe_id: str) -> RecipeOut:
    for recipe in recipe_service.list_recipes(conn, project_id):
        if recipe.id == recipe_id:
            return recipe
    raise QawError(
        NOT_FOUND,
        f"Recipe 不存在: {recipe_id}",
        {"project_id": project_id, "recipe_id": recipe_id},
    )


def _coerce_param(spec: RecipeParamSpec, raw_values: list[str]) -> Any:
    if spec.type == "array":
        values = [value for value in raw_values if value != ""]
        if len(values) == 1 and "," in values[0]:
            values = [part.strip() for part in values[0].split(",") if part.strip()]
        return values
    raw = next((value for value in raw_values if value != ""), None)
    if spec.type == "boolean":
        return raw in {"true", "on", "1"}
    if raw is None:
        return None
    if spec.type == "integer":
        try:
            return int(raw)
        except ValueError as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"参数 {spec.name} 必须是整数",
                {"param": spec.name},
            ) from exc
    if spec.type == "number":
        try:
            return float(raw)
        except ValueError as exc:
            raise QawError(
                VALIDATION_ERROR,
                f"参数 {spec.name} 必须是数字",
                {"param": spec.name},
            ) from exc
    return raw


@router.get("", response_class=HTMLResponse)
def recipes_page(
    request: Request,
    conn: DbConn,
    category: str = "",
) -> HTMLResponse:
    project = resolve_project(conn, request)
    recipes = (
        recipe_service.list_recipes(conn, project.id, category=category) if project else []
    )
    return render_page(
        request,
        conn,
        "recipes.html",
        current_project=project,
        recipes=recipes,
        groups=_group_by_category(recipes),
        category=category,
        synced=request.query_params.get("synced", ""),
    )


@router.post("/sync")
def sync_recipe_registry(
    request: Request,
    conn: DbConn,
) -> RedirectResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    count = recipe_service.sync_recipes(conn, project.id)
    return RedirectResponse(f"/recipes?synced={count}", status_code=303)


@router.get("/{recipe_id}", response_class=HTMLResponse)
def recipe_detail(
    request: Request,
    recipe_id: str,
    conn: DbConn,
) -> HTMLResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    recipe = _find_recipe(conn, project.id, recipe_id)
    return render_page(
        request,
        conn,
        "recipe_detail.html",
        current_project=project,
        recipe=recipe,
        envs=recipe.allowed_envs,
    )


@router.post("/{recipe_id}/run")
async def run_recipe(
    request: Request,
    recipe_id: str,
    conn: DbConn,
) -> RedirectResponse:
    project = resolve_project(conn, request)
    if project is None:
        raise QawError(VALIDATION_ERROR, "尚未挂载任何项目，请先执行 qaw project add")
    recipe = _find_recipe(conn, project.id, recipe_id)
    form = await request.form()
    env = str(form.get("env") or (recipe.allowed_envs[0] if recipe.allowed_envs else "")).strip()
    if not env:
        raise QawError(VALIDATION_ERROR, "Recipe 未配置允许环境，无法执行")
    params: dict[str, Any] = {}
    for spec in recipe.params:
        value = _coerce_param(spec, form.getlist(spec.name))
        if value is None:
            continue
        params[spec.name] = value
    confirmed = str(form.get("confirmed", "")).lower() in {"1", "true", "on"}
    run = runner_service.enqueue_recipe_run(
        conn,
        project.id,
        recipe_id=recipe.id,
        env=env,
        params=params,
        operator=current_operator(request),
        confirmed=confirmed,
    )
    return RedirectResponse(f"/runs/{run.id}", status_code=303)
