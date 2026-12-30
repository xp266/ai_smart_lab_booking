"""业务服务包。

AI 相关实现统一放在 ``app.services.agent`` 下，这里为旧的导入路径保留
惰性兼容别名，同时避免应用启动时提前加载 langchain 等 Agent 依赖。
"""

import importlib
from typing import Any

_AGENT_MODULE_ALIASES = {
    "agent_service": "app.services.agent.service",
    "agent_tools": "app.services.agent.tools",
    "ai_chat_service": "app.services.agent.chat_service",
    "ai_usage_service": "app.services.agent.usage_service",
    "reservation_form_service": "app.services.agent.reservation_form_service",
    "kb_service": "app.services.agent.kb_service",
    "models_dev_service": "app.services.agent.models_dev_service",
}


def __getattr__(name: str) -> Any:
    module_name = _AGENT_MODULE_ALIASES.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = importlib.import_module(module_name)
    globals()[name] = module
    return module
