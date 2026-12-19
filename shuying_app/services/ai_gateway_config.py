# -*- coding: utf-8 -*-
"""AI gateway settings and provider endpoint helpers."""

from __future__ import annotations

import json
from pathlib import Path

from shuying_app.services.ai_errors import (
    extract_ai_error_message,
    is_retryable_ai_error,
    redact_ai_secret,
)

class AggregateAIAPIConfigMixin:
    def __init__(
        self,
        settings_path,
        default_settings_factory,
        normalize_settings,
        provider_presets,
        default_models_path="/models",
        litellm_loader=None,
        retry_checker=is_retryable_ai_error,
        redactor=redact_ai_secret,
        error_message_extractor=extract_ai_error_message,
    ):
        self.settings_path = Path(settings_path)
        self.default_settings_factory = default_settings_factory
        self.normalize_settings = normalize_settings
        self.provider_presets = provider_presets
        self.default_models_path = default_models_path
        self.litellm_loader = litellm_loader or (lambda: None)
        self.retry_checker = retry_checker
        self.redactor = redactor
        self.error_message_extractor = error_message_extractor
        self.task_runtime_stats = {}
        self.settings = self.load()

    def load(self):
        if _SESSION is not None:
            return self.normalize_settings(_SESSION)
        return self.default_settings_factory()

    def save(self, settings=None):
        self.settings = self.normalize_settings(settings or self.settings)
        set_session_settings(self.settings)
        return self.settings

    def get_provider(self, provider_key=None):
        key = provider_key or self.settings.get("active_provider", "aggregator")
        providers = self.settings.get("providers", {})
        fallback = self.provider_presets["aggregator"]
        return key, providers.get(key, providers.get("aggregator", fallback))

    def get_chat_endpoint(self, provider):
        return self.get_endpoint(provider, "chat_path", "/chat/completions")

    def get_gemini_native_base_url(self, provider):
        base_url = str(provider.get("base_url", "")).strip().rstrip("/")
        if not base_url:
            return ""
        lowered = base_url.lower()
        if lowered.endswith("/v1beta/openai"):
            return base_url[: -len("/openai")]
        if lowered.endswith("/v1/openai"):
            return base_url[: -len("/v1/openai")] + "/v1beta"
        if lowered.endswith("/v1"):
            return base_url[:-len("/v1")] + "/v1beta"
        if lowered.endswith("/v1beta"):
            return base_url
        return base_url + "/v1beta"

    def get_gemini_native_endpoint(self, provider, model, stream=False):
        import urllib.parse

        base_url = self.get_gemini_native_base_url(provider)
        model_name = str(model or "").strip()
        if model_name.startswith("models/"):
            model_name = model_name.split("/", 1)[1]
        action = "streamGenerateContent?alt=sse" if stream else "generateContent"
        return f"{base_url}/models/{urllib.parse.quote(model_name, safe='.-_')}: {action}".replace(": ", ":")

    def get_responses_endpoint(self, provider):
        return self.get_endpoint(provider, "responses_path", "/responses")

    def get_models_endpoint(self, provider):
        return self.get_endpoint(provider, "models_path", self.default_models_path)

    def get_endpoint(self, provider, path_key, default_path):
        base_url = str(provider.get("base_url", "")).strip().rstrip("/")
        path = str(provider.get(path_key, default_path)).strip() or default_path
        if not path.startswith("/"):
            path = "/" + path
        if base_url.lower().endswith(path.lower()):
            return base_url
        return base_url + path

    def get_request_timeout(self, override=None):
        timeout = override
        if timeout is None:
            timeout = self.settings.get("request", {}).get("timeout", 60)
        try:
            timeout = int(float(timeout or 60))
        except (TypeError, ValueError):
            timeout = 60
        return max(10, min(timeout, 900))

    def pop_request_timeout_override(self, overrides):
        timeout = None
        for key in ("request_timeout", "_request_timeout", "transport_timeout", "_transport_timeout"):
            if key in overrides:
                timeout = overrides.pop(key)
        return self.get_request_timeout(timeout)

    def record_ai_task_metric(self, task_kind, provider_key="", model="", elapsed=0, success=True, stream=False, error=None):
        task = str(task_kind or "").strip()
        if not task:
            return
        try:
            elapsed = max(0.0, float(elapsed or 0))
        except (TypeError, ValueError):
            elapsed = 0.0
        provider = str(provider_key or self.settings.get("active_provider") or "aggregator").strip()
        model_name = str(model or "").strip() or "__default_model__"
        key = f"{task}|{provider}|{model_name}"
        stats = self.task_runtime_stats.setdefault(
            key,
            {
                "task_kind": task,
                "provider_key": provider,
                "model": model_name,
                "calls": 0,
                "success": 0,
                "failures": 0,
                "total_elapsed": 0.0,
                "last_elapsed": 0.0,
                "last_success": False,
                "last_error": "",
                "stream_calls": 0,
            },
        )
        stats["calls"] += 1
        stats["total_elapsed"] += elapsed
        stats["last_elapsed"] = elapsed
        stats["last_success"] = bool(success)
        if stream:
            stats["stream_calls"] += 1
        if success:
            stats["success"] += 1
            stats["last_error"] = ""
        else:
            stats["failures"] += 1
            stats["last_error"] = self.redactor(str(error or ""))[:240]

    def get_ai_task_runtime_stats(self, task_kind=None):
        task = str(task_kind or "").strip()
        values = list(self.task_runtime_stats.values())
        if task:
            values = [item for item in values if item.get("task_kind") == task]
        output = []
        for item in values:
            data = dict(item)
            calls = max(int(data.get("calls") or 0), 1)
            data["avg_elapsed"] = float(data.get("total_elapsed") or 0.0) / calls
            output.append(data)
        return output


_SESSION = None


def set_session_settings(settings):
    global _SESSION
    _SESSION = settings
