"""Skill 版本注册表：两份 agent skill 的当前版本与支持版本列表。

唯一事实来源：REST（``/api/agent``、``/api/scoring``）与 MCP 共用本模块
校验 skill 版本，不各自写一份支持列表。skill 升级时只改这里 + 对应
skill 目录的 ``SKILL.md`` / ``rubric.yaml`` / ``schema.json`` 里的
version 字段；历史任务沿用原绑定版本，已落盘的打分结果与已采纳用例
不受升级影响（不回溯改写）。

版本格式：``<skill 名>@<semver>``，如 ``case_scoring@1.0.0``；
agent 声明时也可只传 semver 部分（如 ``1.0.0``）。
"""

from __future__ import annotations

from qaw.core.errors import VALIDATION_ERROR, QawError

PLATFORM_VERSION = "0.1.0"

CASE_SCORING = "case_scoring"
API_CASE_AUTHORING = "api_case_authoring"

CURRENT_VERSIONS: dict[str, str] = {
    CASE_SCORING: "1.0.0",
    API_CASE_AUTHORING: "1.0.0",
}

SUPPORTED_VERSIONS: dict[str, frozenset[str]] = {
    CASE_SCORING: frozenset({"1.0.0"}),
    API_CASE_AUTHORING: frozenset({"1.0.0"}),
}

_REVISION_NOTES: dict[str, list[str]] = {
    CASE_SCORING: [
        "1.0.0（2026-12-07）：首个版本化版本；rubric.yaml 与 schema.json 同步带版本；服务端校验 skill 版本。",
    ],
    API_CASE_AUTHORING: [
        "1.0.0（2026-12-07）：首个版本化版本；schema.json 带版本；服务端校验 skill 版本；新增知识库优先与套件场景化步骤。",
    ],
}


def skill_version_id(skill: str) -> str:
    """当前版本的全写形式，如 ``case_scoring@1.0.0``。"""
    return f"{skill}@{CURRENT_VERSIONS[skill]}"


def supported_versions(skill: str) -> list[str]:
    """该 skill 支持的版本列表（升序）。"""
    return sorted(SUPPORTED_VERSIONS[skill])


def current_version(skill: str) -> str:
    """该 skill 的当前版本（semver 部分）。"""
    return CURRENT_VERSIONS[skill]


def list_skill_versions() -> dict[str, dict[str, object]]:
    """全部 skill 的版本总览：当前版本、支持版本、修订记录与适用平台版本。"""
    return {
        skill: {
            "current": CURRENT_VERSIONS[skill],
            "skill_version": skill_version_id(skill),
            "supported": supported_versions(skill),
            "revisions": list(_REVISION_NOTES.get(skill, [])),
            "platform_version": PLATFORM_VERSION,
        }
        for skill in (CASE_SCORING, API_CASE_AUTHORING)
    }


def resolve_skill_version(skill: str, declared: str | None) -> str:
    """校验 agent 声明的 skill 版本，返回全写形式。

    缺省（未传 / 空字符串）时按当前版本处理——调用方须把返回的版本
    记录下来（如打分结果 JSON 的 ``skill_version`` 字段、API 响应）。
    明确传入不支持的版本时抛中文错误，不静默按新版执行。
    接受 ``1.0.0`` 与 ``case_scoring@1.0.0`` 两种写法。
    """
    if skill not in CURRENT_VERSIONS:
        raise QawError(VALIDATION_ERROR, f"未知的 skill: {skill}", {"skill": skill})
    declared = (declared or "").strip()
    if not declared:
        return skill_version_id(skill)
    version = declared
    if "@" in declared:
        name, version = declared.split("@", 1)
        if name.strip() != skill:
            raise QawError(
                VALIDATION_ERROR,
                f"skill 版本声明与入口不符：{declared} 不是 {skill} 的版本",
                {"skill": skill, "declared": declared},
            )
    version = version.strip()
    if version not in SUPPORTED_VERSIONS[skill]:
        supported = "、".join(supported_versions(skill))
        raise QawError(
            VALIDATION_ERROR,
            f"不支持的 skill 版本：{skill}@{version}，"
            f"{skill} 当前支持的版本为 {supported}（当前版本 {CURRENT_VERSIONS[skill]}）；"
            "请按 skill 文档升级到支持的版本后再提交",
            {
                "skill": skill,
                "declared": declared,
                "supported": supported_versions(skill),
                "current": CURRENT_VERSIONS[skill],
            },
        )
    return f"{skill}@{version}"
