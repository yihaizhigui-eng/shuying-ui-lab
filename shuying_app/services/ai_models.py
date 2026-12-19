# -*- coding: utf-8 -*-
"""AI model option parsing and filtering."""

from __future__ import annotations

import re


def split_internal_model_options(value):
    if isinstance(value, list):
        parts = value
    else:
        parts = re.split(r"[,;，；锛岋紱\n]+", str(value or ""))
    return [str(part).strip() for part in parts if str(part).strip()]


def is_model_placeholder(value, placeholders):
    return str(value or "").strip() in set(placeholders)


def normalize_video_copywriting_model_key(model):
    return re.sub(r"[^a-z0-9]+", "-", str(model or "").lower()).strip("-")


def normalize_ai_model_alias(model):
    value = str(model or "").strip()
    normalized = value.lower().replace("_", "-").replace(" ", "")
    if normalized in {
        "gemin3.1pro",
        "gemini3.1pro",
        "gemini-3.1-pro",
        "gemini-3.1pro",
        "gemini3.1-pro",
    }:
        return "gemini-3.1-pro-preview"
    return value


def is_gemini_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    return normalized.startswith("gemin") or "-gemin" in normalized or normalized.startswith("models-gemin")


def is_gemini_pro_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    return is_gemini_model(normalized) and _model_key_has_token(normalized, "pro")


def is_gemini_3_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    if not is_gemini_model(normalized):
        return False
    return (
        normalized.startswith("gemini-3")
        or normalized.startswith("models-gemini-3")
        or _model_key_has_token(normalized, "3")
        or _model_key_has_token(normalized, "3.1")
    )


def is_gemini_25_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    if not is_gemini_model(normalized):
        return False
    return (
        "2-5" in normalized
        or "2.5" in normalized
        or _model_key_has_token(normalized, "25")
    )


def is_gpt_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    return (
        normalized.startswith("gpt")
        or normalized.startswith("openai")
        or "-gpt-" in f"-{normalized}-"
        or normalized.startswith(("o1", "o3", "o4"))
    )


def is_openai_reasoning_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    return normalized.startswith(("o1", "o3", "o4", "gpt-5")) or _model_key_has_token(normalized, "reasoning")


def is_glm_openai_chat_model(model):
    normalized = normalize_video_copywriting_model_key(normalize_ai_model_alias(model))
    if not normalized:
        return False
    padded = f"-{normalized}-"
    non_chat_markers = (
        "-glm-5v-",
        "-glm-4v-",
        "-glm-v-",
        "-glm-ocr-",
        "-glm-image-",
    )
    if any(marker in padded for marker in non_chat_markers):
        return False
    return normalized.startswith("glm-5") or "-glm-5" in padded


def is_internal_ai_model_option(model):
    normalized = normalize_video_copywriting_model_key(model)
    return _model_key_has_token(normalized, "codex")


def _model_key_has_token(normalized, token):
    return str(token or "").strip() in [part for part in str(normalized or "").split("-") if part]


def is_video_copywriting_excluded_model(model, excluded_markers):
    if is_internal_ai_model_option(model):
        return True
    normalized = normalize_video_copywriting_model_key(model)
    return any(marker in normalized for marker in excluded_markers)


def is_ai_non_chat_model(model, non_chat_markers):
    normalized = normalize_video_copywriting_model_key(model)
    return any(marker in normalized for marker in non_chat_markers)


def is_video_copywriting_auto_fast_model(model, auto_fast_model):
    return str(model or "").strip() in {"", auto_fast_model}


def is_video_copywriting_model_picker_item(model, auto_fast_model, vision_placeholder):
    return str(model or "").strip() in {auto_fast_model, vision_placeholder}


def is_real_ai_model_option(model, placeholders, auto_fast_model, vision_placeholder, non_chat_markers):
    value = str(model or "").strip()
    return (
        bool(value)
        and not is_model_placeholder(value, placeholders)
        and not is_video_copywriting_model_picker_item(value, auto_fast_model, vision_placeholder)
        and not is_internal_ai_model_option(value)
        and not is_ai_non_chat_model(value, non_chat_markers)
    )


def score_video_copywriting_vision_model_speed(model):
    normalized = normalize_video_copywriting_model_key(model)
    score = 1000
    speed_bonus = {
        "flash": 420,
        "turbo": 380,
        "fast": 360,
        "mini": 340,
        "lite": 320,
        "haiku": 260,
        "instant": 240,
        "speed": 220,
        "express": 180,
    }
    slow_penalty = {
        "thinking": 420,
        "reasoning": 360,
        "qvq": 340,
        "max": 280,
        "pro": 220,
        "opus": 220,
        "preview": 80,
    }
    provider_bonus = {
        "gemini": 30,
        "qwen": 20,
        "doubao": 20,
        "gpt-4o-mini": 60,
    }
    for marker, bonus in speed_bonus.items():
        if _model_key_has_token(normalized, marker):
            score -= bonus
    for marker, penalty in slow_penalty.items():
        if _model_key_has_token(normalized, marker):
            score += penalty
    for marker, bonus in provider_bonus.items():
        if marker in normalized:
            score -= bonus
    return score


def choose_fastest_video_copywriting_vision_model(models, is_real_option, is_excluded):
    options = [item for item in split_internal_model_options(models or []) if is_real_option(item)]
    options = [item for item in options if not is_excluded(item)]
    if not options:
        return ""
    return min(
        options,
        key=lambda item: (
            score_video_copywriting_vision_model_speed(item),
            len(str(item or "")),
            str(item or "").lower(),
        ),
    )


def is_video_copywriting_vision_model(model, is_placeholder, is_excluded):
    value = str(model or "").strip()
    if is_placeholder(value):
        return False
    normalized = normalize_video_copywriting_model_key(value)
    if is_excluded(value):
        return False
    text_only_markers = (
        "codex",
        "embedding",
        "embeddings",
        "rerank",
        "moderation",
        "whisper",
        "tts",
        "speech",
    )
    if any(marker in normalized for marker in text_only_markers):
        return False
    explicit_markers = (
        "vision",
        "visual",
        "image",
        "multimodal",
        "multi-modal",
        "omni",
        "qwen-vl",
        "qwen2-vl",
        "qwen2-5-vl",
        "qwen3-vl",
        "qvq",
        "glm-4v",
        "glm-v",
        "ernie-vl",
        "ernie-4-5-turbo-vl",
        "hunyuan-vision",
        "doubao-vision",
        "pixtral",
        "llava",
        "cogvlm",
        "minicpm-v",
        "internvl",
    )
    if any(marker in normalized for marker in explicit_markers):
        return True
    prefix_markers = (
        "gpt-4o",
        "gpt-4-1",
        "gpt-4-5",
        "gpt-5",
        "o3",
        "o4",
        "gemin",
        "gemini",
        "claude-3",
        "claude-sonnet",
        "claude-opus",
        "claude-haiku",
        "anthropic-claude",
        "grok-4",
    )
    return any(normalized.startswith(marker) or f"-{marker}" in normalized for marker in prefix_markers)


def filter_video_copywriting_vision_models(models, is_vision_model):
    options = []
    for model in split_internal_model_options(models or []):
        if is_vision_model(model) and model not in options:
            options.append(model)
    return options


def extract_model_ids_from_response(payload):
    models = []

    def add(value):
        value = str(value or "").strip()
        if value and not is_internal_ai_model_option(value) and value not in models:
            models.append(value)

    def walk(value):
        if isinstance(value, dict):
            for key in ("id", "model", "name"):
                if key in value and isinstance(value[key], (str, int, float)):
                    add(value[key])
                    return
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, (str, int, float)):
                    add(item)
                else:
                    walk(item)

    if isinstance(payload, dict):
        for key in ("data", "models", "model_list", "list"):
            if key in payload:
                walk(payload[key])
        if not models:
            walk(payload)
    else:
        walk(payload)
    return models


def extract_vision_model_ids_from_response(payload, is_excluded, is_vision_model):
    models = []
    vision_markers = ("vision", "visual", "image", "images", "multimodal", "multi-modal", "video")
    capability_keys = (
        "modalities",
        "input_modalities",
        "input",
        "inputs",
        "capabilities",
        "features",
        "abilities",
        "supported_inputs",
        "supported_modalities",
    )

    def add(value):
        value = str(value or "").strip()
        if value and value not in models:
            models.append(value)

    def model_id(value):
        if not isinstance(value, dict):
            return ""
        for key in ("id", "model", "name"):
            item = value.get(key)
            if isinstance(item, (str, int, float)):
                return str(item or "").strip()
        return ""

    def has_vision_marker(value):
        if isinstance(value, str):
            text = value.lower()
            return any(marker in text for marker in vision_markers)
        if isinstance(value, (list, tuple, set)):
            return any(has_vision_marker(item) for item in value)
        if isinstance(value, dict):
            for key, item in value.items():
                key_text = str(key or "").lower()
                if any(marker in key_text for marker in vision_markers):
                    if item is not False and str(item).lower() not in {"false", "0", "none", "null"}:
                        return True
                if has_vision_marker(item):
                    return True
        return False

    def record_has_vision(value):
        if not isinstance(value, dict):
            return False
        for key in capability_keys:
            if key in value and has_vision_marker(value.get(key)):
                return True
        return False

    def walk(value, allow_primitive_models=False):
        if isinstance(value, dict):
            current_model_id = model_id(value)
            if current_model_id and not is_excluded(current_model_id) and (
                record_has_vision(value) or is_vision_model(current_model_id)
            ):
                add(current_model_id)
            for child in value.values():
                walk(child, False)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    walk(item, False)
                elif allow_primitive_models and is_vision_model(item):
                    add(item)

    if isinstance(payload, dict):
        for key in ("data", "models", "model_list", "list"):
            if key in payload:
                walk(payload[key], True)
        if not models:
            walk(payload, False)
    else:
        walk(payload, True)
    return models
