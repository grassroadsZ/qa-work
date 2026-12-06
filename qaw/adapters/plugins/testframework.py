"""TestFramework 专属适配器：双产品环境隔离与框架质量参数。"""

from __future__ import annotations

from pathlib import Path

from qaw.adapters.generic_pytest import GenericPytestAdapter
from qaw.core.errors import ENV_FORBIDDEN, VALIDATION_ERROR, QawError
from qaw.models import (
    DiscoveryConfig,
    EnvironmentConfig,
    GateConfig,
    ProjectConfig,
    PytestRunRequest,
)

_PRODUCT_ENVS = {"vonci": "test", "maslow": "maslow"}
_MANAGED_OPTIONS = ("--env", "--case-style", "--assertion-guard")
_REQUIRED_PATHS = (
    "cases/vonci",
    "cases/maslow",
    "cases/catalog.yaml",
    "config/test.yaml",
    "config/maslow.yaml",
)


def _without_managed_options(argv: list[str]) -> list[str]:
    cleaned: list[str] = []
    index = 0
    while index < len(argv):
        value = argv[index]
        option = value.split("=", 1)[0]
        if option in _MANAGED_OPTIONS:
            index += 1 if "=" in value else 2
            continue
        cleaned.append(value)
        index += 1
    return cleaned


def _target_product(target: str) -> str:
    path_part = target.split("::", 1)[0].strip().replace("\\", "/")
    while path_part.startswith("./"):
        path_part = path_part[2:]
    path = Path(path_part)
    parts = path.parts
    if (
        not path_part
        or path.is_absolute()
        or ".." in parts
        or len(parts) < 2
        or parts[0] != "cases"
        or parts[1] not in _PRODUCT_ENVS
    ):
        raise QawError(
            VALIDATION_ERROR,
            "TestFramework 执行目标必须位于 cases/vonci 或 cases/maslow 下，禁止混跑整个 cases/",
            {"target": target, "allowed_products": sorted(_PRODUCT_ENVS)},
        )
    return parts[1]


def default_project_config() -> ProjectConfig:
    """返回与 TestFramework 当前目录约定匹配的默认项目配置。"""
    return ProjectConfig(
        id="testframework",
        name="TestFramework 双产品回归",
        adapter="testframework",
        python_bin=".venv/bin/python",
        discovery=DiscoveryConfig(
            case_dirs=["cases/vonci", "cases/maslow"],
            capability_dirs=["services", "apis"],
            recipe_dirs=[],
            catalog_file="cases/catalog.yaml",
        ),
        environments={
            "test": EnvironmentConfig(
                default_exclude_markers=["ui", "defect"],
                allow_write=True,
            ),
            "maslow": EnvironmentConfig(
                default_exclude_markers=["ui", "defect"],
                allow_write=True,
            ),
        },
        gates=GateConfig(),
    )


class TestFrameworkAdapter(GenericPytestAdapter):
    """把 TestFramework 的双产品树和 pytest 参数固化在适配器边界内。"""

    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
        errors = super().validate_project(root, config)
        resolved_root = root.expanduser().resolve()
        for relative in _REQUIRED_PATHS:
            if not (resolved_root / relative).exists():
                errors.append(f"TestFramework 缺少约定路径: {relative}")
        return errors

    def build_pytest_command(
        self,
        root: Path,
        config: ProjectConfig,
        req: PytestRunRequest,
    ) -> list[str]:
        if not req.targets:
            raise QawError(
                VALIDATION_ERROR,
                "TestFramework 必须选择具体产品目录或 nodeid，禁止直接运行整个 cases/",
                {"allowed_products": sorted(_PRODUCT_ENVS)},
            )
        products = {_target_product(target) for target in req.targets}
        if len(products) != 1:
            raise QawError(
                ENV_FORBIDDEN,
                "Vonci 与 Maslow 用例禁止混跑，请按产品分别入队",
                {"targets": req.targets, "products": sorted(products)},
            )
        product = next(iter(products))
        expected_env = _PRODUCT_ENVS[product]
        if req.env != expected_env:
            raise QawError(
                ENV_FORBIDDEN,
                f"{product} 用例只能使用 {expected_env} 环境，当前请求为 {req.env}",
                {
                    "product": product,
                    "requested_env": req.env,
                    "expected_env": expected_env,
                },
            )

        command = super().build_pytest_command(root, config, req)
        command = _without_managed_options(command)
        command.extend(
            [
                f"--env={expected_env}",
                "--case-style=error",
                "--assertion-guard=error",
            ]
        )
        return command
