"""Web 内嵌 AI 助手（Phase 2B 2.6 线）。"""

from __future__ import annotations

from .client import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    OpenAICompatibleClient,
    default_base_url,
    default_model,
)
from .key_store import key_status, load_api_key, mask_api_key, save_api_key
from .service import (
    MAX_CONSECUTIVE_FAILURES,
    MAX_STEPS,
    NO_API_KEY_MESSAGE,
    ChatResult,
    StepRecord,
    find_result_links,
    run_chat,
    stored_to_model_messages,
)
from .store import (
    append_message,
    list_sessions,
    load_session,
    new_session_id,
    save_session,
    validate_session_id,
)
from .tool_registry import (
    FORBIDDEN_TOOL_NAMES,
    PERMISSION_LEVELS,
    PERMISSIONS,
    REGISTRY,
    TOOL_NAMES,
    ToolDefinition,
    call_tool,
    get_tool,
    list_tool_definitions,
    to_openai_tools,
)

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "FORBIDDEN_TOOL_NAMES",
    "MAX_CONSECUTIVE_FAILURES",
    "MAX_STEPS",
    "NO_API_KEY_MESSAGE",
    "PERMISSIONS",
    "PERMISSION_LEVELS",
    "REGISTRY",
    "TOOL_NAMES",
    "ChatResult",
    "OpenAICompatibleClient",
    "StepRecord",
    "ToolDefinition",
    "append_message",
    "call_tool",
    "default_base_url",
    "default_model",
    "find_result_links",
    "get_tool",
    "key_status",
    "list_sessions",
    "list_tool_definitions",
    "load_api_key",
    "load_session",
    "mask_api_key",
    "new_session_id",
    "run_chat",
    "save_api_key",
    "save_session",
    "stored_to_model_messages",
    "to_openai_tools",
    "validate_session_id",
]
