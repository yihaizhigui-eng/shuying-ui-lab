# -*- coding: utf-8 -*-
"""Transport helpers for video-copywriting chat AI calls."""

from __future__ import annotations

import queue
import threading

from . import chat_ai_calls_config as cfg
from shuying_app.services.ai_gateway_task_profiles import get_ai_task_hard_timeout_slack, get_ai_task_profile


def extract_video_copywriting_ai_response_diagnostics(response):
    if hasattr(response, "model_dump"):
        try:
            response = response.model_dump()
        except Exception:
            response = {}
    diagnostics = {
        "finish_reason": "",
        "finish_details": "",
        "usage": None,
        "model": "",
    }
    if not isinstance(response, dict):
        return diagnostics
    diagnostics["usage"] = response.get("usage")
    diagnostics["model"] = str(response.get("model") or "").strip()
    choices = response.get("choices")
    if isinstance(choices, list) and choices:
        choice = choices[0] if isinstance(choices[0], dict) else {}
        diagnostics["finish_reason"] = str(choice.get("finish_reason") or "").strip()
        details = choice.get("finish_details")
        if details is None:
            details = choice.get("native_finish_reason")
        if details is not None:
            diagnostics["finish_details"] = str(details)[:360]
    return diagnostics


def format_video_copywriting_ai_usage_for_log(usage):
    if not isinstance(usage, dict):
        return ""
    parts = []
    for key in ("prompt_tokens", "completion_tokens", "total_tokens", "input_tokens", "output_tokens"):
        value = usage.get(key)
        if value is not None:
            parts.append(f"{key}={value}")
    return ", ".join(parts)


def is_video_copywriting_ai_incomplete_finish(response_diagnostics):
    if not isinstance(response_diagnostics, dict):
        return False
    markers = []
    for key in ("finish_reason", "finish_details"):
        value = str(response_diagnostics.get(key) or "").strip().lower()
        if value:
            markers.append(value)
    joined = " ".join(markers)
    if not joined:
        return False
    bad_markers = (
        "length",
        "max_tokens",
        "max-output",
        "max_output",
        "finish_reason_max_tokens",
        "content_filter",
        "safety",
        "recitation",
        "blocked",
    )
    return any(marker in joined for marker in bad_markers)


def call_video_copywriting_ai_with_deadline(self, ai, messages, hard_timeout=None, **kwargs):
    try:
        timeout = float(hard_timeout or 0)
    except (TypeError, ValueError):
        timeout = 0
    if timeout <= 0:
        return ai.chat(messages, **kwargs)

    result_queue = queue.Queue(maxsize=1)

    def run_call():
        try:
            result_queue.put((True, ai.chat(messages, **kwargs)))
        except BaseException as error:
            result_queue.put((False, error))

    thread = threading.Thread(target=run_call, name="shuying-video-copywriting-ai-call", daemon=True)
    thread.start()
    try:
        ok, value = result_queue.get(timeout=timeout)
    except queue.Empty as error:
        raise cfg.AITransientError(f"AI 聚合接口超过 {int(timeout)} 秒未响应。") from error
    if ok:
        return value
    raise value


def call_video_copywriting_chat_with_candidates(
    self,
    ai,
    messages,
    model_candidates,
    task_id,
    stage_label="",
    temperature=0.58,
    max_tokens=2600,
    rating_context=None,
    request_timeout=None,
    retries=None,
    retry_delays=None,
    on_stream_delta=None,
    task_kind=None,
    top_p=None,
    seed=None,
    output_length_contract=None,
):
    candidates = list(model_candidates or [])
    if len(candidates) > 1:
        try:
            self.append_backend_log(
                f"文案生成已按用户设置锁定当前模型，忽略 {len(candidates) - 1} 个备用候选。",
                level="WARN",
            )
        except Exception:
            pass
        candidates = candidates[:1]
    direct_full_generation = task_kind in {
        "video_copywriting_full_generation",
        "video_recognition_script_generation",
    }
    if direct_full_generation:
        candidates = candidates[:1]
    last_error = None
    blocked_provider_keys = getattr(self, "video_copywriting_chat_blocked_provider_keys", set()) or set()
    if not isinstance(blocked_provider_keys, set):
        blocked_provider_keys = set(blocked_provider_keys)
    if direct_full_generation:
        blocked_provider_keys = set()

    def active_provider_key():
        try:
            key, _provider = self.ai_api.get_provider()
            return str(key or "").strip()
        except Exception:
            return ""

    def candidate_provider_key(provider_key):
        return str(provider_key or active_provider_key() or "__active_provider__").strip()

    def is_account_level_error(error):
        if hasattr(self, "is_video_copywriting_account_level_ai_error"):
            try:
                return bool(self.is_video_copywriting_account_level_ai_error(error))
            except Exception:
                pass
        text = str(error or "").lower()
        account_markers = (
            "insufficient quota",
            "insufficient credits",
            "insufficient balance",
            "quota exceeded",
            "out of credits",
            "no credits",
            "billing",
            "payment required",
            "invalid api key",
            "invalid_api_key",
            "invalid token",
            "401",
            "402",
        )
        if any(marker in text for marker in account_markers):
            return True
        return "403" in text and any(marker in text for marker in ("quota", "balance", "credit", "billing", "api key"))
    for model_index, selected_model in enumerate(candidates, 1):
        if self.is_video_copywriting_chat_cancelled(task_id):
            raise RuntimeError("用户已取消当前文案生成。")
        runtime_model, provider_key = self.parse_video_copywriting_model_candidate(selected_model)
        resolved_provider_key = candidate_provider_key(provider_key)
        if resolved_provider_key in blocked_provider_keys:
            continue
        try:
            effective_request_timeout = request_timeout
            if effective_request_timeout is None and task_kind:
                effective_request_timeout = get_ai_task_profile(task_kind).get("request_timeout")
            hard_timeout = None
            if effective_request_timeout:
                hard_timeout = get_ai_task_hard_timeout_slack(effective_request_timeout)
            effective_retries = retries
            effective_retry_delays = retry_delays
            if not task_kind:
                if effective_retries is None:
                    effective_retries = 2
                if effective_retry_delays is None:
                    effective_retry_delays = (1.2, 2.8)
            call_kwargs = {
                "retries": effective_retries,
                "retry_delays": effective_retry_delays,
                "provider_key": provider_key,
                "model": runtime_model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "request_timeout": effective_request_timeout,
                "task_kind": task_kind,
            }
            if output_length_contract:
                call_kwargs["output_length_contract"] = output_length_contract
            if top_p is not None:
                call_kwargs["top_p"] = top_p
            if seed is not None:
                call_kwargs["seed"] = seed
            if on_stream_delta and hasattr(ai, "chat_stream"):
                try:
                    response = ai.chat_stream(messages, on_delta=on_stream_delta, **call_kwargs)
                except Exception as stream_error:
                    if self.is_video_copywriting_chat_cancelled(task_id):
                        raise
                    if direct_full_generation:
                        self.append_backend_log(
                            f"文案生成{stage_label}实时返回不可用，已按单次生成规则停止，不再补打第二次请求：{cfg.redact_ai_secret(str(stream_error))[:180]}",
                            level="ERROR",
                        )
                        raise
                    else:
                        self.append_backend_log(
                            f"文案生成{stage_label}实时返回不可用，已自动回退完整返回：{cfg.redact_ai_secret(str(stream_error))[:180]}",
                            level="WARN",
                        )
                    response = self.call_video_copywriting_ai_with_deadline(
                        ai,
                        messages,
                        hard_timeout=hard_timeout,
                        **call_kwargs,
                    )
            else:
                response = self.call_video_copywriting_ai_with_deadline(
                    ai,
                    messages,
                    hard_timeout=hard_timeout,
                    **call_kwargs,
                )
            response_diagnostics = extract_video_copywriting_ai_response_diagnostics(response)
            extracted_text = self.ai_api.extract_text(response)
            if direct_full_generation:
                result = str(extracted_text or "").strip()
                try:
                    finish_reason = response_diagnostics.get("finish_reason") or "unknown"
                    finish_details = response_diagnostics.get("finish_details") or ""
                    usage_text = format_video_copywriting_ai_usage_for_log(response_diagnostics.get("usage"))
                    response_model = response_diagnostics.get("model") or runtime_model or selected_model
                    level = "WARN" if finish_reason.lower() in {"length", "content_filter", "safety", "stop_sequence"} else "INFO"
                    detail_text = f"，finish_details={finish_details}" if finish_details else ""
                    usage_suffix = f"，usage=({usage_text})" if usage_text else ""
                    self.append_backend_log(
                        f"文案生成{stage_label}返回诊断：model={response_model}，finish_reason={finish_reason}{detail_text}，正文字符={len(result)}{usage_suffix}。",
                        level=level,
                    )
                except Exception:
                    pass
            else:
                result = self.clean_video_copywriting_ai_text(
                    extracted_text,
                    rating_context=rating_context,
                )
            if not result:
                raise cfg.AITransientError("模型没有返回内容。")
            if direct_full_generation and is_video_copywriting_ai_incomplete_finish(response_diagnostics):
                finish_reason = response_diagnostics.get("finish_reason") or "unknown"
                finish_details = response_diagnostics.get("finish_details") or ""
                detail_text = f"，详情={finish_details}" if finish_details else ""
                raise cfg.AITransientError(
                    f"模型返回未完整完成，已阻止输出半截文案：finish_reason={finish_reason}{detail_text}"
                )
            if self.is_video_copywriting_chat_cancelled(task_id):
                raise RuntimeError("用户已取消当前文案生成。")
            return result, selected_model
        except Exception as error:
            last_error = error
            if self.is_video_copywriting_chat_cancelled(task_id):
                raise
            if is_account_level_error(error):
                self.append_backend_log(
                    f"文案生成{stage_label}当前 API 账号不可用，已停止生成且不切换模型：{cfg.redact_ai_secret(str(error))[:220]}",
                    level="WARN",
                )
                break
            if not cfg.is_retryable_ai_error(error):
                break
            continue
    raise last_error or RuntimeError("模型没有返回内容。")
