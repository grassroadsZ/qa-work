"""BuiltinScaffoldAdapter：无框架新项目极简脚手架（Phase 2A）。

为空目录一键生成可直接跑通的最小 pytest 项目：``.qaw/project.yaml``
+ 目录中文映射 + 首条用例 + 一个公开示例 Service 方法。生成后复用
``GenericPytestAdapter`` 的 AST 扫描、能力索引与 4 道门禁，不另起一套
执行逻辑。

脚手架只写目标项目目录内的新文件；已存在的文件一律不覆盖。
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from qaw.adapters.generic_pytest import GenericPytestAdapter, _resolve_executable
from qaw.core.errors import VALIDATION_ERROR, QawError
from qaw.models import DiscoveryConfig, EnvironmentConfig, GateConfig, ProjectConfig

_SCAFFOLD_FILES: dict[str, str] = {
    ".qaw/catalog.yaml": "tests: 测试\nservices: 业务服务\n",
    "tests/test_smoke.py": '''"""脚手架首条用例。"""

from __future__ import annotations

import pytest


@pytest.mark.smoke
def test_scaffold_smoke() -> None:
    """脚手架首条用例应通过。

    预期结果：1 + 1 应等于 2。
    """
    assert 1 + 1 == 2, "脚手架首条用例应通过"
''',
    "services/__init__.py": "",
    "services/demo_service.py": '''"""演示业务服务（脚手架示例能力）。"""

from __future__ import annotations


class DemoService:
    """演示业务封装。"""

    def greet(self, name: str) -> str:
        """返回问候语。"""
        return f"你好，{name}"
''',
    "README.md": """# 脚手架项目

由 QAWorkbench 内置脚手架（`builtin_scaffold`）生成的新项目最小骨架。

```bash
python -m pytest tests/test_smoke.py -q
```

- 用例在 `tests/` 下，能力（可复用方法）在 `services/` 下。
- 项目配置见 `.qaw/project.yaml`，目录中文映射见 `.qaw/catalog.yaml`。
""",
}


def slugify(value: str) -> str:
    """把目录名/项目名转成稳定的项目 id（小写 + 连字符）。"""
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "project"


def default_project_config(project_id: str, name: str) -> ProjectConfig:
    """返回与脚手架目录约定匹配的默认项目配置。"""
    return ProjectConfig(
        id=project_id,
        name=name,
        adapter="builtin_scaffold",
        python_bin="python3",
        discovery=DiscoveryConfig(
            case_dirs=["tests"],
            capability_dirs=["services"],
            recipe_dirs=[".qaw/recipes"],
            catalog_file=".qaw/catalog.yaml",
        ),
        environments={"test": EnvironmentConfig(allow_write=True)},
        gates=GateConfig(),
    )


def _project_yaml_text(config: ProjectConfig) -> str:
    payload = {
        "project": {
            "id": config.id,
            "name": config.name,
            "adapter": "builtin_scaffold",
            "python_bin": config.python_bin,
        },
        "discovery": {
            "case_dirs": config.discovery.case_dirs,
            "capability_dirs": config.discovery.capability_dirs,
            "recipe_dirs": config.discovery.recipe_dirs,
            "catalog_file": config.discovery.catalog_file,
        },
        "environments": {
            "test": {
                "pytest_args": [],
                "default_exclude_markers": ["ui", "defect"],
                "parallel_args": [],
                "allow_write": True,
            }
        },
        "gates": {
            "ruff_enabled": True,
            "collect_only": True,
            "forbid_raw_sleep": True,
            "require_docstring_title": True,
            "require_assertion": True,
        },
    }
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)


def create_scaffold(root: Path, config: ProjectConfig) -> list[str]:
    """在 ``root`` 下写入脚手架文件，返回实际写入的相对路径列表。

    已存在的文件不覆盖；``.qaw/project.yaml`` 已存在时直接拒绝，避免
    覆盖已有项目配置。
    """
    root = root.expanduser().resolve()
    config_path = root / ".qaw" / "project.yaml"
    if config_path.is_file():
        raise QawError(VALIDATION_ERROR, f"目录已有项目配置，无法重复初始化脚手架: {config_path}")
    written: list[str] = []
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(_project_yaml_text(config), encoding="utf-8")
    written.append(".qaw/project.yaml")
    for relative, content in _SCAFFOLD_FILES.items():
        target = root / relative
        if target.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(relative)
    return written


class BuiltinScaffoldAdapter(GenericPytestAdapter):
    """新项目脚手架适配器：扫描/门禁/执行全部复用通用 pytest 适配器。

    仅放宽 ``validate_project``：脚手架项目在初始化瞬间可能还没有
    ``tests/`` / ``services/`` 目录，缺目录不视为不可用。
    """

    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
        errors: list[str] = []
        root = root.expanduser().resolve()
        if not root.exists():
            errors.append(f"项目路径不存在: {root}")
            return errors
        if not root.is_dir():
            errors.append(f"项目路径不是目录: {root}")
            return errors
        if not _resolve_executable(root, config.python_bin):
            errors.append(f"Python 解释器不可用: {config.python_bin}")
        return errors
