# -*- coding: utf-8 -*-
"""Subtitle evidence cleanup helpers."""

from __future__ import annotations

import re


class VideoCopywritingMediaSubtitlesCleaningMixin:
    def dedupe_video_copywriting_subtitles(self, subtitles):
        unique = []
        seen = set()
        for item in subtitles or []:
            try:
                start = max(float(item.get("start", 0.0) or 0.0), 0.0)
                end = max(float(item.get("end", start) or start), start)
                text = re.sub(r"\s+", " ", str(item.get("text", "") or "")).strip()
            except (AttributeError, TypeError, ValueError):
                continue
            if not text:
                continue
            key = (int(start * 1000), int(end * 1000), text)
            if key in seen:
                continue
            seen.add(key)
            unique.append({"start": start, "end": end, "text": text})
        return unique
