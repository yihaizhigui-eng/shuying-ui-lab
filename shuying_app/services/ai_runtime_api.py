# -*- coding: utf-8 -*-
"""Aggregate AI API manager classes."""

from __future__ import annotations

import time

from shuying_app.app.app_config import AI_SETTINGS_PATH, DEFAULT_AGGREGATOR_MODELS_PATH
from shuying_app.app.runtime_state import get_litellm_module
from shuying_app.services import ai_gateway as modular_ai_gateway

from .ai_runtime_error_helpers import (
    extract_ai_error_message,
    is_retryable_ai_error,
    redact_ai_secret,
)
from .ai_runtime_presets import AI_PROVIDER_PRESETS
from .ai_runtime_settings import default_ai_api_settings, normalize_ai_api_settings
from .ai_gateway_task_profiles import apply_ai_task_profile
from .output_length_control import coerce_output_length_contract, make_length_guarded_on_delta, should_hard_stop_stream

class AIManager:
    def __init__(self, api=None):
        self.api = api or AggregateAIAPI()

    def chat(self, messages, retries=None, retry_delays=None, **kwargs):
        task_kind, retries, retry_delays, kwargs = apply_ai_task_profile(
            kwargs,
            retries=retries,
            retry_delays=retry_delays,
            default_retries=2,
            default_retry_delays=(1.0, 2.5),
        )
        if task_kind:
            kwargs["_gateway_task_kind"] = task_kind
        length_contract = coerce_output_length_contract(
            kwargs.get("output_length_contract") or kwargs.get("_output_length_contract"),
            task_kind=task_kind,
        )
        if length_contract:
            kwargs["_output_length_contract"] = length_contract.to_dict()
        last_error = None
        attempts = retries + 1
        started = time.time()
        for attempt in range(attempts):
            try:
                response = self.api.chat(messages, **kwargs)
                self.record_task_metric(task_kind, kwargs, True, time.time() - started, stream=False)
                return response
            except Exception as error:
                last_error = error
                if attempt >= attempts - 1 or not is_retryable_ai_error(error):
                    self.record_task_metric(task_kind, kwargs, False, time.time() - started, stream=False, error=error)
                    raise
                delay = retry_delays[min(attempt, len(retry_delays) - 1)] if retry_delays else 0
                if delay > 0:
                    time.sleep(delay)
        raise last_error

    def chat_stream(self, messages, retries=None, retry_delays=None, on_delta=None, **kwargs):
        task_kind, retries, retry_delays, kwargs = apply_ai_task_profile(
            kwargs,
            retries=retries,
            retry_delays=retry_delays,
            default_retries=0,
            default_retry_delays=(1.0, 2.5),
        )
        if task_kind:
            kwargs["_gateway_task_kind"] = task_kind
        length_contract = coerce_output_length_contract(
            kwargs.get("output_length_contract") or kwargs.get("_output_length_contract"),
            task_kind=task_kind,
        )
        if length_contract:
            kwargs["_output_length_contract"] = length_contract.to_dict()
            on_delta = make_length_guarded_on_delta(on_delta, length_contract)
            kwargs["_stream_should_stop"] = lambda full_text, _contract=length_contract: should_hard_stop_stream(
                full_text,
                _contract,
            )
        last_error = None
        attempts = retries + 1
        started = time.time()
        for attempt in range(attempts):
            try:
                response = self.api.chat_stream(messages, on_delta=on_delta, **kwargs)
                self.record_task_metric(task_kind, kwargs, True, time.time() - started, stream=True)
                return response
            except Exception as error:
                last_error = error
                if attempt >= attempts - 1 or not is_retryable_ai_error(error):
                    self.record_task_metric(task_kind, kwargs, False, time.time() - started, stream=True, error=error)
                    raise
                delay = retry_delays[min(attempt, len(retry_delays) - 1)] if retry_delays else 0
                if delay > 0:
                    time.sleep(delay)
        raise last_error

    def record_task_metric(self, task_kind, options, success, elapsed, stream=False, error=None):
        if not task_kind or not hasattr(self.api, "record_ai_task_metric"):
            return
        try:
            self.api.record_ai_task_metric(
                task_kind=task_kind,
                provider_key=options.get("provider_key"),
                model=options.get("model"),
                elapsed=elapsed,
                success=success,
                stream=stream,
                error=error,
            )
        except Exception:
            pass


class AggregateAIAPI(modular_ai_gateway.AggregateAIAPI):
    def __init__(self, settings_path=AI_SETTINGS_PATH):
        super().__init__(
            settings_path=settings_path,
            default_settings_factory=default_ai_api_settings,
            normalize_settings=normalize_ai_api_settings,
            provider_presets=AI_PROVIDER_PRESETS,
            default_models_path=DEFAULT_AGGREGATOR_MODELS_PATH,
            litellm_loader=get_litellm_module,
            retry_checker=is_retryable_ai_error,
            redactor=redact_ai_secret,
            error_message_extractor=extract_ai_error_message,
        )
