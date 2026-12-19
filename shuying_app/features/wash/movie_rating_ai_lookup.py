# -*- coding: utf-8 -*-
"""Wash movie title AI lookup and parsing."""

from __future__ import annotations

import difflib
import hashlib
import html
import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

_deps = {}


def configure_wash_movie_rating_ai_lookup_dependencies(**deps):
    _deps.update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"wash movie rating dependency not configured: {name}")
    return value



def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


class WashMovieRatingAiLookupMixin:
    def build_wash_movie_name_prompt(self, source_text):
        sample = str(source_text or "").strip()
        if len(sample) > 4200:
            sample = sample[:4200]
        return f"""请根据下面这份影视解说文案，提取用于豆瓣检索电影片名的信息。

要求：
1. 提取文案里的关键人物名、地点、职业身份、核心事件、明显剧情关键词。
2. 如果文案里疑似出现片名，也放入 possible_titles。
3. search_queries 要适合直接拿去豆瓣搜索，优先短关键词组合，不要太长。
4. 只输出 JSON，不要解释过程。

输出格式：
{{"possible_titles": ["片名候选"], "search_queries": ["豆瓣搜索词"], "summary": "一句话剧情概括"}}

文案：
{sample}"""

    def parse_wash_movie_name(self, text):
        raw = str(text or "").strip()
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            try:
                data = json.loads(json_match.group(0))
                for key in ("movie_name", "title", "name", "电影名", "片名"):
                    value = str(data.get(key) or "").strip()
                    if value:
                        raw = value
                        break
            except (TypeError, ValueError, json.JSONDecodeError):
                pass
        raw = re.sub(r"^[\s\"'“”‘’《<【\[]+", "", raw)
        raw = re.sub(r"[\s\"'“”‘’》>】\]]+$", "", raw)
        raw = re.sub(r"^(电影名|片名|标题)[：:\s]+", "", raw).strip()
        raw = re.sub(r"\s+", "", raw)
        if not raw or raw in {"未知", "无法判断", "不能确定", "不确定"}:
            return ""
        return raw[:32]

    def parse_wash_movie_lookup(self, text):
        raw = str(text or "").strip()
        data = {}
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            try:
                data = json.loads(json_match.group(0))
            except (TypeError, ValueError, json.JSONDecodeError):
                data = {}

        def list_values(key):
            value = data.get(key) if isinstance(data, dict) else None
            if isinstance(value, list):
                return [str(item).strip() for item in value if str(item).strip()]
            if isinstance(value, str) and value.strip():
                return [value.strip()]
            return []

        possible_titles = list_values("possible_titles") + list_values("titles") + list_values("片名候选")
        search_queries = list_values("search_queries") + list_values("queries") + list_values("搜索词")
        summary = str(data.get("summary") or data.get("剧情概括") or "").strip() if isinstance(data, dict) else ""
        terms = []
        for item in possible_titles + search_queries:
            item = re.sub(r"\s+", " ", item).strip(" 《》\"'“”‘’")
            if item and item not in terms:
                terms.append(item)
        return {
            "possible_titles": possible_titles[:5],
            "search_queries": terms[:8],
            "summary": summary[:260],
        }

    def extract_wash_movie_lookup_ai(self, api, selected_model, source_text):
        messages = [
            {
                "role": "system",
                "content": "你是电影检索信息提取助手，只从文案提取豆瓣搜索线索，并只输出 JSON。",
            },
            {"role": "user", "content": self.build_wash_movie_name_prompt(source_text)},
        ]
        response = AIManager(api).chat(
            messages,
            retries=1,
            retry_delays=(2.0,),
            temperature=0.1,
            max_tokens=120,
            model=selected_model,
            task_kind="movie_rating",
        )
        return self.parse_wash_movie_lookup(api.extract_text(response))
