# -*- coding: utf-8 -*-
"""Wash text stats and result labels."""

from __future__ import annotations

import difflib
import html
import math
import re
import unicodedata

WASH_SIMILARITY_LIMIT = 0.45


def configure_wash_similarity_stats_dependencies(**deps):
    global WASH_SIMILARITY_LIMIT
    if "WASH_SIMILARITY_LIMIT" in deps:
        WASH_SIMILARITY_LIMIT = deps["WASH_SIMILARITY_LIMIT"]


class WashSimilarityStatsMixin:
    def get_wash_text_stats(self, text):
        text = str(text or "").strip()
        lines = text.splitlines() if text else []
        chars = len(re.sub(r"\s+", "", text))
        dialogues = sum(
            1
            for line in lines
            if re.match(r"^\[[^\]]+\]\S", line.strip()) and not re.match(r"^\[(?:增量|增量判断|系统|备注)", line.strip())
        )
        return len(lines), chars, dialogues

    def format_wash_text_stats(self, text):
        lines, chars, dialogues = self.get_wash_text_stats(text)
        return f"{lines} 行 / {chars} 字 / {dialogues} 对白"

    def format_wash_result_label(self, text):
        if not str(text or "").strip():
            return "修改后：等待生成"
        return f"修改后：{self.format_wash_text_stats(text)}"

    def count_wash_text_chars(self, text):
        return len(re.sub(r"\s+", "", str(text or "")))
