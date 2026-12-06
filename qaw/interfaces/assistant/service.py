"""Tool Calling 执行循环（Service First：Web 路由只做薄转发）。

硬性约束：
- ``MAX_STEPS = 8``：工具调用总步数硬上限，达到即停止；
- 同一工具 + 同一参数连续调用失败 2 次即中断，并返回中文原因说明；
- 每步记录工具名、入参、出参（全部经 ``redact_dict`` 脱敏后）。
"""

from __future__ import annotations

import json
import logging
from contextlib import nullcontext
from dataclasses import dataclass, field
from typing import Any

from qaw.config import WorkbenchConfig
from qaw.core.redact import redact_dict

from .client import ChatResponse, ModelClientError
from .tool_registry import call_tool, to_openai_tools, use_config

logger = logging.getLogger(__name__)

#: 工具调用总步数硬上限。
MAX_STEPS = 8

#: 同一工具 + 同一参数连续失败达到该次数即中断。
MAX_CONSECUTIVE_FAILURES = 2

NO_API_KEY_MESSAGE = (
    "未配置模型，不可用。请先在实例目录 instance/keys/ 下配置模型 Key 文件，"
    "或设置环境变量 QAW_MODEL_API_KEY，再回来对话。"
)

SYSTEM_PROMPT = (
    "你是 QAWorkbench 测试工作台的内嵌 AI 助手，只会中文回答。"
    "你只能通过提供的窄口工具查询项目、用例、接口、Recipe 与执行结果，"
    "或提交草案、创建缺陷草稿；没有通用文件读写与 shell 工具，"
    "不要声称能直接读写仓库文件。先调用 list_projects 获取 project_id，"
    "写草案前必须先调用 list_capabilities 查询已有能力签名。"
    "执行类工具只负责入队，用 get_run_result 查询结果；"
    "正式落盘前必须经过草案门禁与人工确认。"
)


@dataclass
class StepRecord:
    """单步工具调用记录（入参 / 出参已脱敏）。"""

    step: int
    tool_name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    ok: bool
    call_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "tool_name": self.tool_name,
            "arguments": redact_dict(self.arguments),
            "result": redact_dict(self.result),
            "ok": self.ok,
            "call_id": self.call_id,
        }


@dataclass
class ChatResult:
    """一次对话轮次的执行结果。"""

    reply: str
    steps: list[StepRecord] = field(default_factory=list)
    stopped_reason: str | None = None
    steps_used: int = 0

    @property
    def interrupted(self) -> bool:
        return self.stopped_reason is not None

    def to_message(self) -> dict[str, Any]:
        """转成可落盘的助手消息（已脱敏，含工具调用明细与跳转链接）。"""
        return {
            "role": "assistant",
            "content": self.reply,
            "tool_calls": [step.to_dict() for step in self.steps],
            "links": find_result_links(self.steps),
            "stopped_reason": self.stopped_reason,
        }


def _canonical_arguments(arguments: dict[str, Any]) -> str:
    return json.dumps(arguments, ensure_ascii=False, sort_keys=True, default=str)


def run_chat(
    client: Any | None,
    user_message: str,
    history: list[dict[str, Any]] | None = None,
    max_steps: int = MAX_STEPS,
    system_prompt: str = SYSTEM_PROMPT,
    config: WorkbenchConfig | None = None,
) -> ChatResult:
    """执行一轮带工具调用的对话。

    ``client`` 须提供 ``chat(messages, tools) -> ChatResponse``；传 ``None``
    表示未配置模型，直接返回“未配置模型，不可用”，不伪装能聊天。
    ``history`` 为 OpenAI 格式的历史消息（见 ``stored_to_model_messages``）。
    """
    if client is None:
        return ChatResult(reply=NO_API_KEY_MESSAGE, stopped_reason="no_api_key")
    max_steps = min(max_steps, MAX_STEPS)
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    messages.extend(history or [])
    messages.append({"role": "user", "content": user_message})

    steps: list[StepRecord] = []
    consecutive_key: tuple[str, str] | None = None
    consecutive_failures = 0
    tools = to_openai_tools()

    while len(steps) < max_steps:
        try:
            response: ChatResponse = client.chat(messages, tools)
        except ModelClientError as exc:
            logger.warning("模型请求失败，已停止本轮对话")
            return ChatResult(
                reply=f"模型请求失败：{exc}，已停止本次对话，请稍后重试。",
                steps=steps,
                stopped_reason="model_error",
                steps_used=len(steps),
            )
        except Exception as exc:  # noqa: BLE001 - 模型层异常一律转中文停止原因
            logger.warning("模型请求异常：%s", type(exc).__name__)
            return ChatResult(
                reply=f"模型请求失败：{exc}，已停止本次对话，请稍后重试。",
                steps=steps,
                stopped_reason="model_error",
                steps_used=len(steps),
            )
        if not response.has_tool_calls:
            content = (response.content or "").strip()
            if not content:
                content = "模型没有返回任何内容，请换一种问法重试。"
            messages.append({"role": "assistant", "content": content})
            return ChatResult(
                reply=content,
                steps=steps,
                stopped_reason=None,
                steps_used=len(steps),
            )

        calls = [
            {**call, "id": call.get("id") or f"call-{len(steps) + index + 1}"}
            for index, call in enumerate(response.tool_calls)
        ]
        messages.append(
            {
                "role": "assistant",
                "content": response.content,
                "tool_calls": [
                    {
                        "id": call.get("id") or f"call-{len(steps) + i + 1}",
                        "type": "function",
                        "function": {
                            "name": call.get("name") or "",
                            "arguments": json.dumps(
                                call.get("arguments") or {}, ensure_ascii=False, default=str
                            ),
                        },
                    }
                    for i, call in enumerate(calls)
                ],
            }
        )
        interrupted_reason: str | None = None
        for call in calls:
            if len(steps) >= max_steps:
                break
            tool_name = str(call.get("name") or "")
            arguments = dict(call.get("arguments") or {})
            if call.get("argument_error"):
                result = {
                    "ok": False,
                    "error": {"code": "INVALID_ARGUMENTS", "message": call["argument_error"], "details": {}},
                }
            elif tool_name in {"run_recipe", "run_suite"} and arguments.get("confirmed"):
                result = {
                    "ok": False,
                    "error": {
                        "code": "CONFIRMATION_REQUIRED",
                        "message": "危险操作请在 Recipe 或套件页面人工确认后执行",
                        "details": {},
                    },
                }
            else:
                with use_config(config) if config is not None else nullcontext():
                    result = call_tool(tool_name, arguments)
            redacted_args = redact_dict(arguments)
            redacted_result = redact_dict(result)
            ok = bool(result.get("ok"))
            record = StepRecord(
                step=len(steps) + 1,
                tool_name=tool_name,
                arguments=redacted_args,
                result=redacted_result,
                ok=ok,
                call_id=str(call.get("id") or ""),
            )
            steps.append(record)
            key = (tool_name, _canonical_arguments(arguments))
            if ok:
                consecutive_key = None
                consecutive_failures = 0
            else:
                consecutive_failures = consecutive_failures + 1 if key == consecutive_key else 1
                consecutive_key = key
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    error_message = ""
                    if isinstance(redacted_result.get("error"), dict):
                        error_message = str(redacted_result["error"].get("message") or "")
                    interrupted_reason = (
                        f"工具 {tool_name} 使用相同参数连续调用失败 "
                        f"{MAX_CONSECUTIVE_FAILURES} 次，已中断本次对话"
                        + (f"，原因：{error_message}" if error_message else "。")
                        + "请检查参数或换一种问法重试。"
                    )
                    break
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": record.call_id,
                    "content": json.dumps(redacted_result, ensure_ascii=False, default=str),
                }
            )
        if interrupted_reason is not None:
            return ChatResult(
                reply=interrupted_reason,
                steps=steps,
                stopped_reason="repeated_tool_failure",
                steps_used=len(steps),
            )
        if len(steps) >= max_steps:
            return ChatResult(
                reply=(
                    f"已达到最大步数（{MAX_STEPS} 步），停止继续调用工具。"
                    "请缩小问题范围，或先查看已执行的工具结果后再继续提问。"
                ),
                steps=steps,
                stopped_reason="max_steps",
                steps_used=len(steps),
            )
    return ChatResult(
        reply=(
            f"已达到最大步数（{MAX_STEPS} 步），停止继续调用工具。"
            "请缩小问题范围，或先查看已执行的工具结果后再继续提问。"
        ),
        steps=steps,
        stopped_reason="max_steps",
        steps_used=len(steps),
    )


def stored_to_model_messages(stored: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """把落盘的展示型会话消息转回 OpenAI 格式的历史消息。"""
    messages: list[dict[str, Any]] = []
    for item in stored:
        role = str(item.get("role") or "")
        if role == "user":
            messages.append({"role": "user", "content": str(item.get("content") or "")})
        elif role == "assistant":
            tool_calls = item.get("tool_calls") or []
            if not tool_calls:
                messages.append({"role": "assistant", "content": str(item.get("content") or "")})
                continue
            openai_calls: list[dict[str, Any]] = []
            tool_messages: list[dict[str, Any]] = []
            for index, call in enumerate(tool_calls):
                call_id = str(call.get("call_id") or f"call-{index + 1}")
                openai_calls.append(
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {
                            "name": str(call.get("tool_name") or ""),
                            "arguments": json.dumps(
                                call.get("arguments") or {}, ensure_ascii=False, default=str
                            ),
                        },
                    }
                )
                tool_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call_id,
                        "content": json.dumps(
                            call.get("result") or {}, ensure_ascii=False, default=str
                        ),
                    }
                )
            messages.append(
                {
                    "role": "assistant",
                    "content": str(item.get("content") or "") or None,
                    "tool_calls": openai_calls,
                }
            )
            messages.extend(tool_messages)
    return messages


_DRAFT_TOOLS = {"submit_draft", "render_and_check_draft"}
_RUN_TOOLS = {"run_recipe", "run_pytest_scope", "get_run_result"}


def find_result_links(steps: list[StepRecord]) -> list[dict[str, str]]:
    """从工具执行结果里提取草案 / 执行记录跳转链接（去重、保序）。"""
    links: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def _add(kind: str, item_id: str) -> None:
        item_id = str(item_id or "").strip()
        if not item_id or (kind, item_id) in seen:
            return
        seen.add((kind, item_id))
        prefix = {"draft": "/drafts", "run": "/runs", "defect": "/defects", "suite": "/suites"}[kind]
        url = f"{prefix}/{item_id}"
        links.append({"kind": kind, "id": item_id, "url": url})

    def _walk(value: Any) -> None:
        if isinstance(value, dict):
            draft_id = value.get("draft_id")
            if isinstance(draft_id, str):
                _add("draft", draft_id)
            run_id = value.get("run_id")
            if isinstance(run_id, str):
                _add("run", run_id)
            for item in value.values():
                _walk(item)
        elif isinstance(value, list):
            for item in value:
                _walk(item)

    for step in steps:
        _walk(step.result)
        data = step.result.get("data") if isinstance(step.result, dict) else None
        if isinstance(data, dict) and isinstance(data.get("id"), str):
            if step.tool_name in _DRAFT_TOOLS:
                _add("draft", data["id"])
            elif step.tool_name in _RUN_TOOLS:
                _add("run", data["id"])
            elif step.tool_name == "create_defect_draft":
                _add("defect", data["id"])
        if step.tool_name == "run_suite" and isinstance(data, dict) and data.get("suite_id"):
            _add("suite", data["suite_id"])
    return links
