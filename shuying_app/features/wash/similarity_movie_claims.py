# -*- coding: utf-8 -*-
"""Wash movie rating claim normalization."""

from __future__ import annotations

import difflib
import html
import math
import re
import unicodedata

WASH_SIMILARITY_LIMIT = 0.45


def configure_wash_similarity_movie_claims_dependencies(**deps):
    global WASH_SIMILARITY_LIMIT
    if "WASH_SIMILARITY_LIMIT" in deps:
        WASH_SIMILARITY_LIMIT = deps["WASH_SIMILARITY_LIMIT"]


class WashSimilarityMovieClaimsMixin:
    def movie_rating_number_variants(self, rating):
        rating = self.normalize_movie_rating_value(rating)
        if not rating:
            return set()
        variants = {rating}
        try:
            number = float(rating)
            variants.add(f"{number:.1f}")
            variants.add(f"{number:.1f}".rstrip("0").rstrip("."))
        except (TypeError, ValueError):
            pass
        for item in list(variants):
            variants.add(self.number_to_chinese_voiceover(item))
        return {item for item in variants if item}

    def normalize_movie_rating_claims(self, text, rating_context=None):
        text = str(text or "").strip()
        if not text:
            return ""
        if rating_context is None:
            return text
        context = rating_context if isinstance(rating_context, dict) else {}
        selected = context.get("selected") if isinstance(context.get("selected"), dict) else None
        allowed_rating = self.normalize_movie_rating_value((selected or {}).get("rating", ""))
        allowed_variants = self.movie_rating_number_variants(allowed_rating)
        allowed_voice = self.number_to_chinese_voiceover(allowed_rating) if allowed_rating else ""
        fallback_source = str((selected or {}).get("source") or "豆瓣预估")
        fallback_is_estimated = bool((selected or {}).get("estimated") or context.get("estimated"))
        fallback_prefix = "豆瓣预估约" if fallback_is_estimated or "预估" in fallback_source else (
            "豆瓣" if "豆瓣" in fallback_source else "猫眼" if "猫眼" in fallback_source else "平台评分"
        )
        fallback_rating_text = f"{fallback_prefix}{allowed_voice or allowed_rating}分" if allowed_rating else "豆瓣预估约七分左右"

        rating_pattern = re.compile(
            r"(?:豆瓣|猫眼|IMDb|IMDB|平台|全网|网上|观众|影片|电影)?(?:评分|打分|得分|给分)"
            r"(?:高达|达到|只有|仅有|为|是|也有|一路来到|来到|冲到|跌到|不过|也就|大概|约|约为|：|:| )*"
            r"(?P<num>\d+(?:\.\d+)?|[零〇一二两三四五六七八九十]+(?:点[零〇一二两三四五六七八九])?)"
            r"\s*分?"
        )

        def replace_claim(match):
            number_text = match.group("num")
            if allowed_rating and number_text in allowed_variants:
                return match.group(0)
            prefix = match.group(0)[: match.start("num") - match.start()]
            if allowed_rating:
                replacement = allowed_voice or allowed_rating
                return f"{prefix}{replacement}分"
            return f"{prefix}七分左右"

        text = rating_pattern.sub(replace_claim, text)

        direct_score_pattern = re.compile(
            r"(?P<source>豆瓣|猫眼|IMDb|IMDB)\s*"
            r"(?:上|评分|打分|给到|给出|开分|分数|口碑|只给|给了|也有|也就|只有|高达|达到|不过|大概|约|约为|是|为|：|:| )*"
            r"(?P<num>\d+(?:\.\d+)?|[零〇一二两三四五六七八九十]+(?:点[零〇一二两三四五六七八九])?)"
            r"\s*分"
        )

        def replace_direct_score(match):
            number_text = match.group("num")
            if allowed_rating and number_text in allowed_variants:
                return match.group(0)
            if allowed_rating:
                source = str((selected or {}).get("source") or match.group("source") or "平台")
                source_name = "豆瓣" if "豆瓣" in source else "猫眼" if "猫眼" in source else match.group("source")
                replacement = allowed_voice or allowed_rating
                return f"{source_name}{replacement}分"
            return f"{match.group('source')}七分左右"

        text = direct_score_pattern.sub(replace_direct_score, text)
        text = re.sub(r"平台评分未查到可靠数据", fallback_rating_text, text)
        text = re.sub(r"未查到可靠(?:豆瓣|猫眼|平台)?评分(?:数据)?", fallback_rating_text, text)
        text = re.sub(r"^[，,。]\s*", "", text)
        text = re.sub(r"\s+", " ", text) if "\n" not in text else "\n".join(line.strip() for line in text.splitlines())
        return text.strip(" ，,")
