# -*- coding: utf-8 -*-
"""AI gateway HTTP JSON transport helpers."""

from __future__ import annotations

import http.client
import json
import time
import urllib.error
import urllib.request
from shuying_app.services.ai_errors import AIPermanentError, AITransientError
from shuying_app.services.tls_context import (
    build_certificate_verification_message,
    is_certificate_verification_error,
    open_verified_url,
)


class AggregateAIAPITransportMixin:
    @staticmethod
    def raise_url_connection_error(label, endpoint, error):
        if is_certificate_verification_error(error):
            raise AIPermanentError(build_certificate_verification_message(endpoint, error)) from error
        raise AITransientError(f"{label}连接失败：{error.reason}") from error

    def post_gemini_native_json(self, endpoint, payload, provider, timeout=None):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        timeout = self.get_request_timeout(timeout)
        request = urllib.request.Request(
            endpoint,
            data=data,
            headers={
                "x-goog-api-key": provider["api_key"],
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "CineFlow-Pro/1.0",
                "Connection": "close",
            },
            method="POST",
        )
        try:
            with open_verified_url(request, timeout=timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            message = self.error_message_extractor(detail)
            error_message = f"Gemini 原生接口返回 {error.code}：{message}"
            if error.code in (408, 409, 413, 425, 429, 500, 502, 503, 504):
                raise AITransientError(error_message) from error
            raise AIPermanentError(error_message) from error
        except urllib.error.URLError as error:
            self.raise_url_connection_error("Gemini 原生接口", endpoint, error)
        except (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError) as error:
            raise AITransientError("Gemini 原生接口连接被服务器断开，请稍后重试；如果反复出现，请检查模型权限或令牌状态。") from error
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            excerpt = (body or "").strip().replace("\n", " ")[:180]
            raise AITransientError(f"Gemini 原生接口返回非 JSON 响应：{excerpt or 'empty response'}") from error

    def post_gemini_native_stream(
        self,
        endpoint,
        payload,
        provider,
        timeout=None,
        on_delta=None,
        should_stop_stream=None,
    ):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        timeout = self.get_request_timeout(timeout)
        request = urllib.request.Request(
            endpoint,
            data=data,
            headers={
                "x-goog-api-key": provider["api_key"],
                "Content-Type": "application/json",
                "Accept": "text/event-stream, application/json",
                "User-Agent": "CineFlow-Pro/1.0",
                "Connection": "close",
            },
            method="POST",
        )
        chunks = []
        raw_lines = []
        last_payload = None
        finish_reason = None
        safety_ratings = None
        usage = None
        stream_chars = 0
        last_emit_at = 0.0
        last_emit_chars = 0

        def emit_delta(piece="", force=False):
            nonlocal last_emit_at, last_emit_chars
            if not on_delta or not chunks:
                return True
            now = time.monotonic()
            if not force and now - last_emit_at < 0.18 and stream_chars - last_emit_chars < 260:
                return True
            full_text = "".join(chunks)
            last_emit_at = now
            last_emit_chars = stream_chars
            return on_delta(piece, full_text) is not False

        try:
            with open_verified_url(request, timeout=timeout) as response:
                for raw_line in response:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    if not line.startswith("data:"):
                        raw_lines.append(line)
                        continue
                    payload_text = line[5:].strip()
                    if not payload_text or payload_text == "[DONE]":
                        continue
                    try:
                        stream_payload = json.loads(payload_text)
                    except json.JSONDecodeError:
                        continue
                    last_payload = stream_payload
                    piece = self.extract_gemini_native_text(stream_payload)
                    usage = stream_payload.get("usageMetadata") or usage
                    for candidate in stream_payload.get("candidates") or []:
                        if isinstance(candidate, dict):
                            finish_reason = candidate.get("finishReason") or finish_reason
                            safety_ratings = candidate.get("safetyRatings") or safety_ratings
                    if not piece:
                        continue
                    chunks.append(piece)
                    stream_chars += len(piece)
                    if callable(should_stop_stream) and should_stop_stream("".join(chunks)):
                        break
                    if emit_delta(piece) is False:
                        break
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            message = self.error_message_extractor(detail)
            error_message = f"Gemini 原生接口返回 {error.code}：{message}"
            if error.code in (408, 409, 413, 425, 429, 500, 502, 503, 504):
                raise AITransientError(error_message) from error
            raise AIPermanentError(error_message) from error
        except urllib.error.URLError as error:
            self.raise_url_connection_error("Gemini 原生接口", endpoint, error)
        except (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError) as error:
            raise AITransientError("Gemini 原生接口连接被服务器断开，请稍后重试；如果反复出现，请检查模型权限或令牌状态。") from error

        emit_delta(force=True)
        content = "".join(chunks).strip()
        if content:
            choice = {
                "message": {"content": content},
                "finish_reason": self.normalize_gemini_native_finish_reason(finish_reason),
                "native_finish_reason": finish_reason,
            }
            if safety_ratings is not None:
                choice["safety_ratings"] = safety_ratings
            response_payload = {"choices": [choice]}
            if usage is not None:
                response_payload["usage"] = usage
            if isinstance(last_payload, dict) and last_payload.get("modelVersion"):
                response_payload["model"] = last_payload.get("modelVersion")
            return response_payload

        body = "\n".join(raw_lines).strip()
        try:
            parsed = json.loads(body) if body else {}
        except json.JSONDecodeError as error:
            excerpt = body.replace("\n", " ")[:180]
            raise AITransientError(f"Gemini 原生接口没有返回可展示的实时正文：{excerpt or 'empty response'}") from error
        converted = self.convert_gemini_native_response(parsed)
        if self.extract_text(converted):
            return converted
        raise AITransientError("Gemini 原生接口返回流式响应但没有正文内容。")

    def post_json(self, endpoint, payload, provider, timeout=None):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        timeout = self.get_request_timeout(timeout)
        request = urllib.request.Request(
            endpoint,
            data=data,
            headers={
                "Authorization": f"Bearer {provider['api_key']}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "CineFlow-Pro/1.0",
                "Connection": "close",
            },
            method="POST",
        )
        try:
            with open_verified_url(request, timeout=timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            message = self.error_message_extractor(detail)
            error_message = f"AI 接口返回 {error.code}：{message}"
            if error.code in (408, 409, 413, 425, 429, 500, 502, 503, 504):
                raise AITransientError(error_message) from error
            raise AIPermanentError(error_message) from error
        except urllib.error.URLError as error:
            self.raise_url_connection_error("AI 接口", endpoint, error)
        except (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError) as error:
            raise AITransientError("AI 聚合网关连接被服务器断开，请稍后重试；如果反复出现，请检查内部网关配置、模型权限或令牌状态。") from error
        parsed_sse = self.parse_sse_chat_response(body)
        if parsed_sse is not None:
            return parsed_sse
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            excerpt = (body or "").strip().replace("\n", " ")[:180]
            message = f"AI 接口返回空内容或非 JSON 响应：{excerpt or 'empty response'}"
            raise AITransientError(message) from error

    def post_chat_stream(
        self,
        endpoint,
        payload,
        provider,
        timeout=None,
        on_delta=None,
        should_stop_stream=None,
    ):
        payload = dict(payload or {})
        payload["stream"] = True
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        timeout = self.get_request_timeout(timeout)
        request = urllib.request.Request(
            endpoint,
            data=data,
            headers={
                "Authorization": f"Bearer {provider['api_key']}",
                "Content-Type": "application/json",
                "Accept": "text/event-stream, application/json",
                "User-Agent": "CineFlow-Pro/1.0",
                "Connection": "close",
            },
            method="POST",
        )
        chunks = []
        raw_lines = []
        usage = None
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
            with open_verified_url(request, timeout=timeout) as response:
                for raw_line in response:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    if not line.startswith("data:"):
                        raw_lines.append(line)
                        continue
                    payload_text = line[5:].strip()
                    if not payload_text or payload_text == "[DONE]":
                        continue
                    try:
                        stream_payload = json.loads(payload_text)
                    except json.JSONDecodeError:
                        continue
                    last_payload = stream_payload
                    if isinstance(stream_payload, dict) and stream_payload.get("usage"):
                        usage = stream_payload.get("usage")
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
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            message = self.error_message_extractor(detail)
            error_message = f"AI 接口返回 {error.code}：{message}"
            if error.code in (408, 409, 413, 425, 429, 500, 502, 503, 504):
                raise AITransientError(error_message) from error
            raise AIPermanentError(error_message) from error
        except urllib.error.URLError as error:
            self.raise_url_connection_error("AI 接口", endpoint, error)
        except (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError) as error:
            raise AITransientError("AI 聚合网关连接被服务器断开，请稍后重试；如果反复出现，请检查内部网关配置、模型权限或令牌状态。") from error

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
            if usage is not None:
                response_payload["usage"] = usage
            elif finish_metadata.get("usage") is not None:
                response_payload["usage"] = finish_metadata.get("usage")
            if isinstance(last_payload, dict):
                for key in ("id", "model", "object", "created"):
                    if key in last_payload:
                        response_payload[key] = last_payload.get(key)
            for key in ("id", "model", "object", "created"):
                if key in finish_metadata and key not in response_payload:
                    response_payload[key] = finish_metadata.get(key)
            return response_payload

        body = "\n".join(raw_lines).strip()
        parsed_sse = self.parse_sse_chat_response(body)
        if parsed_sse is not None:
            return parsed_sse
        try:
            return json.loads(body)
        except json.JSONDecodeError as error:
            excerpt = body.replace("\n", " ")[:180]
            message = f"AI 接口没有返回可展示的实时正文：{excerpt or 'empty response'}"
            raise AITransientError(message) from error

    def get_json(self, endpoint, provider):
        timeout = int(self.settings.get("request", {}).get("timeout", 60) or 60)
        request = urllib.request.Request(
            endpoint,
            headers={
                "Authorization": f"Bearer {provider['api_key']}",
                "Accept": "application/json",
                "User-Agent": "CineFlow-Pro/1.0",
                "Connection": "close",
            },
            method="GET",
        )
        try:
            with open_verified_url(request, timeout=timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            message = self.error_message_extractor(detail)
            error_message = f"AI 接口返回 {error.code}：{message}"
            if error.code in (408, 409, 413, 425, 429, 500, 502, 503, 504):
                raise AITransientError(error_message) from error
            raise AIPermanentError(error_message) from error
        except urllib.error.URLError as error:
            self.raise_url_connection_error("AI 接口", endpoint, error)
        except (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError) as error:
            raise AITransientError("AI 聚合网关连接被服务器断开，请稍后重试；如果反复出现，请检查内部网关配置、模型权限或令牌状态。") from error
        if not body.strip():
            return {}
        return json.loads(body)
