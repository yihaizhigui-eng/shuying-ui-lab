# -*- coding: utf-8 -*-
"""Shared filename helpers for subtitle export flows."""

from __future__ import annotations

import re


def compact_export_stem(source_name, fallback="字幕", max_chars=72):
    safe_name = re.sub(r'[\\/:*?"<>|]', "", str(source_name or "")).strip() or fallback
    safe_name = re.sub(r"\s+", " ", safe_name)
    if len(safe_name) <= max_chars:
        return safe_name
    head = max_chars - 25
    return f"{safe_name[:head].rstrip()}...{safe_name[-20:].lstrip()}"
