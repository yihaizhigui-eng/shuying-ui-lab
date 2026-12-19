# -*- coding: utf-8 -*-
"""AI API settings defaults and normalization."""

from __future__ import annotations


AGGREGATE_PROVIDER_KEYS = {"aggregator", "domestic_aggregator"}
VERIFIED_MODEL_SOURCES = {"discovered", "tested", "verified"}


def public_provider_settings(provider):
    provider = dict(provider)
    provider.pop("candidate_model_options", None)
    return provider


def default_ai_api_settings(provider_presets):
    return {
        "active_provider": "aggregator",
        "providers": {key: public_provider_settings(value) for key, value in provider_presets.items()},
        "request": {
            "timeout": 60,
            "temperature": 0.7,
            "max_tokens": 2000,
        },
    }


def normalize_ai_base_url(base_url):
    return str(base_url or "").strip().rstrip("/")


def normalize_ai_api_settings(
    raw,
    provider_presets,
    dialogue_model_options,
    split_options,
    is_real_option,
    is_placeholder,
    internal_aggregator_base_url="",
    internal_aggregator_model="",
    internal_domestic_base_url="",
    internal_domestic_model="",
):
    settings = default_ai_api_settings(provider_presets)
    if not isinstance(raw, dict):
        return settings

    active_provider = raw.get("active_provider")
    if isinstance(active_provider, str) and active_provider:
        settings["active_provider"] = active_provider

    raw_providers = raw.get("providers", {})
    if isinstance(raw_providers, dict):
        for key, provider in raw_providers.items():
            if not isinstance(provider, dict):
                continue
            preset = provider_presets.get(key)
            if not preset:
                continue
            base = dict(settings["providers"].get(key, provider_presets["aggregator"]))
            base.update(provider)
            if preset:
                for field in (
                    "label",
                    "name",
                    "api_type",
                    "chat_path",
                    "responses_path",
                    "models_path",
                    "hide_model_from_ui",
                    "category",
                    "doc_url",
                    "payload_overrides",
                ):
                    base[field] = preset.get(field, base.get(field, ""))
                base.pop("candidate_model_options", None)
                if key in AGGREGATE_PROVIDER_KEYS:
                    if key == "aggregator":
                        internal_base_url = internal_aggregator_base_url
                        internal_model = internal_aggregator_model
                    elif key == "domestic_aggregator":
                        internal_base_url = internal_domestic_base_url
                        internal_model = internal_domestic_model
                    else:
                        internal_base_url = ""
                        internal_model = ""
                    if internal_base_url:
                        base["base_url"] = normalize_ai_base_url(internal_base_url)
                    else:
                        base["base_url"] = normalize_ai_base_url(base.get("base_url", "") or preset.get("base_url", ""))
                    if internal_model:
                        base["model"] = internal_model
                    else:
                        model = str(base.get("model", "") or "").strip()
                        base["model"] = "" if is_placeholder(model) else model
                else:
                    base["base_url"] = normalize_ai_base_url(preset.get("base_url", ""))
                    model = str(base.get("model", "") or "").strip()
                    base["model"] = "" if is_placeholder(model) else model
                    base["api_type"] = preset.get("api_type", "openai-compatible")
                model_source = str(base.get("model_source", "") or "").strip().lower()
                has_verified_models = bool(base.get("models_verified") or model_source in VERIFIED_MODEL_SOURCES)
                if not is_real_option(base.get("model", "")):
                    base["model"] = ""
                model_options = [item for item in split_options(base.get("model_options", [])) if is_real_option(item)]
                if is_real_option(base["model"]) and base["model"] not in model_options:
                    model_options.insert(0, base["model"])
                preset_options = [item for item in split_options(preset.get("model_options", [])) if is_real_option(item)]
                if not has_verified_models:
                    base["model"] = ""
                    model_options = []
                base["model_options"] = model_options or preset_options
            settings["providers"][key] = base

    raw_request = raw.get("request", {})
    if isinstance(raw_request, dict):
        settings["request"].update(raw_request)

    for provider in settings.get("providers", {}).values():
        if isinstance(provider, dict):
            provider.pop("candidate_model_options", None)

    if settings["active_provider"] not in settings["providers"]:
        settings["active_provider"] = "aggregator"
    return settings
