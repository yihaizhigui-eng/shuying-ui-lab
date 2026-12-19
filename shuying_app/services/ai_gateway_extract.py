# -*- coding: utf-8 -*-
"""AI gateway response text extraction helpers."""

from __future__ import annotations

from shuying_app.services.output_length_control import strip_output_length_control_sentinel

class AggregateAIAPIExtractMixin:
    def _extract_text_from_content(self, content):
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict):
                    value = item.get("text") or item.get("content")
                    if isinstance(value, str):
                        parts.append(value)
            return "".join(parts)
        return ""

    def _extract_text_from_choice(self, choice):
        if not isinstance(choice, dict):
            return ""
        message = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        delta = choice.get("delta") if isinstance(choice.get("delta"), dict) else {}
        for source in (message, delta, choice):
            content = source.get("content") if isinstance(source, dict) else None
            text = self._extract_text_from_content(content)
            if text:
                return text
        text = choice.get("text")
        return text if isinstance(text, str) else ""

    def extract_text(self, response):
        if hasattr(response, "model_dump"):
            response = response.model_dump()
        elif not isinstance(response, dict) and hasattr(response, "choices"):
            try:
                return strip_output_length_control_sentinel(
                    self._extract_text_from_content(response.choices[0].message.content)
                )
            except (AttributeError, IndexError, TypeError):
                return ""
        if isinstance(response, dict):
            choices = response.get("choices")
            if isinstance(choices, list):
                for choice in choices:
                    text = self._extract_text_from_choice(choice)
                    if text:
                        return strip_output_length_control_sentinel(text)
            text = response.get("output_text")
            if isinstance(text, str) and text:
                return strip_output_length_control_sentinel(text)
            text = response.get("text")
            if isinstance(text, str) and text:
                return strip_output_length_control_sentinel(text)
        return ""

    def extract_response_text(self, response):
        if isinstance(response, dict):
            output_text = response.get("output_text")
            if output_text:
                return strip_output_length_control_sentinel(output_text)
            output = response.get("output", [])
            if isinstance(output, list):
                parts = []
                for item in output:
                    for content in item.get("content", []) if isinstance(item, dict) else []:
                        if isinstance(content, dict) and content.get("text"):
                            parts.append(content["text"])
                return strip_output_length_control_sentinel("\n".join(parts))
        return ""
