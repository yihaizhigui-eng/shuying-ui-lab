# -*- coding: utf-8 -*-
"""AI gateway SSE chat response parser."""

from __future__ import annotations

import json
from shuying_app.services.ai_errors import AITransientError

class AggregateAIAPISSEMixin:
    def extract_sse_chat_payload_finish_metadata(self, payload):
        if not isinstance(payload, dict):
            return {}
        metadata = {}
        choices = payload.get("choices")
        if isinstance(choices, list):
            for choice in choices:
                if not isinstance(choice, dict):
                    continue
                finish_reason = choice.get("finish_reason")
                if finish_reason is not None:
                    metadata["finish_reason"] = finish_reason
                for key in ("finish_details", "native_finish_reason", "safety_ratings"):
                    if key in choice and choice.get(key) is not None:
                        metadata[key] = choice.get(key)
                break
        for key in ("usage", "model", "id", "object", "created"):
            if key in payload and payload.get(key) is not None:
                metadata[key] = payload.get(key)
        return metadata

    def extract_sse_chat_payload_delta(self, payload):
        if not isinstance(payload, dict):
            return ""
        chunks = []
        choices = payload.get("choices")
        if isinstance(choices, list):
            for choice in choices:
                if not isinstance(choice, dict):
                    continue
                delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
                message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
                for source in (delta, message, choice):
                    content = source.get("content") if isinstance(source, dict) else None
                    if isinstance(content, str) and content:
                        chunks.append(content)
                    elif isinstance(content, list):
                        for part in content:
                            if isinstance(part, dict):
                                value = part.get("text") or part.get("content")
                                if isinstance(value, str) and value:
                                    chunks.append(value)
                            elif isinstance(part, str) and part:
                                chunks.append(part)
                text_piece = choice.get("text")
                if isinstance(text_piece, str) and text_piece:
                    chunks.append(text_piece)
        output_text = payload.get("output_text")
        if isinstance(output_text, str) and output_text:
            chunks.append(output_text)
        return "".join(chunks)

    def parse_sse_chat_response(self, body):
        text = str(body or "")
        if not text.lstrip().startswith("data:"):
            return None
        chunks = []
        usage = None
        last_payload = None
        finish_metadata = {}
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            payload_text = line[5:].strip()
            if not payload_text or payload_text == "[DONE]":
                continue
            try:
                payload = json.loads(payload_text)
            except json.JSONDecodeError:
                continue
            last_payload = payload
            if isinstance(payload, dict) and payload.get("usage"):
                usage = payload.get("usage")
            if isinstance(payload, dict):
                finish_metadata.update(self.extract_sse_chat_payload_finish_metadata(payload))
            piece = self.extract_sse_chat_payload_delta(payload)
            if piece:
                chunks.append(piece)
        content = "".join(chunks).strip()
        if not content:
            raise AITransientError("AI 接口返回 SSE 流但没有正文内容。")
        choice = {"message": {"content": content}}
        if finish_metadata.get("finish_reason") is not None:
            choice["finish_reason"] = finish_metadata.get("finish_reason")
        for key in ("finish_details", "native_finish_reason", "safety_ratings"):
            if finish_metadata.get(key) is not None:
                choice[key] = finish_metadata.get(key)
        response = {"choices": [choice]}
        if usage is not None:
            response["usage"] = usage
        elif finish_metadata.get("usage") is not None:
            response["usage"] = finish_metadata.get("usage")
        if isinstance(last_payload, dict):
            for key in ("id", "model", "object", "created"):
                if key in last_payload:
                    response[key] = last_payload.get(key)
        for key in ("id", "model", "object", "created"):
            if key in finish_metadata and key not in response:
                response[key] = finish_metadata.get(key)
        return response
