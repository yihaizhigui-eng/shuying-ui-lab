# -*- coding: utf-8 -*-
"""Pure helpers for multimodal subtitle audio fusion."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


SUBTITLE_AUDIO_FUSION_VERSION = "subtitle-audio-fusion-v1"


def _clean_single_line(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _seconds(us):
    try:
        return max(float(us or 0) / 1_000_000.0, 0.0)
    except (TypeError, ValueError):
        return 0.0


def build_subtitle_audio_slots(segments):
    """Flatten timed OCR segments into stable, addressable text slots."""

    normalized = []
    for source_index, item in enumerate(segments or []):
        if not isinstance(item, dict):
            continue
        start_us = int(item.get("start_us", 0) or 0)
        end_us = max(int(item.get("end_us", start_us) or start_us), start_us)
        texts = item.get("texts") or []
        clean_texts = [_clean_single_line(text) for text in texts]
        clean_texts = [text for text in clean_texts if text]
        if not clean_texts:
            continue
        normalized.append((start_us, end_us, source_index, clean_texts))

    normalized.sort(key=lambda row: (row[0], row[1], row[2]))
    slots = []
    for ordered_index, (start_us, end_us, source_index, texts) in enumerate(normalized, 1):
        for text_index, text in enumerate(texts, 1):
            slots.append(
                {
                    "slot_id": f"s{ordered_index:05d}_{text_index:02d}",
                    "source_index": source_index,
                    "text_index": text_index - 1,
                    "start_us": start_us,
                    "end_us": end_us,
                    "start": _seconds(start_us),
                    "end": _seconds(end_us),
                    "original_text": text,
                }
            )
    return slots


def build_subtitle_audio_group(group_index, slots, *, pad_before=0.45, pad_after=0.75, suffix=""):
    slots = list(slots or [])
    if not slots:
        return None
    start = max(min(float(slot.get("start", 0.0) or 0.0) for slot in slots) - pad_before, 0.0)
    end = max(max(float(slot.get("end", start) or start) for slot in slots) + pad_after, start + 0.6)
    group_id = f"clip_{int(group_index):04d}{suffix}"
    return {
        "clip_id": group_id,
        "start": start,
        "end": end,
        "slots": slots,
    }


def build_subtitle_audio_groups(
    slots,
    *,
    max_seconds=120.0,
    max_slots=72,
    max_gap_seconds=18.0,
):
    """Group OCR slots into audio requests without losing absolute timing."""

    slots = sorted(
        (dict(slot) for slot in (slots or []) if isinstance(slot, dict)),
        key=lambda slot: (float(slot.get("start", 0.0)), float(slot.get("end", 0.0)), slot.get("slot_id", "")),
    )
    if not slots:
        return []
    max_seconds = max(10.0, float(max_seconds or 120.0))
    max_slots = max(1, int(max_slots or 72))
    max_gap_seconds = max(0.5, float(max_gap_seconds or 18.0))
    groups = []
    current = []
    for slot in slots:
        if not current:
            current = [slot]
            continue
        group_start = float(current[0].get("start", 0.0) or 0.0)
        group_end = max(float(item.get("end", group_start) or group_start) for item in current)
        slot_end = float(slot.get("end", group_end) or group_end)
        slot_start = float(slot.get("start", group_end) or group_end)
        span = max(slot_end, group_end) - group_start
        gap = slot_start - group_end
        if len(current) >= max_slots or span > max_seconds or gap > max_gap_seconds:
            group = build_subtitle_audio_group(len(groups) + 1, current)
            if group:
                groups.append(group)
            current = [slot]
        else:
            current.append(slot)
    group = build_subtitle_audio_group(len(groups) + 1, current)
    if group:
        groups.append(group)
    return groups


def split_subtitle_audio_group(group):
    slots = list((group or {}).get("slots") or [])
    if len(slots) < 2:
        return []
    midpoint = max(1, len(slots) // 2)
    base_id = str((group or {}).get("clip_id") or "clip")
    match = re.search(r"(\d+)", base_id)
    group_index = int(match.group(1)) if match else 1
    left = build_subtitle_audio_group(group_index, slots[:midpoint], suffix="a")
    right = build_subtitle_audio_group(group_index, slots[midpoint:], suffix="b")
    return [part for part in (left, right) if part]


def parse_subtitle_audio_fusion_json(raw):
    text = str(raw or "").strip()
    if not text:
        return {}
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE).strip()
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        payload = json.loads(text)
        return payload if isinstance(payload, dict) else {}
    except Exception:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        return {}
    try:
        payload = json.loads(match.group(0))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def normalize_subtitle_audio_fusion_result(raw, group):
    payload = parse_subtitle_audio_fusion_json(raw)
    expected_clip_id = str((group or {}).get("clip_id") or "")
    returned_clip_id = str(payload.get("clip_id") or "")
    if returned_clip_id and expected_clip_id and returned_clip_id != expected_clip_id:
        return {"ok": False, "complete": False, "results": {}, "missing_ids": [], "error": "clip_id_mismatch"}

    expected = {str(slot.get("slot_id")): slot for slot in (group or {}).get("slots") or []}
    results = {}
    for item in payload.get("segments") or []:
        if not isinstance(item, dict):
            continue
        slot_id = str(item.get("id") or item.get("slot_id") or "").strip()
        if not slot_id or slot_id not in expected or slot_id in results:
            continue
        original = _clean_single_line(expected[slot_id].get("original_text"))
        text = _clean_single_line(item.get("text"))
        embedded_speaker = ""
        marker = re.match(r"^\[([^\]\n]{1,40})\]\s*(.*)$", text)
        if marker:
            embedded_speaker, text = marker.groups()
            text = _clean_single_line(text)
        confidence = str(item.get("confidence") or "medium").strip().lower()
        if confidence not in {"high", "medium", "low"}:
            confidence = "medium"
        if not text or text in {"[听不清]", "听不清", "无法听清"}:
            text = original
            confidence = "low"
        max_length = max(len(original) * 4 + 20, 80)
        if len(text) > max_length:
            text = original
            confidence = "low"
        kind = str(item.get("kind") or item.get("type") or "").strip().lower()
        if kind not in {"dialogue", "narration", "other"}:
            kind = "other"
        speaker = _clean_single_line(item.get("speaker")) or _clean_single_line(embedded_speaker)
        if speaker and kind == "other":
            kind = "dialogue"
        results[slot_id] = {
            "text": text,
            "confidence": confidence,
            "kind": kind,
            "speaker": speaker,
        }

    missing_ids = [slot_id for slot_id in expected if slot_id not in results]
    return {
        "ok": bool(results),
        "complete": bool(expected) and not missing_ids,
        "results": results,
        "missing_ids": missing_ids,
        "error": "" if results else "empty_result",
    }


def build_subtitle_audio_fusion_cache_key(video_path, route, group):
    path = Path(str(video_path or ""))
    try:
        stat = path.stat()
        video_identity = {
            "path": str(path.resolve()),
            "size": int(stat.st_size),
            "mtime_ns": int(stat.st_mtime_ns),
        }
    except OSError:
        video_identity = {"path": str(path), "size": 0, "mtime_ns": 0}
    seed = {
        "version": SUBTITLE_AUDIO_FUSION_VERSION,
        "video": video_identity,
        "provider": str((route or {}).get("provider_key") or ""),
        "model": str((route or {}).get("model") or ""),
        "clip_id": str((group or {}).get("clip_id") or ""),
        "start": round(float((group or {}).get("start", 0.0) or 0.0), 3),
        "end": round(float((group or {}).get("end", 0.0) or 0.0), 3),
        "slots": [
            {
                "id": slot.get("slot_id"),
                "start_us": int(slot.get("start_us", 0) or 0),
                "end_us": int(slot.get("end_us", 0) or 0),
                "text": slot.get("original_text", ""),
            }
            for slot in (group or {}).get("slots") or []
        ],
    }
    raw = json.dumps(seed, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()


def apply_subtitle_audio_fusion_results(segments, slots, result_map):
    updated = []
    slot_lookup = {
        (int(slot.get("source_index", -1)), int(slot.get("text_index", -1))): slot
        for slot in slots or []
    }
    for source_index, item in enumerate(segments or []):
        if not isinstance(item, dict):
            continue
        row = dict(item)
        texts = []
        for text_index, raw_text in enumerate(item.get("texts") or []):
            original = _clean_single_line(raw_text)
            slot = slot_lookup.get((source_index, text_index))
            result = result_map.get(slot.get("slot_id")) if slot else None
            texts.append(_clean_single_line((result or {}).get("text")) or original)
        row["texts"] = [text for text in texts if text]
        updated.append(row)
    return updated


__all__ = [
    "SUBTITLE_AUDIO_FUSION_VERSION",
    "apply_subtitle_audio_fusion_results",
    "build_subtitle_audio_fusion_cache_key",
    "build_subtitle_audio_group",
    "build_subtitle_audio_groups",
    "build_subtitle_audio_slots",
    "normalize_subtitle_audio_fusion_result",
    "parse_subtitle_audio_fusion_json",
    "split_subtitle_audio_group",
]
