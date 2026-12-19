# -*- coding: utf-8 -*-
"""Wash text spacing and similarity normalization."""

from __future__ import annotations

import difflib
import html
import math
import re
import unicodedata

WASH_SIMILARITY_LIMIT = 0.45


def configure_wash_similarity_normalize_dependencies(**deps):
    global WASH_SIMILARITY_LIMIT
    if "WASH_SIMILARITY_LIMIT" in deps:
        WASH_SIMILARITY_LIMIT = deps["WASH_SIMILARITY_LIMIT"]


class WashSimilarityNormalizeMixin:
    def clean_wash_line_spacing(self, line):
        line = str(line or "").replace("\u3000", " ").strip()
        line = line.replace("**", "")
        line = re.sub(r"(?<=[\u4e00-\u9fff]) +(?=[\u4e00-\u9fff])", "", line)
        line = re.sub(r" +([，。！？；：、,.!?;])", r"\1", line)
        line = re.sub(r"([（【《「『]) +", r"\1", line)
        line = re.sub(r" +([）】》」』])", r"\1", line)
        return line

    def normalize_wash_text_spacing(self, text):
        lines = [self.clean_wash_line_spacing(line) for line in str(text or "").splitlines()]
        return "\n".join(lines).strip()

    def remove_blank_wash_lines(self, text):
        return "\n".join(line for line in self.normalize_wash_text_spacing(text).splitlines() if line.strip()).strip()

    def normalize_wash_paragraph_breaks(self, text, limit=68):
        output = []
        for raw_line in str(text or "").splitlines():
            line = self.clean_wash_line_spacing(raw_line)
            if not line:
                if output and output[-1] != "":
                    output.append("")
                continue
            if line.startswith("["):
                output.append(line)
                continue
            output.extend(self.split_wash_line_by_pause(line, limit))
        return "\n".join(output).strip()

    def is_wash_metrics_payload_line(self, line):
        text = str(line or "").strip()
        if not text:
            return False
        if "SHUYING_METRICS_JSON" in text:
            return True
        if text.startswith("{") and any(key in text for key in ("increment_ratio", "dialogue_ratio", "word_count")):
            return True
        return False

    def split_wash_dialogue_line(self, line):
        text = self.clean_wash_line_spacing(line)
        match = re.match(r"^\[([^\]\r\n]{1,32})\]\s*(\S.*)$", text)
        if not match:
            return "", ""
        role, body = match.groups()
        role_key = re.sub(r"\s+", "", role)
        if not role_key or role_key.startswith(("增量", "系统", "备注", "旁白", "解说", "作者", "博主", "主播")):
            return "", ""
        return role_key, body.strip()

    def wash_line_has_sentence_end(self, line):
        return bool(re.search(r"[。！？!?；;][”’』」》]*$", str(line or "").strip()))

    def ensure_wash_sentence_end(self, line):
        text = str(line or "").strip()
        if not text or self.wash_line_has_sentence_end(text):
            return text
        if re.search(r"(吗|呢|么|什么|哪里|哪儿|怎么|为什么|谁|是不是|能不能|有没有|要不要)$", text):
            return f"{text}？"
        if re.search(r"[，,、：:]$", text):
            return text.rstrip("，,、：:") + "。"
        return f"{text}。"

    def join_wash_sentence_fragments(self, fragments):
        clean_fragments = [self.clean_wash_line_spacing(item) for item in fragments if self.clean_wash_line_spacing(item)]
        if not clean_fragments:
            return ""
        sentence = ""
        for part in clean_fragments:
            if not sentence:
                sentence = part
                continue
            if re.search(r"[，,、：:]$", sentence):
                sentence += part
            elif self.wash_line_has_sentence_end(sentence):
                sentence += part
            else:
                sentence += f"，{part}"
        return self.ensure_wash_sentence_end(sentence)

    def append_wash_natural_sentence(self, output, sentence, limit):
        text = self.clean_wash_line_spacing(sentence)
        if not text:
            return
        splitter = getattr(self, "split_wash_line_by_pause", None)
        parts = [part.strip() for part in re.split(r"(?<=[。！？!?；;])", text) if part.strip()]
        for part in parts or [text]:
            if callable(splitter) and self.count_wash_text_chars(part) > limit:
                output.extend(splitter(part, limit))
            else:
                output.append(part)

    def normalize_wash_natural_sentence_lines(self, text, limit=84):
        output = []
        narration_buffer = []
        dialogue_role = ""
        dialogue_buffer = []

        def flush_narration():
            nonlocal narration_buffer
            if not narration_buffer:
                return
            sentence = self.join_wash_sentence_fragments(narration_buffer)
            self.append_wash_natural_sentence(output, sentence, limit)
            narration_buffer = []

        def flush_dialogue():
            nonlocal dialogue_role, dialogue_buffer
            if not dialogue_role or not dialogue_buffer:
                dialogue_role = ""
                dialogue_buffer = []
                return
            body = self.join_wash_sentence_fragments(dialogue_buffer)
            if body:
                self.append_wash_natural_sentence(output, f"[{dialogue_role}]{body}", limit)
            dialogue_role = ""
            dialogue_buffer = []

        for raw_line in str(text or "").splitlines():
            line = self.clean_wash_line_spacing(raw_line)
            if not line:
                flush_narration()
                flush_dialogue()
                if output and output[-1] != "":
                    output.append("")
                continue
            if self.is_wash_metrics_payload_line(line):
                flush_narration()
                flush_dialogue()
                continue
            role, body = self.split_wash_dialogue_line(line)
            if role:
                flush_narration()
                flush_dialogue()
                output.append(f"[{role}]{body}".strip())
                continue
            flush_dialogue()
            narration_buffer.append(line)
            if self.wash_line_has_sentence_end(line) or self.count_wash_text_chars("".join(narration_buffer)) >= limit:
                flush_narration()
        flush_narration()
        flush_dialogue()
        return "\n".join(output).strip()

    def normalize_wash_display_sentence_lines(self, text, limit=84):
        clean = self.normalize_wash_natural_sentence_lines(text, limit=limit)
        return "\n".join(line for line in clean.splitlines() if line.strip()).strip()

    def normalize_wash_natural_sentence_lines_legacy(self, text, limit=84):
        output = []
        splitter = getattr(self, "split_wash_line_by_pause", None)
        for raw_line in str(text or "").splitlines():
            line = self.clean_wash_line_spacing(raw_line)
            if not line:
                if output and output[-1] != "":
                    output.append("")
                continue
            if line.startswith("["):
                output.append(line)
                continue
            parts = [part.strip() for part in re.split(r"(?<=[。！？!?；;])", line) if part.strip()]
            if len(parts) <= 1:
                if callable(splitter) and self.count_wash_text_chars(line) > limit:
                    output.extend(splitter(line, limit))
                else:
                    output.append(line)
                continue
            for part in parts:
                if callable(splitter) and self.count_wash_text_chars(part) > limit:
                    output.extend(splitter(part, limit))
                else:
                    output.append(part)
        return "\n".join(output).strip()

    def normalize_wash_step_one_lines(self, source_text, result_text):
        expected = len([line for line in str(source_text or "").splitlines() if line.strip()])
        result_lines = [self.clean_wash_line_spacing(line) for line in str(result_text or "").splitlines() if line.strip()]
        if not expected or len(result_lines) == expected:
            return "\n".join(result_lines)
        return None

    def normalize_wash_similarity_text(self, text):
        text = unicodedata.normalize("NFKC", str(text or ""))
        text = html.unescape(text)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"```(?:txt|text|markdown)?|```", "", text, flags=re.IGNORECASE)
        text = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", text)
        text = re.sub(r"\[[^\]]+\]\([^)]+\)", "", text)
        text = re.sub(r"^[\s>*#\-+•·●○■□]+", "", text, flags=re.MULTILINE)
        text = re.sub(r"[*_`~|\\]+", "", text)
        text = re.sub(r"[ \t\r\n\u00a0\u1680\u180e\u2000-\u200f\u2028\u2029\u202f\u205f\u2060\ufeff\u3000]+", "", text)
        text = re.sub(r"[^\w\u4e00-\u9fff]+", "", text)
        return text.replace("_", "").lower()

    def is_wash_dialogue_line_for_similarity(self, line):
        stripped = str(line or "").strip()
        if not stripped.startswith("[") or "]" not in stripped:
            return False
        label = stripped[1:stripped.find("]")].strip()
        body = stripped[stripped.find("]") + 1:].strip()
        if not label or not body or len(label) > 20:
            return False
        return not label.startswith(("增量", "系统", "备注", "旁白", "解说"))
