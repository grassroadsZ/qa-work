"""项目适配器导出。"""

from .base import FakeProjectAdapter, ProjectAdapter, SyncResult
from .generic_pytest import GenericPytestAdapter

__all__ = ["FakeProjectAdapter", "GenericPytestAdapter", "ProjectAdapter", "SyncResult"]
