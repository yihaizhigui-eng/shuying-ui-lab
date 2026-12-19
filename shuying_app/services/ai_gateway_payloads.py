# -*- coding: utf-8 -*-
"""AI gateway chat payload and LiteLLM request helpers."""

from __future__ import annotations

import json
import time
import re
from shuying_app.services.ai_errors import AITransientError
from shuying_app.services.ai_models import (
    is_glm_openai_chat_model,
    is_gemini_25_model,
    is_gemini_3_model,
    is_gemini_model,
    is_gpt_model,
    is_openai_reasoning_model,
    normalize_ai_model_alias,
)
from shuying_app.services.ai_gateway_task_profiles import (
    get_ai_task_gateway_system_prompt,
    get_ai_task_payload_overrides,
    strip_ai_task_internal_options,
)
from shuying_app.services.output_length_control import (
    OUTPUT_LENGTH_CONTRACT_OPTION_KEYS,
    apply_output_length_contract_to_payload,
    apply_output_length_contract_to_responses_payload,
    coerce_output_length_contract,
    infer_output_length_contract_from_messages,
)

class AggregateAIAPIPayloadsMixin:
    GEMINI_THINKING_OPTION_KEYS = (
        "gemini_thinking_level",
        "gemini_thinking_budget",
        "gemini_include_thoughts",
    )

    GEMINI_25_THINKING_BUDGETS = {
        "minimal": 1024,
        "low": 1024,
        "medium": 8192,
        "high": 24576,
    }

    def is_google_gemini_provider(self, provider):
        base_url = str(provider.get("base_url", "") or "").strip().lower()
        return "generativelanguage.googleapis.com" in base_url

    def should_send_gemini_openai_extra_body_thinking(self, provider):
        base_url = str(provider.get("base_url", "") or "").strip().lower()
        if self.is_google_gemini_provider(provider):
            return True
        if provider.get("gemini_thinking_transport") == "google_extra_body":
            return True
        return "service.invalid" in base_url

    def should_use_gemini_native(self, provider, model):
        if not is_gemini_model(model):
            return False
        if str(provider.get("api_type", "openai-compatible")) != "openai-compatible":
            return False
        if not self.is_google_gemini_provider(provider):
            return False
        return bool(self.get_gemini_native_base_url(provider))

    def normalize_gemini_thinking_level(self, value, default="low"):
        level = str(value or "").strip().lower()
        aliases = {
            "": default,
            "none": "minimal",
            "off": "minimal",
            "disable": "minimal",
            "disabled": "minimal",
            "min": "minimal",
            "fast": "low",
            "balance": "medium",
            "balanced": "medium",
            "max": "high",
            "deep": "high",
            "低": "low",
            "中": "medium",
            "高": "high",
        }
        level = aliases.get(level, level)
        if level not in {"minimal", "low", "medium", "high"}:
            return default
        return level

    def parse_gemini_thinking_budget(self, value):
        if value is None or value == "":
            return None
        try:
            budget = int(float(value))
        except (TypeError, ValueError):
            return None
        return max(-1, min(budget, 32768))

    def parse_gemini_include_thoughts(self, value):
        if isinstance(value, bool):
            return value
        text = str(value or "").strip().lower()
        return text in {"1", "true", "yes", "on", "include", "show"}

    def pop_gemini_thinking_options(self, payload):
        options = {}
        for key in self.GEMINI_THINKING_OPTION_KEYS:
            if key in payload:
                options[key] = payload.pop(key)
        return options

    def build_gemini_native_thinking_config(self, model, options=None):
        options = dict(options or {})
        level = self.normalize_gemini_thinking_level(options.get("gemini_thinking_level"), default="low")
        include_thoughts = self.parse_gemini_include_thoughts(options.get("gemini_include_thoughts"))
        thinking_config = {"includeThoughts": include_thoughts}
        if is_gemini_3_model(model):
            thinking_config["thinkingLevel"] = level.upper()
            return thinking_config

        explicit_budget = self.parse_gemini_thinking_budget(options.get("gemini_thinking_budget"))
        if explicit_budget is None:
            explicit_budget = self.GEMINI_25_THINKING_BUDGETS.get(level, self.GEMINI_25_THINKING_BUDGETS["low"])
        thinking_config["thinkingBudget"] = explicit_budget
        return thinking_config

    def build_gemini_openai_thinking_config(self, model, options=None):
        options = dict(options or {})
        level = self.normalize_gemini_thinking_level(options.get("gemini_thinking_level"), default="low")
        thinking_config = {
            "include_thoughts": self.parse_gemini_include_thoughts(options.get("gemini_include_thoughts"))
        }
        if is_gemini_3_model(model):
            thinking_config["thinking_level"] = level
            return thinking_config

        explicit_budget = self.parse_gemini_thinking_budget(options.get("gemini_thinking_budget"))
        if explicit_budget is None:
            explicit_budget = self.GEMINI_25_THINKING_BUDGETS.get(level, self.GEMINI_25_THINKING_BUDGETS["low"])
        thinking_config["thinking_budget"] = explicit_budget
        return thinking_config

    def apply_gemini_openai_thinking_options(self, provider, payload, options):
        model = payload.get("model")
        if not is_gemini_model(model):
            return
        level = self.normalize_gemini_thinking_level(options.get("gemini_thinking_level"), default="low")
        if self.should_send_gemini_openai_extra_body_thinking(provider):
            extra_body = dict(payload.get("extra_body") or {})
            google = dict(extra_body.get("google") or {})
            thinking_config = dict(google.get("thinking_config") or {})
            thinking_config.update(self.build_gemini_openai_thinking_config(model, options))
            google["thinking_config"] = thinking_config
            extra_body["google"] = google
            payload["extra_body"] = extra_body
            payload.pop("reasoning_effort", None)
            return
        if level == "minimal":
            level = "low"
        payload.setdefault("reasoning_effort", level)

    def apply_gemini_thinking_options(self, provider, payload):
        options = self.pop_gemini_thinking_options(payload)
        model = payload.get("model")
        if not options or not is_gemini_model(model):
            return payload
        if self.should_use_gemini_native(provider, model):
            payload["_gemini_thinking_config"] = self.build_gemini_native_thinking_config(model, options)
        else:
            self.apply_gemini_openai_thinking_options(provider, payload, options)
        return payload

    def normalize_glm_thinking_config(self, value):
        if isinstance(value, dict):
            mode = str(value.get("type") or "").strip().lower()
            if mode in {"enabled", "disabled"}:
                normalized = dict(value)
                normalized["type"] = mode
                return normalized
        text = str(value or "").strip().lower()
        if text in {"enabled", "enable", "on", "true", "1", "yes", "thinking"}:
            return {"type": "enabled"}
        if text in {"disabled", "disable", "off", "false", "0", "no", "non-thinking"}:
            return {"type": "disabled"}
        return None

    def apply_glm_extra_body_options(self, payload):
        extra_body = payload.get("extra_body")
        if not isinstance(extra_body, dict):
            return
        if "thinking" not in payload and "thinking" in extra_body:
            payload["thinking"] = extra_body.get("thinking")
        if "reasoning_effort" not in payload and "reasoning_effort" in extra_body:
            payload["reasoning_effort"] = extra_body.get("reasoning_effort")

    def apply_glm_openai_chat_compatibility(self, payload):
        model = payload.get("model")
        if not is_glm_openai_chat_model(model):
            return payload
        self.apply_glm_extra_body_options(payload)
        max_completion_tokens = payload.pop("max_completion_tokens", None)
        if max_completion_tokens:
            payload["max_tokens"] = max_completion_tokens
        thinking = self.normalize_glm_thinking_config(payload.get("thinking"))
        if thinking is None:
            # GLM-5.x enables thinking by default. For commercial copywriting and
            # short connection tests, default to direct content so output tokens
            # are not consumed entirely by reasoning_content.
            thinking = {"type": "disabled"}
        payload["thinking"] = thinking
        if thinking.get("type") == "disabled":
            payload.pop("reasoning_effort", None)
        for key in (
            "extra_body",
            "_gemini_thinking_config",
            "gemini_thinking_level",
            "gemini_thinking_budget",
            "gemini_include_thoughts",
            "input",
        ):
            payload.pop(key, None)
        payload["messages"] = list(payload.get("messages") or [])
        payload["stream"] = bool(payload.get("stream", False))
        return payload

    def split_gemini_data_url(self, url):
        text = str(url or "").strip()
        match = re.match(r"^data:([^;,]+);base64,(.+)$", text, flags=re.IGNORECASE | re.DOTALL)
        if not match:
            return "", ""
        return match.group(1).strip() or "application/octet-stream", match.group(2).strip()

    def openai_content_part_to_gemini_part(self, part):
        if isinstance(part, str):
            return {"text": part}
        if not isinstance(part, dict):
            return None
        part_type = str(part.get("type") or "").strip()
        if part_type == "text" or "text" in part:
            text = part.get("text")
            return {"text": str(text or "")} if text is not None else None
        if part_type in {"image_url", "video_url"} or part.get("image_url") or part.get("video_url"):
            payload = part.get("image_url") or part.get("video_url") or {}
            if isinstance(payload, dict):
                url = payload.get("url") or payload.get("uri") or payload.get("fileUri")
                mime_type = payload.get("mime_type") or payload.get("mimeType") or ""
            else:
                url = payload
                mime_type = ""
            mime, data = self.split_gemini_data_url(url)
            if data:
                return {"inlineData": {"mimeType": mime_type or mime, "data": data}}
            if url:
                return {"fileData": {"mimeType": mime_type or ("video/mp4" if part_type == "video_url" else "image/jpeg"), "fileUri": str(url)}}
        if part_type == "input_audio" or part.get("input_audio"):
            payload = part.get("input_audio") or {}
            if isinstance(payload, dict):
                data = payload.get("data")
                fmt = str(payload.get("format") or "wav").strip().lower()
                mime_type = payload.get("mime_type") or payload.get("mimeType") or f"audio/{fmt}"
                if data:
                    return {"inlineData": {"mimeType": mime_type, "data": str(data)}}
        return None

    def openai_message_content_to_gemini_parts(self, content):
        if isinstance(content, list):
            parts = []
            for item in content:
                converted = self.openai_content_part_to_gemini_part(item)
                if converted:
                    parts.append(converted)
            return parts or [{"text": ""}]
        return [{"text": str(content or "")}]

    def build_gemini_native_payload(self, messages, chat_payload):
        system_parts = []
        contents = []
        for message in messages or []:
            if not isinstance(message, dict):
                continue
            role = str(message.get("role") or "user").strip().lower()
            parts = self.openai_message_content_to_gemini_parts(message.get("content"))
            if role == "system":
                system_parts.extend(parts)
                continue
            gemini_role = "model" if role in {"assistant", "model"} else "user"
            if contents and contents[-1].get("role") == gemini_role:
                contents[-1].setdefault("parts", []).extend(parts)
            else:
                contents.append({"role": gemini_role, "parts": parts})
        if not contents:
            contents = [{"role": "user", "parts": [{"text": ""}]}]
        generation_config = {
            "temperature": chat_payload.get("temperature"),
            "maxOutputTokens": chat_payload.get("max_tokens"),
            "topP": chat_payload.get("top_p"),
            "topK": chat_payload.get("top_k"),
        }
        stop = chat_payload.get("stop") or chat_payload.get("stop_sequences")
        if stop:
            generation_config["stopSequences"] = stop if isinstance(stop, list) else [stop]
        generation_config = {key: value for key, value in generation_config.items() if value is not None}
        thinking_config = chat_payload.get("_gemini_thinking_config")
        if not isinstance(thinking_config, dict):
            thinking_config = self.build_gemini_native_thinking_config(chat_payload.get("model"), chat_payload)
        if thinking_config:
            generation_config["thinkingConfig"] = dict(thinking_config)
        native_payload = {"contents": contents, "generationConfig": generation_config}
        if system_parts:
            native_payload["systemInstruction"] = {"parts": system_parts}
        return native_payload

    def normalize_gemini_native_finish_reason(self, finish_reason):
        value = str(finish_reason or "").strip().upper()
        if not value:
            return None
        if value == "STOP":
            return "stop"
        if value in {"MAX_TOKENS", "MAX_OUTPUT_TOKENS"}:
            return "length"
        if value in {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}:
            return "content_filter"
        return value.lower()

    def extract_gemini_native_text(self, payload):
        if not isinstance(payload, dict):
            return ""
        chunks = []
        for candidate in payload.get("candidates") or []:
            if not isinstance(candidate, dict):
                continue
            content = candidate.get("content") if isinstance(candidate.get("content"), dict) else {}
            for part in content.get("parts") or []:
                if not isinstance(part, dict) or part.get("thought"):
                    continue
                text = part.get("text")
                if isinstance(text, str) and text:
                    chunks.append(text)
        return "".join(chunks)

    def convert_gemini_native_response(self, payload):
        text = self.extract_gemini_native_text(payload).strip()
        finish_reason = None
        safety_ratings = None
        if isinstance(payload, dict):
            for candidate in payload.get("candidates") or []:
                if isinstance(candidate, dict):
                    finish_reason = candidate.get("finishReason") or finish_reason
                    safety_ratings = candidate.get("safetyRatings") or safety_ratings
                    break
        choice = {
            "message": {"content": text},
            "finish_reason": self.normalize_gemini_native_finish_reason(finish_reason),
            "native_finish_reason": finish_reason,
        }
        if safety_ratings is not None:
            choice["safety_ratings"] = safety_ratings
        response = {"choices": [choice]}
        if isinstance(payload, dict):
            if payload.get("usageMetadata") is not None:
                response["usage"] = payload.get("usageMetadata")
            if payload.get("modelVersion"):
                response["model"] = payload.get("modelVersion")
        return response

    def apply_gateway_task_system_prompt(self, messages, task_kind):
        prompt = get_ai_task_gateway_system_prompt(task_kind)
        current_messages = list(messages or [])
        if not prompt:
            return current_messages
        if current_messages and isinstance(current_messages[0], dict) and current_messages[0].get("role") == "system":
            first = dict(current_messages[0])
            first["content"] = str(first.get("content") or "").rstrip() + "\n\n" + prompt
            return [first] + current_messages[1:]
        return [{"role": "system", "content": prompt}] + current_messages

    def is_request_model_placeholder(self, model):
        value = str(model or "").strip()
        if value in {
            "",
            "自动",
            "鑷姩",
            "自动选择模型",
            "自动选择最快视觉模型",
            "未识别到视觉模型",
        }:
            return True
        if value and set(value) == {"?"}:
            return True
        return "自动选择" in value or "未识别到" in value

    def normalize_request_model_alias(self, model):
        return normalize_ai_model_alias(model)

    def resolve_request_model(self, provider, requested_model=None):
        requested_model = self.normalize_request_model_alias(requested_model)
        if requested_model and not self.is_request_model_placeholder(requested_model):
            return requested_model
        provider_model = self.normalize_request_model_alias(provider.get("model", ""))
        if provider_model and not self.is_request_model_placeholder(provider_model):
            return provider_model
        options = provider.get("model_options", [])
        if isinstance(options, str):
            options = [item.strip() for item in options.replace("，", ",").replace("；", ";").replace("\n", ",").split(",") if item.strip()]
        if isinstance(options, (list, tuple)):
            for option in options:
                option = self.normalize_request_model_alias(option)
                if option and not self.is_request_model_placeholder(option):
                    return option
        return ""

    def build_chat_payload(self, messages, provider_key=None, **overrides):
        gateway_task_kind = overrides.pop("_gateway_task_kind", None)
        original_messages = list(messages or [])
        for key in ("request_timeout", "_request_timeout", "transport_timeout", "_transport_timeout"):
            overrides.pop(key, None)
        length_contract = None
        for key in OUTPUT_LENGTH_CONTRACT_OPTION_KEYS:
            if key in overrides and length_contract is None:
                length_contract = coerce_output_length_contract(overrides.pop(key), task_kind=gateway_task_kind)
            else:
                overrides.pop(key, None)
        strip_ai_task_internal_options(overrides)
        if length_contract is None:
            length_contract = infer_output_length_contract_from_messages(
                original_messages,
                task_kind=gateway_task_kind,
            )
        messages = self.apply_gateway_task_system_prompt(messages, gateway_task_kind)
        _, provider = self.get_provider(provider_key)
        request_config = dict(self.settings.get("request", {}))
        model = self.resolve_request_model(provider, overrides.pop("model", None))
        payload = {
            "model": model,
            "messages": messages,
            "temperature": overrides.pop("temperature", request_config.get("temperature", 0.7)),
            "max_tokens": overrides.pop("max_tokens", request_config.get("max_tokens", 2000)),
            "stream": False,
        }
        provider_payload_overrides = provider.get("payload_overrides", {})
        if isinstance(provider_payload_overrides, dict):
            payload.update(provider_payload_overrides)
        task_payload_overrides = get_ai_task_payload_overrides(gateway_task_kind, model=model)
        if isinstance(task_payload_overrides, dict):
            payload.update(task_payload_overrides)
        payload.update({key: value for key, value in overrides.items() if value is not None})
        if length_contract:
            payload = apply_output_length_contract_to_payload(
                payload,
                provider=provider,
                task_kind=gateway_task_kind,
                contract=length_contract,
            )
        if (
            gateway_task_kind in {
                "video_copywriting_full_generation",
                "video_recognition_script_generation",
                "video_recognition_script_quality_review",
            }
            and (is_gpt_model(model) or is_openai_reasoning_model(model))
            and payload.get("max_tokens")
            and "max_completion_tokens" not in payload
        ):
            payload["max_completion_tokens"] = payload.get("max_tokens")
        self.apply_gemini_thinking_options(provider, payload)
        self.apply_glm_openai_chat_compatibility(payload)
        return payload

    def litellm_chat(self, messages, provider_key=None, provider=None, **overrides):
        litellm_module = self.litellm_loader()
        if litellm_module is None:
            raise ValueError("当前环境未安装 LiteLLM，暂时无法使用该适配器。")
        key, active_provider = self.get_provider(provider_key)
        provider = provider or active_provider
        timeout = self.pop_request_timeout_override(overrides)
        payload = self.build_chat_payload(messages, provider_key=key, **overrides)
        request_kwargs = dict(payload)
        request_kwargs["timeout"] = timeout
        request_kwargs["api_key"] = provider.get("api_key", "")
        if provider.get("base_url"):
            request_kwargs["api_base"] = provider.get("base_url")
        try:
            response = litellm_module.completion(**request_kwargs)
        except Exception as error:
            message = self.redactor(str(error))
            if self.retry_checker(error):
                raise AITransientError(message) from error
            raise RuntimeError(message) from error
        if hasattr(response, "model_dump"):
            return response.model_dump()
        if isinstance(response, dict):
            return response
        return json.loads(json.dumps(response, default=lambda item: getattr(item, "__dict__", str(item))))

    def litellm_chat_stream(self, messages, provider_key=None, provider=None, on_delta=None, **overrides):
        litellm_module = self.litellm_loader()
        if litellm_module is None:
            raise ValueError("当前环境未安装 LiteLLM，暂时无法使用该适配器。")
        key, active_provider = self.get_provider(provider_key)
        provider = provider or active_provider
        timeout = self.pop_request_timeout_override(overrides)
        should_stop_stream = overrides.pop("_stream_should_stop", None)
        overrides["stream"] = True
        payload = self.build_chat_payload(messages, provider_key=key, **overrides)
        request_kwargs = dict(payload)
        request_kwargs["timeout"] = timeout
        request_kwargs["api_key"] = provider.get("api_key", "")
        if provider.get("base_url"):
            request_kwargs["api_base"] = provider.get("base_url")
        chunks = []
        last_payload = None
        finish_metadata = {}
        stream_chars = 0
        last_emit_at = 0.0
        last_emit_chars = 0

        def emit_delta(piece="", force=False):
            nonlocal last_emit_at, last_emit_chars
            if not on_delta or not chunks:
                return True
            now = time.monotonic()
            if (
                not force
                and now - last_emit_at < 0.18
                and stream_chars - last_emit_chars < 260
            ):
                return True
            full_text = "".join(chunks)
            last_emit_at = now
            last_emit_chars = stream_chars
            return on_delta(piece, full_text) is not False

        try:
            response = litellm_module.completion(**request_kwargs)
            if isinstance(response, dict) or hasattr(response, "model_dump"):
                return response.model_dump() if hasattr(response, "model_dump") else response
            for item in response:
                if hasattr(item, "model_dump"):
                    stream_payload = item.model_dump()
                elif isinstance(item, dict):
                    stream_payload = item
                else:
                    stream_payload = json.loads(json.dumps(item, default=lambda part: getattr(part, "__dict__", str(part))))
                last_payload = stream_payload
                if isinstance(stream_payload, dict):
                    finish_metadata.update(self.extract_sse_chat_payload_finish_metadata(stream_payload))
                piece = self.extract_sse_chat_payload_delta(stream_payload)
                if not piece:
                    continue
                chunks.append(piece)
                stream_chars += len(piece)
                if callable(should_stop_stream) and should_stop_stream("".join(chunks)):
                    break
                if emit_delta(piece) is False:
                    break
        except Exception as error:
            message = self.redactor(str(error))
            if self.retry_checker(error):
                raise AITransientError(message) from error
            raise RuntimeError(message) from error
        emit_delta(force=True)
        content = "".join(chunks).strip()
        if content:
            choice = {"message": {"content": content}}
            if finish_metadata.get("finish_reason") is not None:
                choice["finish_reason"] = finish_metadata.get("finish_reason")
            for key in ("finish_details", "native_finish_reason", "safety_ratings"):
                if finish_metadata.get(key) is not None:
                    choice[key] = finish_metadata.get(key)
            response_payload = {"choices": [choice]}
            if isinstance(last_payload, dict):
                for key in ("id", "model", "object", "created", "usage"):
                    if key in last_payload:
                        response_payload[key] = last_payload.get(key)
            if "usage" not in response_payload and finish_metadata.get("usage") is not None:
                response_payload["usage"] = finish_metadata.get("usage")
            for key in ("id", "model", "object", "created"):
                if key in finish_metadata and key not in response_payload:
                    response_payload[key] = finish_metadata.get(key)
            return response_payload
        if isinstance(last_payload, dict):
            return last_payload
        raise AITransientError("AI 接口返回流式响应但没有正文内容。")

    def chat(self, messages, provider_key=None, **overrides):
        key, provider = self.get_provider(provider_key)
        requested_model = self.resolve_request_model(provider, overrides.get("model"))
        if requested_model and not overrides.get("model"):
            overrides["model"] = requested_model
        api_type = provider.get("api_type", "openai-compatible")
        if api_type == "litellm":
            if not provider.get("api_key"):
                raise ValueError("请先填写 AI API 令牌。")
            if not requested_model:
                raise ValueError("当前平台还没有识别到可用模型，请先在设置里点击“识别模型”或“测试连接”。")
            return self.litellm_chat(messages, provider_key=key, provider=provider, **overrides)
        if api_type != "openai-compatible":
            raise ValueError(f"{provider.get('name', key)} 暂未接入专用协议，请先使用 OpenAI 兼容接口。")
        if not provider.get("base_url"):
            raise ValueError("当前聚合平台还没有填写 URL，请先到设置里填写聚合接口 URL。")
        if not provider.get("api_key"):
            raise ValueError("请先填写 AI API 令牌。")
        if not requested_model:
            raise ValueError("当前平台还没有识别到可用模型，请先在设置里点击“识别模型”或“测试连接”。")

        timeout = self.pop_request_timeout_override(overrides)
        payload = self.build_chat_payload(messages, provider_key=key, **overrides)
        if self.should_use_gemini_native(provider, payload.get("model") or requested_model):
            native_payload = self.build_gemini_native_payload(payload.get("messages") or messages, payload)
            native_endpoint = self.get_gemini_native_endpoint(provider, payload.get("model") or requested_model, stream=False)
            native_response = self.post_gemini_native_json(native_endpoint, native_payload, provider, timeout=timeout)
            return self.convert_gemini_native_response(native_response)
        return self.post_json(self.get_chat_endpoint(provider), payload, provider, timeout=timeout)

    def chat_stream(self, messages, provider_key=None, on_delta=None, **overrides):
        should_stop_stream = overrides.pop("_stream_should_stop", None)
        key, provider = self.get_provider(provider_key)
        requested_model = self.resolve_request_model(provider, overrides.get("model"))
        if requested_model and not overrides.get("model"):
            overrides["model"] = requested_model
        api_type = provider.get("api_type", "openai-compatible")
        if api_type == "litellm":
            if not provider.get("api_key"):
                raise ValueError("请先填写 AI API 令牌。")
            if not requested_model:
                raise ValueError("当前平台还没有识别到可用模型，请先在设置里点击“识别模型”或“测试连接”。")
            return self.litellm_chat_stream(
                messages,
                provider_key=key,
                provider=provider,
                on_delta=on_delta,
                _stream_should_stop=should_stop_stream,
                **overrides,
            )
        if api_type != "openai-compatible":
            raise ValueError(f"{provider.get('name', key)} 暂未接入专用协议，请先使用 OpenAI 兼容接口。")
        if not provider.get("base_url"):
            raise ValueError("当前聚合平台还没有填写 URL，请先到设置里填写聚合接口 URL。")
        if not provider.get("api_key"):
            raise ValueError("请先填写 AI API 令牌。")
        if not requested_model:
            raise ValueError("当前平台还没有识别到可用模型，请先在设置里点击“识别模型”或“测试连接”。")

        timeout = self.pop_request_timeout_override(overrides)
        overrides["stream"] = True
        payload = self.build_chat_payload(messages, provider_key=key, **overrides)
        if self.should_use_gemini_native(provider, payload.get("model") or requested_model):
            native_payload = self.build_gemini_native_payload(payload.get("messages") or messages, payload)
            native_endpoint = self.get_gemini_native_endpoint(provider, payload.get("model") or requested_model, stream=True)
            return self.post_gemini_native_stream(
                native_endpoint,
                native_payload,
                provider,
                timeout=timeout,
                on_delta=on_delta,
                should_stop_stream=should_stop_stream,
            )
        return self.post_chat_stream(
            self.get_chat_endpoint(provider),
            payload,
            provider,
            timeout=timeout,
            on_delta=on_delta,
            should_stop_stream=should_stop_stream,
        )

    def responses(self, input_text, provider_key=None, **overrides):
        gateway_task_kind = overrides.pop("_gateway_task_kind", None)
        key, provider = self.get_provider(provider_key)
        requested_model = self.resolve_request_model(provider, overrides.get("model"))
        if requested_model and not overrides.get("model"):
            overrides["model"] = requested_model
        if provider.get("api_type") != "openai-compatible":
            raise ValueError(f"{provider.get('name', key)} 暂未接入专用协议，请先使用 OpenAI 兼容接口。")
        if not provider.get("base_url"):
            raise ValueError("当前聚合平台还没有填写 URL，请先到设置里填写聚合接口 URL。")
        if not provider.get("api_key"):
            raise ValueError("请先填写 AI API 令牌。")
        if not requested_model:
            raise ValueError("当前平台还没有识别到可用模型，请先在设置里点击“识别模型”或“测试连接”。")

        timeout = self.pop_request_timeout_override(overrides)
        length_contract = None
        for option_key in OUTPUT_LENGTH_CONTRACT_OPTION_KEYS:
            if option_key in overrides and length_contract is None:
                length_contract = coerce_output_length_contract(overrides.pop(option_key), task_kind=gateway_task_kind)
            else:
                overrides.pop(option_key, None)
        if length_contract is None:
            length_contract = infer_output_length_contract_from_messages(
                [{"role": "user", "content": input_text}],
                task_kind=gateway_task_kind,
            )
        strip_ai_task_internal_options(overrides)
        payload = {"model": overrides.pop("model", None) or requested_model, "input": input_text}
        payload.update({key: value for key, value in overrides.items() if value is not None})
        if length_contract:
            payload = apply_output_length_contract_to_responses_payload(
                payload,
                provider=provider,
                task_kind=gateway_task_kind,
                contract=length_contract,
            )
        return self.post_json(self.get_responses_endpoint(provider), payload, provider, timeout=timeout)

    def models(self, provider_key=None):
        key, provider = self.get_provider(provider_key)
        if provider.get("api_type") != "openai-compatible":
            raise ValueError(f"{provider.get('name', key)} 暂未接入专用协议，请先使用 OpenAI 兼容接口。")
        if not provider.get("base_url"):
            raise ValueError("当前聚合平台还没有填写 URL，请先到设置里填写聚合接口 URL。")
        if not provider.get("api_key"):
            raise ValueError("请先填写 AI API 令牌。")
        return self.get_json(self.get_models_endpoint(provider), provider)
