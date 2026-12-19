# -*- coding: utf-8 -*-
"""AI provider presets and groups."""

from __future__ import annotations

from shuying_app.app.app_config import (
    DEFAULT_AGGREGATOR_CHAT_PATH,
    DEFAULT_AGGREGATOR_MODELS_PATH,
    DEFAULT_AGGREGATOR_RESPONSES_PATH,
)

from .ai_runtime_internal_config import (
    INTERNAL_AGGREGATOR_BASE_URL,
    INTERNAL_AGGREGATOR_CHAT_PATH,
    INTERNAL_AGGREGATOR_MODEL,
    INTERNAL_AGGREGATOR_MODELS_PATH,
    INTERNAL_AGGREGATOR_RESPONSES_PATH,
    INTERNAL_DOMESTIC_AGGREGATOR_BASE_URL,
    INTERNAL_DOMESTIC_AGGREGATOR_CHAT_PATH,
    INTERNAL_DOMESTIC_AGGREGATOR_MODEL,
    INTERNAL_DOMESTIC_AGGREGATOR_MODELS_PATH,
    INTERNAL_DOMESTIC_AGGREGATOR_RESPONSES_PATH,
)

AI_PROVIDER_PRESETS = {
    "aggregator": {
        "label": "自定义兼容服务", "name": "自定义兼容服务", "api_type": "openai-compatible",
        "base_url": "", "chat_path": "/chat/completions", "responses_path": "/responses",
        "models_path": "/models", "model": "", "model_options": [], "api_key": "",
        "hide_model_from_ui": False, "category":"自定义", "doc_url": "",
    },
}
AI_PROVIDER_GROUPS = [("自定义", ("aggregator",))]
