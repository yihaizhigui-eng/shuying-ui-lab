# -*- coding: utf-8 -*-
"""Dialogue check chunk splitting helpers."""

from __future__ import annotations

import concurrent.futures
import difflib
import os
import re
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

_deps = {}
AI_SETTINGS_PATH = Path("ai_settings.json")


def configure_dialogue_ai_review_chunks_dependencies(**deps):
    global AI_SETTINGS_PATH
    _deps.update(deps)
    AI_SETTINGS_PATH = deps.get("AI_SETTINGS_PATH", AI_SETTINGS_PATH)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"dialogue check AI review dependency not configured: {name}")
    return value


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def AggregateAIAPI(*args, **kwargs):
    return _dep("AggregateAIAPI")(*args, **kwargs)


def is_retryable_ai_error(*args, **kwargs):
    return _dep("is_retryable_ai_error")(*args, **kwargs)


class DialogueCheckAIReviewChunksMixin:
    def split_dialogue_text_chunks(self, text, char_limit=1500):
        lines = self.clean_subtitle_lines(text)
        if not lines:
            plain = str(text or "").strip()
            return [{"start": 1, "end": 1, "text": plain}] if plain else []

        chunks = []
        current = []
        current_len = 0
        start_line = 1
        for index, line in enumerate(lines, 1):
            line_len = len(line) + 1
            if current and current_len + line_len > char_limit:
                chunks.append({"start": start_line, "end": index - 1, "text": "\n".join(current)})
                current = [line]
                current_len = line_len
                start_line = index
            else:
                current.append(line)
                current_len += line_len
        if current:
            chunks.append({"start": start_line, "end": start_line + len(current) - 1, "text": "\n".join(current)})
        return chunks

    def build_dialogue_chunk_pairs(self, video_text, txt_text, audio_text=""):
        video_chunks = self.split_dialogue_text_chunks(video_text)
        txt_chunks = self.split_dialogue_text_chunks(txt_text)
        audio_chunks = self.split_dialogue_text_chunks(audio_text) if str(audio_text or "").strip() else []
        total = max(len(video_chunks), len(txt_chunks), len(audio_chunks), 1)
        pairs = []
        for index in range(total):
            pairs.append(
                {
                    "index": index + 1,
                    "total": total,
                    "video": video_chunks[index] if index < len(video_chunks) else {"start": 0, "end": 0, "text": ""},
                    "txt": txt_chunks[index] if index < len(txt_chunks) else {"start": 0, "end": 0, "text": ""},
                    "audio": audio_chunks[index] if index < len(audio_chunks) else {"start": 0, "end": 0, "text": ""},
                }
            )
        return pairs

    def split_dialogue_pair_part(self, part, char_limit):
        text = str(part.get("text", "") if isinstance(part, dict) else "")
        base_start = int(part.get("start") or 1) if isinstance(part, dict) else 1
        chunks = self.split_dialogue_text_chunks(text, char_limit=char_limit)
        adjusted = []
        for chunk in chunks:
            adjusted.append(
                {
                    "start": base_start + int(chunk.get("start", 1)) - 1,
                    "end": base_start + int(chunk.get("end", 1)) - 1,
                    "text": chunk.get("text", ""),
                }
            )
        return adjusted or [{"start": 0, "end": 0, "text": ""}]

    def split_dialogue_pair_for_retry(self, pair, char_limit=700):
        video_chunks = self.split_dialogue_pair_part(pair.get("video", {}), char_limit)
        txt_chunks = self.split_dialogue_pair_part(pair.get("txt", {}), char_limit)
        audio_chunks = self.split_dialogue_pair_part(pair.get("audio", {}), char_limit) if pair.get("audio", {}).get("text") else []
        total = max(len(video_chunks), len(txt_chunks), len(audio_chunks), 1)
        split_pairs = []
        for index in range(total):
            split_pairs.append(
                {
                    "index": index + 1,
                    "total": total,
                    "video": video_chunks[index] if index < len(video_chunks) else {"start": 0, "end": 0, "text": ""},
                    "txt": txt_chunks[index] if index < len(txt_chunks) else {"start": 0, "end": 0, "text": ""},
                    "audio": audio_chunks[index] if index < len(audio_chunks) else {"start": 0, "end": 0, "text": ""},
                }
            )
        return split_pairs
