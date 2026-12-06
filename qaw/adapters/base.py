"""项目适配器协议（ProjectAdapter）与供联调使用的 FakeProjectAdapter。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from qaw.models import (
    CapabilityOut,
    CaseItem,
    GateCheckItem,
    GateReport,
    ProjectConfig,
    PytestRunRequest,
)


@dataclass(frozen=True)
class SyncResult:
    status: str  # synced | skipped | failed
    message: str = ""
    changed_files: list[str] = field(default_factory=list)


@runtime_checkable
class ProjectAdapter(Protocol):
    """隔离具体测试仓库差异的统一适配器契约（泳道 A 实现，泳道 B/C 仅依赖此接口）。"""

    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
        """校验仓库路径、Python 解释器、目录配置是否可用，返回错误列表。"""
        ...

    def scan_cases(
        self,
        root: Path,
        config: ProjectConfig,
        known_hashes: dict[str, str],
    ) -> list[CaseItem]:
        """基于 AST 增量扫描测试文件，提取中文标题、预期、marker、fixture、调用链与断言。"""
        ...

    def scan_capabilities(self, root: Path, config: ProjectConfig) -> list[CapabilityOut]:
        """扫描 services/、apis/、helpers/ 中的可复用方法签名与中文注释。"""
        ...

    def build_pytest_command(
        self,
        root: Path,
        config: ProjectConfig,
        req: PytestRunRequest,
    ) -> list[str]:
        """按环境安全规则拼装 pytest 命令（返回 argv 列表，禁止拼接 shell 字符串）。"""
        ...

    def run_quality_gates(
        self,
        root: Path,
        config: ProjectConfig,
        files: dict[str, str],
    ) -> GateReport:
        """执行 4 道机械质量门禁：ruff -> ast_guard -> pytest_collect -> 可选 smoke_run。"""
        ...

    def sync_api_code(
        self,
        root: Path,
        config: ProjectConfig,
        snapshot_path: Path,
    ) -> SyncResult:
        """可选：将 OpenAPI 快照同步到目标仓库代码层，不支持时返回 skipped。"""
        ...


class FakeProjectAdapter:
    """供泳道 B/C 独立单测与前期联调使用的内存测试桩。"""

    def __init__(
        self,
        cases: list[CaseItem] | None = None,
        capabilities: list[CapabilityOut] | None = None,
        gate_passed: bool = True,
    ) -> None:
        self._cases = list(cases or [])
        self._capabilities = list(capabilities or [])
        self._gate_passed = gate_passed

    def validate_project(self, root: Path, config: ProjectConfig) -> list[str]:
        return [] if root.exists() else [f"项目路径不存在: {root}"]

    def scan_cases(
        self,
        root: Path,
        config: ProjectConfig,
        known_hashes: dict[str, str],
    ) -> list[CaseItem]:
        return list(self._cases)

    def scan_capabilities(self, root: Path, config: ProjectConfig) -> list[CapabilityOut]:
        return list(self._capabilities)

    def build_pytest_command(
        self,
        root: Path,
        config: ProjectConfig,
        req: PytestRunRequest,
    ) -> list[str]:
        cmd = [config.python_bin, "-m", "pytest", *req.targets]
        if req.markers:
            cmd.extend(["-m", req.markers])
        return cmd

    def run_quality_gates(
        self,
        root: Path,
        config: ProjectConfig,
        files: dict[str, str],
    ) -> GateReport:
        return GateReport(
            passed=self._gate_passed,
            gates=[
                GateCheckItem(name="ruff", passed=self._gate_passed, errors=[]),
                GateCheckItem(name="ast_guard", passed=self._gate_passed, errors=[]),
                GateCheckItem(name="pytest_collect", passed=self._gate_passed, errors=[]),
                GateCheckItem(name="smoke_run", passed=None, errors=[]),
            ],
        )

    def sync_api_code(
        self,
        root: Path,
        config: ProjectConfig,
        snapshot_path: Path,
    ) -> SyncResult:
        return SyncResult(status="skipped", message="FakeProjectAdapter 不执行代码同步")
