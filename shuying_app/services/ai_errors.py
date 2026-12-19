# -*- coding: utf-8 -*-
"""AI error types, redaction, and retry policy."""

from __future__ import annotations

import json
import re


class AITransientError(RuntimeError):
    """Temporary AI/API failure that may succeed on retry."""


class AIPermanentError(RuntimeError):
    """Permanent AI/API failure that should not be retried blindly."""


def redact_ai_secret(text) -> str:
    text = str(text or "")
    text = re.sub(r"(sk-[A-Za-z0-9_-]{5})[A-Za-z0-9_-]{8,}", r"\1***", text)
    return text


def extract_ai_error_message(detail) -> str:
    detail = str(detail or "")
    try:
        payload = json.loads(detail)
    except json.JSONDecodeError:
        return redact_ai_secret(detail)

    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            for key in ("message", "code", "type"):
                value = error.get(key)
                if value:
                    return redact_ai_secret(value)
        for key in ("message", "detail", "error"):
            value = payload.get(key)
            if isinstance(value, str) and value:
                return redact_ai_secret(value)
    return redact_ai_secret(detail)


def is_retryable_ai_error(error) -> bool:
    if isinstance(error, AITransientError):
        return True
    text = str(error or "").lower()
    retry_markers = (
        "连接被服务器断开",
        "connection reset",
        "remote end closed",
        "timed out",
        "timeout",
        "temporarily unavailable",
        "rate limit",
        "usage limit",
        "limit has been reached",
        "too many requests",
        "empty response",
        "invalid json",
        "expecting value",
        "429",
        "413",
        "payload too large",
        "request entity too large",
        "body too large",
        "request too large",
        "too many images",
        "content length",
        "context length",
        "500",
        "502",
        "503",
        "504",
    )
    return any(marker in text for marker in retry_markers)


def is_ai_rate_limit_or_empty_response(error) -> bool:
    text = str(error or "").lower()
    markers = (
        "429",
        "rate limit",
        "usage limit",
        "limit has been reached",
        "too many requests",
        "empty response",
        "invalid json",
        "expecting value",
        "非 json",
        "空内容",
    )
    return any(marker in text for marker in markers)


def get_ai_retry_cooldown_seconds(error, attempt=1) -> float:
    text = str(error or "").lower()
    try:
        attempt = max(1, int(attempt or 1))
    except (TypeError, ValueError):
        attempt = 1
    if any(marker in text for marker in ("429", "rate limit", "usage limit", "limit has been reached", "too many requests")):
        return min(45.0, 12.0 * attempt)
    if any(marker in text for marker in ("empty response", "invalid json", "expecting value", "非 json", "空内容")):
        return min(24.0, 6.0 * attempt)
    return min(8.0, 1.5 * attempt)
