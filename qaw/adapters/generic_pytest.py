"""通用 pytest 仓库 AST 适配器。"""

from __future__ import annotations

import ast
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import yaml

from qaw.adapters.base import SyncResult
from qaw.core.errors import ADAPTER_ERROR, ENV_FORBIDDEN, QawError
from qaw.core.proc_env import sanitized_child_env
from qaw.core.redact import redact_text
from qaw.models import (
    CapabilityOut,
    CaseAssertion,
    CaseItem,
    GateCheckItem,
    GateErrorItem,
    GateReport,
    ProjectConfig,
    PytestRunRequest,
)

_MARKER_PREFIXES = (("pytest", "mark"), ("mark",))
_NON_BUSINESS_MARKERS = frozenset(
    {"parametrize", "usefixtures", "filterwarnings", "skip", "skipif", "xfail", "tryfirst", "trylast"}
)
_API_PATH_RE = re.compile(r"/api(?:/[A-Za-z0-9_\-${}.:]+)+")
_WRITE_NAME_TOKENS = frozenset(
    {
        "create",
        "update",
        "delete",
        "save",
        "withdraw",
        "transfer",
        "recharge",
        "submit",
        "insert",
        "remove",
        "approve",
        "confirm",
        "cancel",
        "pay",
        "send",
        "post",
        "put",
        "patch",
    }
)
_RUFF_LINE_RE = re.compile(r"^(.*?):(\d+):(\d+): ([A-Z]+\d+) (.*)$")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _relative_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _resolve_config_path(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def _iter_python_files(root: Path, directories: list[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for directory in directories:
        base = _resolve_config_path(root, directory)
        if not base.is_dir():
            continue
        candidates = [base] if base.is_file() else base.rglob("*.py")
        for path in candidates:
            if "__pycache__" in path.parts or not path.is_file():
                continue
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(resolved)
    return sorted(files)


def iter_case_files(root: Path, config: ProjectConfig) -> list[Path]:
    """递归发现配置目录内全部 test_*.py 文件。"""
    return [
        path
        for path in _iter_python_files(root, config.discovery.case_dirs)
        if path.name.startswith("test_")
    ]


def load_module_catalog(root: Path, config: ProjectConfig) -> dict[str, str]:
    catalog_file = config.discovery.catalog_file
    if not catalog_file:
        return {}
    path = _resolve_config_path(root, catalog_file)
    if not path.exists():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise QawError(
            ADAPTER_ERROR,
            f"目录映射文件解析失败: {catalog_file}",
            {"error": str(exc)},
        ) from exc
    if not isinstance(data, dict):
        raise QawError(
            ADAPTER_ERROR,
            f"目录映射文件必须为对象: {catalog_file}",
        )
    return {str(key).strip("/"): str(value) for key, value in data.items()}


def _module_label(module_path: str, catalog: dict[str, str]) -> str:
    matches = [
        (key, label)
        for key, label in catalog.items()
        if module_path == key or module_path.startswith(f"{key}/")
    ]
    if not matches:
        return ""
    return max(matches, key=lambda item: len(item[0]))[1]


def _docstring(node: ast.AST) -> str:
    value = ast.get_docstring(node, clean=True)
    return value or ""


def _docstring_title(node: ast.AST) -> str:
    first_line = _docstring(node).strip().splitlines()[0].strip() if _docstring(node).strip() else ""
    return first_line


def _extract_section(text: str, heading: str) -> str:
    lines = text.splitlines()
    values: list[str] = []
    collecting = False
    for raw_line in lines:
        line = raw_line.strip()
        for candidate in ("预期结果：", "预期结果:", "备注：", "备注:"):
            if line.startswith(candidate):
                if collecting:
                    return "\n".join(values).strip()
                collecting = candidate == heading or candidate.rstrip(":：") == heading.rstrip(":：")
                line = line[len(candidate) :].strip()
                break
        if collecting:
            if line:
                values.append(line)
            elif values:
                return "\n".join(values).strip()
    return "\n".join(values).strip()


def _marker_name(node: ast.expr) -> str:
    target = node.func if isinstance(node, ast.Call) else node
    parts: list[str] = []
    while isinstance(target, ast.Attribute):
        parts.append(target.attr)
        target = target.value
    if isinstance(target, ast.Name):
        parts.append(target.id)
    parts.reverse()
    if tuple(parts[:2]) == ("pytest", "mark") and len(parts) >= 3:
        return parts[2]
    if parts and parts[0] == "mark" and len(parts) >= 2:
        return parts[1]
    return ""


def _business_markers(nodes: list[ast.expr]) -> list[str]:
    return [
        marker
        for node in nodes
        if (marker := _marker_name(node)) and marker not in _NON_BUSINESS_MARKERS
    ]


def _scope_markers(node: ast.Module | ast.ClassDef) -> list[str]:
    markers = _business_markers(node.decorator_list) if isinstance(node, ast.ClassDef) else []
    for statement in node.body:
        if isinstance(statement, ast.Assign):
            targets, value = statement.targets, statement.value
        elif isinstance(statement, ast.AnnAssign):
            targets, value = [statement.target], statement.value
        else:
            continue
        if value is not None and any(
            isinstance(target, ast.Name) and target.id == "pytestmark" for target in targets
        ):
            values = value.elts if isinstance(value, (ast.List, ast.Tuple)) else [value]
            markers.extend(_business_markers(values))
    return markers


def _fixture_names(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    arguments = [
        *node.args.posonlyargs,
        *node.args.args,
        *node.args.kwonlyargs,
    ]
    return [arg.arg for arg in arguments if arg.arg not in {"self", "cls"}]


def _called_methods(node: ast.AST) -> list[str]:
    found: list[str] = []
    for child in ast.walk(node):
        if not isinstance(child, ast.Call):
            continue
        if isinstance(child.func, ast.Name):
            found.append(child.func.id)
        elif isinstance(child.func, ast.Attribute):
            found.append(ast.unparse(child.func))
        else:
            found.append(ast.unparse(child.func))
    return list(dict.fromkeys(item for item in found if item))


def _assertions(node: ast.AST) -> list[CaseAssertion]:
    found: list[CaseAssertion] = []
    for child in ast.walk(node):
        if not isinstance(child, ast.Assert):
            continue
        message = ""
        if child.msg is not None:
            message = ast.unparse(child.msg)
            if isinstance(child.msg, ast.Constant) and isinstance(child.msg.value, str):
                message = child.msg.value
        found.append(CaseAssertion(expr=ast.unparse(child.test), message=message))
    return found


def _linked_endpoints(node: ast.AST) -> list[str]:
    found: list[str] = []
    for child in ast.walk(node):
        if not isinstance(child, ast.Constant) or not isinstance(child.value, str):
            continue
        for match in _API_PATH_RE.findall(child.value):
            path = match.rstrip(".,;:)\"'")
            if path and path not in found:
                found.append(path)
    return found


def _iter_test_functions(
    node: ast.Module | ast.ClassDef,
    class_prefix: tuple[str, ...] = (),
    inherited_markers: tuple[str, ...] = (),
):
    markers = (*inherited_markers, *_scope_markers(node))
    for child in node.body:
        if isinstance(child, ast.ClassDef):
            prefix = (*class_prefix, child.name)
            yield from _iter_test_functions(child, prefix, markers)
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name.startswith("test_"):
            yield child, (*class_prefix, child.name), [*markers, *_business_markers(child.decorator_list)]


def _module_path(file_path: str) -> str:
    parent = Path(file_path).parent.as_posix()
    return "" if parent == "." else parent


def _scan_case_file(
    path: Path,
    root: Path,
    config: ProjectConfig,
    catalog: dict[str, str],
) -> list[CaseItem]:
    relative = _relative_posix(path, root)
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=relative)
    except (OSError, SyntaxError) as exc:
        raise QawError(
            ADAPTER_ERROR,
            f"测试文件 AST 解析失败: {relative}",
            {"error": str(exc)},
        ) from exc
    module_path = _module_path(relative)
    file_hash = _sha256(path)
    updated_at = _now()
    cases: list[CaseItem] = []
    for node, qualname, markers in _iter_test_functions(tree):
        doc = _docstring(node)
        title = _docstring_title(node) or node.name
        nodeid = f"{relative}::{ '::'.join(qualname) }"
        cases.append(
            CaseItem(
                id=f"{config.id}::{nodeid}",
                project_id=config.id,
                nodeid=nodeid,
                file_path=relative,
                line_no=node.lineno,
                module_path=module_path,
                module_label=_module_label(module_path, catalog),
                title=title,
                expected=_extract_section(doc, "预期结果："),
                notes=_extract_section(doc, "备注："),
                markers=list(dict.fromkeys(markers)),
                fixtures=_fixture_names(node),
                called_methods=_called_methods(node),
                assertions=_assertions(node),
                linked_endpoints=_linked_endpoints(node),
                file_sha256=file_hash,
                updated_at=updated_at,
            )
        )
    return sorted(cases, key=lambda item: item.line_no)


def _is_fixture(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for decorator in node.decorator_list:
        name = _marker_name(decorator) if isinstance(decorator, ast.Call) else ""
        if name == "fixture":
            return True
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if isinstance(target, ast.Name) and target.id == "fixture":
            return True
        if isinstance(target, ast.Attribute) and ast.unparse(target) in {"pytest.fixture", "fixture"}:
            return True
    return False


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    return f"({ast.unparse(node.args)})"


def _is_write_op(name: str) -> bool:
    tokens = set(re.split(r"[^a-z0-9]+", name.lower()))
    return bool(tokens & _WRITE_NAME_TOKENS)


def _module_name(file_path: str) -> str:
    return file_path.removesuffix(".py").replace("/", ".")


def _capability(
    config: ProjectConfig,
    file_path: str,
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    symbol_name: str,
    kind: str,
) -> CapabilityOut:
    module_name = _module_name(file_path)
    return CapabilityOut(
        id=f"{config.id}:{module_name}.{symbol_name}",
        project_id=config.id,
        kind=kind,
        module_name=module_name,
        symbol_name=symbol_name,
        signature=_signature(node),
        summary=_docstring_title(node),
        file_path=file_path,
        line_no=node.lineno,
        is_write_op=_is_write_op(node.name),
        updated_at=_now(),
    )


def _scan_capability_file(path: Path, root: Path, config: ProjectConfig) -> list[CapabilityOut]:
    relative = _relative_posix(path, root)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
    except (OSError, SyntaxError) as exc:
        raise QawError(
            ADAPTER_ERROR,
            f"能力文件 AST 解析失败: {relative}",
            {"error": str(exc)},
        ) from exc
    capabilities: list[CapabilityOut] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            kind = "fixture" if _is_fixture(node) else "helper_primitive"
            capabilities.append(_capability(config, relative, node, node.name, kind))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            for child in node.body:
                if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if child.name.startswith("_"):
                    continue
                kind = "fixture" if _is_fixture(child) else "service_method"
                capabilities.append(
                    _capability(
                        config,
                        relative,
                        child,
                        f"{node.name}.{child.name}",
                        kind,
                    )
                )
    return capabilities


def _resolve_executable(root: Path, python_bin: str) -> str | None:
    value = Path(python_bin).expanduser()
    candidate = value if value.is_absolute() else root / value
    if candidate.is_file():
        # 注意不要用 Path.resolve()：.venv/bin/python 通常是指向系统 Python
        # 的符号链接，resolve 后会变成 /usr/bin/python3.12，丢了 venv 上下文
        # （sys.prefix 变成 /usr），导致 pytest 等 venv 依赖找不到。
        # 只做词法上的绝对化，保留符号链接本身。
        return os.path.abspath(candidate)
    if len(value.parts) > 1 or "/" in python_bin or "\\" in python_bin:
        return None
    return shutil.which(python_bin)


def _resolve_project_python(root: Path, python_bin: str) -> str:
    """门禁用的项目 Python 解释器：路径型配置优先解析为项目内的解释器。

    - ``.venv/bin/python`` / 绝对路径这类带目录的配置：解析为项目内的
      解释器（如 TestFramework 的独立 .venv），解析不到时回退到工作台
      自身的 ``sys.executable``；
    - ``python3`` 这类裸名配置：直接用工作台自身的 ``sys.executable``。
      裸名经 ``shutil.which`` 常会命中系统 Python（如 ``/usr/bin/python3``），
      那里往往没有 pytest，而工作台 venv 里一定有。
    """
    value = Path(python_bin).expanduser()
    if len(value.parts) > 1 or "/" in python_bin or "\\" in python_bin:
        return _resolve_executable(root, python_bin) or sys.executable
    return sys.executable


def _gate_error(
    gates: list[GateCheckItem],
    name: str,
    rule: str,
    message: str,
    line: int | None = None,
) -> None:
    gate = next(item for item in gates if item.name == name)
    gate.passed = False
    gate.errors.append(GateErrorItem(line=line, rule=rule, message=message))


def _ruff_executable(root: Path) -> str | None:
    candidates = [
        os.environ.get("QAW_RUFF_BIN"),
        shutil.which("ruff"),
        str(Path(sys.executable).with_name("ruff")),
        str(root / ".venv" / "bin" / "ruff"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def _run_process(argv: list[str], cwd: Path, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            argv,
            cwd=cwd,
            env=sanitized_child_env(),
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise QawError(ADAPTER_ERROR, f"可执行文件不存在: {argv[0]}", {"error": str(exc)}) from exc
    except subprocess.TimeoutExpired as exc:
        raise QawError(ADAPTER_ERROR, f"子进程执行超时: {argv[0]}", {"timeout": timeout}) from exc


def _write_gate_files(base: Path, files: dict[str, str]) -> tuple[list[Path], list[GateErrorItem]]:
    written: list[Path] = []
    errors: list[GateErrorItem] = []
    for raw_path, content in files.items():
        relative = Path(raw_path)
        if relative.is_absolute() or ".." in relative.parts:
            errors.append(
                GateErrorItem(
                    rule="invalid_path",
                    message=f"生成文件路径必须位于临时沙箱内: {raw_path}",
                )
            )
            continue
        target = base / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(target)
    return written, errors


def _has_assertion(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            return True
        if isinstance(child, ast.Call) and ast.unparse(child.func) in {"pytest.raises", "raises"}:
            return True
    return False


def _ast_guard(files: dict[str, str], config: ProjectConfig) -> list[GateErrorItem]:
    errors: list[GateErrorItem] = []
    for file_path, content in files.items():
        try:
            tree = ast.parse(content, filename=file_path)
        except SyntaxError as exc:
            errors.append(
                GateErrorItem(
                    line=exc.lineno,
                    rule="syntax_error",
                    message=f"{file_path}: {exc.msg}",
                )
            )
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                errors.append(
                    GateErrorItem(
                        line=node.lineno,
                        rule="forbid_empty_except",
                        message="禁止空 except: pass，异常必须处理或向上抛出",
                    )
                )
            if not isinstance(node, ast.Call):
                continue
            if config.gates.forbid_raw_sleep and ast.unparse(node.func) == "time.sleep":
                errors.append(
                    GateErrorItem(
                        line=node.lineno,
                        rule="forbid_raw_sleep",
                        message="禁止在用例中直接调用 time.sleep，请改用 wait_until",
                    )
                )
        for test_node, _, _ in _iter_test_functions(tree):
            if config.gates.require_docstring_title and not _docstring_title(test_node):
                errors.append(
                    GateErrorItem(
                        line=test_node.lineno,
                        rule="require_docstring_title",
                        message=f"用例 {test_node.name} 缺少 docstring 中文首行标题",
                    )
                )
            if config.gates.require_assertion and not _has_assertion(test_node):
                errors.append(
                    GateErrorItem(
                        line=test_node.lineno,
                        rule="require_assertion",
                        message=f"用例 {test_node.name} 缺少断言",
                    )
                )
    return errors


class GenericPytestAdapter:
    """原位挂载任意 pytest 仓库的通用适配器。"""

    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
        errors: list[str] = []
        root = root.expanduser().resolve()
        if not root.exists():
            errors.append(f"项目路径不存在: {root}")
        elif not root.is_dir():
            errors.append(f"项目路径不是目录: {root}")
        if errors:
            return errors

        python_bin = _resolve_executable(root, config.python_bin)
        if not python_bin:
            errors.append(f"Python 解释器不可用: {config.python_bin}")

        directory_values = {
            "case_dirs": config.discovery.case_dirs,
            "capability_dirs": config.discovery.capability_dirs,
            "recipe_dirs": config.discovery.recipe_dirs,
        }
        for field_name, values in directory_values.items():
            existing_count = 0
            for value in values:
                path = _resolve_config_path(root, value)
                try:
                    path.relative_to(root)
                except ValueError:
                    errors.append(f"{field_name} 配置路径越出项目根目录: {value}")
                    continue
                if path.is_dir():
                    existing_count += 1
                elif path.exists():
                    errors.append(f"{field_name} 配置路径不是目录: {value}")
            if values and existing_count == 0:
                errors.append(f"{field_name} 配置目录均不存在")

        if config.discovery.catalog_file:
            path = _resolve_config_path(root, config.discovery.catalog_file)
            try:
                path.relative_to(root)
            except ValueError:
                errors.append(f"catalog_file 配置路径越出项目根目录: {config.discovery.catalog_file}")
            else:
                if not path.is_file():
                    errors.append(f"catalog_file 配置文件不存在: {config.discovery.catalog_file}")
        return errors

    def scan_cases(
        self,
        root: Path,
        config: ProjectConfig,
        known_hashes: dict[str, str],
    ) -> list[CaseItem]:
        root = root.expanduser().resolve()
        cases: list[CaseItem] = []
        catalog = load_module_catalog(root, config)
        for path in iter_case_files(root, config):
            relative = _relative_posix(path, root)
            current_hash = _sha256(path)
            known = known_hashes.get(relative) or known_hashes.get(str(path))
            if known == current_hash:
                continue
            cases.extend(_scan_case_file(path, root, config, catalog))
        return cases

    def scan_capabilities(self, root: Path, config: ProjectConfig) -> list[CapabilityOut]:
        root = root.expanduser().resolve()
        capabilities: list[CapabilityOut] = []
        for path in _iter_python_files(root, config.discovery.capability_dirs):
            capabilities.extend(_scan_capability_file(path, root, config))
        return sorted(capabilities, key=lambda item: (item.file_path, item.line_no))

    def build_pytest_command(
        self,
        root: Path,
        config: ProjectConfig,
        req: PytestRunRequest,
    ) -> list[str]:
        environment = config.environments.get(req.env)
        if environment is None:
            raise QawError(
                ENV_FORBIDDEN,
                f"环境 {req.env} 未在项目配置中声明",
                {"env": req.env},
            )
        targets = req.targets or list(config.discovery.case_dirs)
        command = [config.python_bin, "-m", "pytest", *targets]
        command.extend(environment.pytest_args)

        exclusions = " and ".join(f"not {marker}" for marker in environment.default_exclude_markers)
        marker_expr = req.markers.strip()
        if exclusions and marker_expr:
            marker_expr = f"({marker_expr}) and {exclusions}"
        elif exclusions:
            marker_expr = exclusions
        if marker_expr:
            command.extend(["-m", marker_expr])
        command.extend(environment.parallel_args)
        command.extend(req.extra_args)
        return command

    def run_quality_gates(
        self,
        root: Path,
        config: ProjectConfig,
        files: dict[str, str],
    ) -> GateReport:
        gates = [
            GateCheckItem(name="ruff", passed=True),
            GateCheckItem(name="ast_guard", passed=True),
            GateCheckItem(name="pytest_collect", passed=True),
            GateCheckItem(name="smoke_run", passed=None),
        ]
        root = root.expanduser().resolve()
        with tempfile.TemporaryDirectory(prefix="qaw-gate-") as temp_dir:
            base = Path(temp_dir)
            written, path_errors = _write_gate_files(base, files)
            for error in path_errors:
                _gate_error(gates, "ruff", error.rule, error.message, error.line)
                _gate_error(gates, "ast_guard", error.rule, error.message, error.line)

            if config.gates.ruff_enabled and written:
                ruff = _ruff_executable(root)
                if not ruff:
                    _gate_error(
                        gates,
                        "ruff",
                        "ruff_unavailable",
                        "未找到 ruff 可执行文件，无法执行静态风格门禁",
                    )
                else:
                    completed = _run_process([ruff, "check", *[str(path) for path in written]], cwd=root)
                    if completed.returncode != 0:
                        output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)
                        parsed = False
                        for line in output.splitlines():
                            match = _RUFF_LINE_RE.match(redact_text(line))
                            if not match:
                                continue
                            parsed = True
                            _gate_error(
                                gates,
                                "ruff",
                                match.group(4),
                                match.group(5),
                                int(match.group(2)),
                            )
                        if not parsed:
                            _gate_error(
                                gates,
                                "ruff",
                                "ruff_failed",
                                redact_text(output.strip() or "ruff 检查失败"),
                            )

            ast_errors = _ast_guard(files, config)
            for error in ast_errors:
                _gate_error(gates, "ast_guard", error.rule, error.message, error.line)

            if config.gates.collect_only and written:
                # 与 smoke 门禁一致：用被测项目配置的 Python 解释器收集，
                # 不用工作台自身的 sys.executable，否则独立 .venv 项目
                # 会因缺第三方依赖而收集失败。
                # 优先用项目配置的解释器（见 _resolve_project_python）。
                collect_python = _resolve_project_python(root, config.python_bin)
                completed = _run_process(
                    [
                        collect_python,
                        "-m",
                        "pytest",
                        str(base),
                        "--collect-only",
                        "-q",
                    ],
                    cwd=root,
                )
                if completed.returncode != 0:
                    output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)
                    _gate_error(
                        gates,
                        "pytest_collect",
                        "pytest_collect_failed",
                        redact_text(output.strip() or "pytest 收集失败"),
                    )

        blocking = [gate.passed is False for gate in gates]
        return GateReport(passed=not any(blocking), gates=gates)

    def sync_api_code(
        self,
        root: Path,
        config: ProjectConfig,
        snapshot_path: Path,
    ) -> SyncResult:
        return SyncResult(status="skipped", message="GenericPytestAdapter 不执行接口代码同步")
