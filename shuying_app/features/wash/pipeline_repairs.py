# -*- coding: utf-8 -*-
"""Wash pipeline line-count, increment-ratio, and similarity repair helpers."""

from __future__ import annotations

import concurrent.futures
import json
import re
import threading
import tkinter as tk
from tkinter import messagebox

_deps = {}
AI_SETTINGS_PATH = None
WASH_SIMILARITY_LIMIT = 0.45
WASH_SIMILARITY_REPAIR_TARGET = 0.40
AITransientError = RuntimeError



def configure_wash_pipeline_repairs_dependencies(**deps):
    global AI_SETTINGS_PATH, WASH_SIMILARITY_LIMIT, WASH_SIMILARITY_REPAIR_TARGET, AITransientError
    _deps.update(deps)
    AI_SETTINGS_PATH = deps.get("AI_SETTINGS_PATH", AI_SETTINGS_PATH)
    WASH_SIMILARITY_LIMIT = deps.get("WASH_SIMILARITY_LIMIT", WASH_SIMILARITY_LIMIT)
    WASH_SIMILARITY_REPAIR_TARGET = deps.get("WASH_SIMILARITY_REPAIR_TARGET", WASH_SIMILARITY_REPAIR_TARGET)
    AITransientError = deps.get("AITransientError", AITransientError)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"wash pipeline dependency not configured: {name}")
    return value


def AggregateAIAPI(*args, **kwargs):
    return _dep("AggregateAIAPI")(*args, **kwargs)


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def is_retryable_ai_error(*args, **kwargs):
    return _dep("is_retryable_ai_error")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


class WashPipelineRepairsMixin:
    def build_wash_increment_ratio_prompt(self, text):
        return f"""请你作为影视解说文案质检员，判断下面这份文案中“增量信息”的占比。

判定标准：
1. 增量信息 = 除了剧情叙述以外的所有信息，也就是不直接复述“角色做了什么、剧情如何推进”的内容。
2. 增量信息包括正文里的镜头/构图/表演/音乐/人物心理解析/主题表达/现实启发/幕后背景/类型套路、关系变化、选择代价等。
3. 不算增量 = 角色做了什么、剧情如何推进、人物对白、原片对白、对白含义复述、同义改写后的情节复述、结尾八步结构、影评收束、评分、互动引导、祝福收束。
4. 不要按照 [增量] 标签或加粗符号统计，必须按整篇语义判断；正文里没有标签但属于非剧情信息，也必须计入增量。
5. 任何 [角色名] 开头的对白行都不计入增量，也不计入增量占比分母。
6. 请估算“非剧情信息字数 / 扣除对白后的有效文案字数”的百分比。

只输出 JSON，不要解释：
{{"increment_ratio": 25}}

待质检文案：
{text}"""

    def parse_wash_percentage(self, text):
        raw = str(text or "").strip()
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            try:
                data = json.loads(json_match.group(0))
                for key in ("increment_ratio", "increment_ratio_percent", "ratio", "percent"):
                    if key in data:
                        value = float(data[key])
                        return max(0.0, min(value, 100.0))
            except (TypeError, ValueError, json.JSONDecodeError):
                pass
        percent_match = re.search(r"(\d+(?:\.\d+)?)\s*%?", raw)
        if not percent_match:
            return None
        value = float(percent_match.group(1))
        return max(0.0, min(value, 100.0))

    def call_wash_increment_ratio_ai(self, api, selected_model, text, request_timeout=None, task_kind=None):
        task_kind = task_kind or "wash_increment_ratio"
        messages = [
            {
                "role": "system",
                "content": "你是影视解说文案质检员，只负责按语义估算非剧情信息占比，并输出 JSON。",
            },
            {"role": "user", "content": self.build_wash_increment_ratio_prompt(text)},
        ]
        retries = 0 if request_timeout is not None else 1
        retry_delays = () if request_timeout is not None else (2.0,)
        response = AIManager(api).chat(
            messages,
            retries=retries,
            retry_delays=retry_delays,
            temperature=0.1,
            max_tokens=120,
            model=selected_model,
            request_timeout=request_timeout,
            task_kind=task_kind,
        )
        return self.parse_wash_percentage(api.extract_text(response))

    def calculate_wash_increment_ratio_by_ai(self, api, selected_model, text, request_timeout=None, task_kind=None):
        clean_text = str(text or "").strip()
        if not clean_text:
            return None
        try:
            chunks = self.split_wash_text_chunks(clean_text, char_limit=5200, line_limit=180)
            weighted_ratio = 0.0
            weighted_chars = 0
            for chunk in chunks:
                ratio = self.call_wash_increment_ratio_ai(
                    api,
                    selected_model,
                    chunk["text"],
                    request_timeout=request_timeout,
                    task_kind=task_kind,
                )
                if ratio is None:
                    continue
                chars = self.count_wash_text_chars(chunk["text"])
                weighted_ratio += ratio * chars
                weighted_chars += chars
            if weighted_chars <= 0:
                return None
            return weighted_ratio / weighted_chars
        except Exception:
            return None
