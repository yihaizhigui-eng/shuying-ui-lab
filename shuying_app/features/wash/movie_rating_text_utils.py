# -*- coding: utf-8 -*-
"""Wash movie rating text cleanup and candidate construction."""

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

from shuying_app.services.tls_context import open_verified_url

_deps = {}


def configure_wash_movie_rating_text_utils_dependencies(**deps):
    _deps.update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"wash movie rating dependency not configured: {name}")
    return value



def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


class WashMovieRatingTextUtilsMixin:
    def fetch_text_url(self, url, timeout=8):
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.6",
            },
        )
        with open_verified_url(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")

    def clean_html_text(self, value):
        value = re.sub(r"<script[\s\S]*?</script>", "", str(value or ""), flags=re.IGNORECASE)
        value = re.sub(r"<style[\s\S]*?</style>", "", value, flags=re.IGNORECASE)
        value = re.sub(r"<[^>]+>", " ", value)
        value = html.unescape(value)
        return re.sub(r"\s+", " ", value).strip()

    def add_wash_movie_candidate(
        self,
        candidates,
        title,
        source="豆瓣",
        year="",
        category="",
        summary="",
        rating="",
        url="",
        aliases=None,
        matched_query="",
    ):
        title = self.parse_wash_movie_name(self.clean_html_text(title))
        if not title:
            return
        key = (title, str(year or ""), str(category or ""))
        for item in candidates:
            if (item.get("title"), item.get("year", ""), item.get("category", "")) == key:
                if rating and not item.get("rating"):
                    item["rating"] = str(rating or "").strip()
                for alias in self.extract_movie_title_aliases(*(aliases or [])):
                    if alias not in item.setdefault("aliases", []):
                        item["aliases"].append(alias)
                return
        candidates.append(
            {
                "title": title,
                "year": str(year or "").strip(),
                "category": str(category or "").strip(),
                "summary": self.clean_html_text(summary)[:220],
                "rating": str(rating or "").strip(),
                "url": str(url or "").strip(),
                "source": source,
                "aliases": self.extract_movie_title_aliases(*(aliases or [])),
                "matched_query": str(matched_query or "").strip(),
            }
        )

    def normalize_movie_title_key(self, value):
        text = self.clean_html_text(value)
        text = unicodedata.normalize("NFKC", str(text or "")).lower()
        text = re.sub(
            r"(?:电影|影片|文案|解说|字幕|完整版|普通话|国语|粤语|高清|蓝光|预告片|cut|clip|1080p|720p|4k)",
            "",
            text,
            flags=re.IGNORECASE,
        )
        text = re.sub(r"[\s《》<>【】\[\]（）(){}“”\"'‘’·・:：/\\|_\-—–.,，。!！?？#]+", "", text)
        return text.strip()

    def extract_movie_title_aliases(self, *values):
        aliases = []

        def add(value):
            value = self.clean_html_text(value)
            value = unicodedata.normalize("NFKC", str(value or "")).strip()
            value = re.sub(r"^(?:电影名|片名|标题)[：:\s]+", "", value).strip()
            if not value:
                return
            pieces = [value]
            pieces.extend(re.split(r"\s*(?:/|／|\||｜|,|，|;|；|:|：|又名|aka|AKA)\s*", value))
            for piece in pieces:
                piece = piece.strip(" 《》<>【】[]（）()\"'“”‘’")
                if not piece:
                    continue
                key = self.normalize_movie_title_key(piece)
                if len(key) < 2:
                    continue
                if piece not in aliases:
                    aliases.append(piece[:64])

        for value in values:
            if isinstance(value, (list, tuple, set)):
                for item in value:
                    add(item)
            else:
                add(value)
        return aliases[:10]

    def normalize_movie_rating_value(self, value):
        text = unicodedata.normalize("NFKC", str(value or "")).strip()
        text = re.sub(r"[^\d.]", "", text)
        if not text:
            return ""
        try:
            number = float(text)
        except (TypeError, ValueError):
            return ""
        if number <= 0 or number > 10:
            return ""
        return f"{number:.1f}".rstrip("0").rstrip(".")

    def estimate_movie_rating_value(self, movie_name="", source_text="", video_path=""):
        seed_parts = [
            re.sub(r"\s+", "", str(movie_name or "")),
            Path(str(video_path or "")).stem,
            re.sub(r"\s+", "", str(source_text or ""))[:800],
        ]
        seed = "|".join(part for part in seed_parts if part)
        digest = hashlib.sha1(seed.encode("utf-8", errors="ignore")).hexdigest() if seed else "7"
        # Keep the fallback in a believable middle band; this is a stated estimate, not a crawled fact.
        value = 6.2 + (int(digest[:4], 16) % 21) / 10
        return f"{min(value, 8.2):.1f}".rstrip("0").rstrip(".")

    def build_estimated_movie_rating_context(self, movie_name="", source_text="", video_path="", candidates=None):
        rating = self.estimate_movie_rating_value(movie_name, source_text, video_path)
        title = str(movie_name or "").strip() or (Path(str(video_path or "")).stem if video_path else "") or "片名未明"
        return {
            "available": True,
            "estimated": True,
            "selected": {
                "source": "豆瓣预估",
                "title": title,
                "rating": rating,
                "estimated": True,
            },
            "candidates": candidates or [],
        }

    def resolve_douban_link_url(self, url):
        url = html.unescape(str(url or "").strip())
        if not url:
            return ""
        parsed = urllib.parse.urlparse(url)
        if parsed.netloc.endswith("douban.com") and parsed.path.startswith("/link2/"):
            query = urllib.parse.parse_qs(parsed.query)
            target = (query.get("url") or [""])[0]
            return urllib.parse.unquote(target).strip()
        if "movie.douban.com%2Fsubject%2F" in url:
            match = re.search(r"https?%3A%2F%2Fmovie\.douban\.com%2Fsubject%2F\d+%2F?", url)
            if match:
                return urllib.parse.unquote(match.group(0))
        return url
