# -*- coding: utf-8 -*-
"""Story bucket policy and clip builders."""

from __future__ import annotations

import math

from . import story_bucket_payloads_config as cfg


def resolve_video_copywriting_story_bucket_policy(self, duration, source_clip_count=0):
    base_target = float(cfg.VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS)
    duration = max(float(duration or 0.0), 0.0)
    try:
        source_clip_count = max(0, int(source_clip_count or 0))
    except (TypeError, ValueError):
        source_clip_count = 0
    if duration <= 0.0:
        desired_count = 1
        target_seconds = base_target
    else:
        desired_count = max(1, int(math.ceil(duration / max(base_target, 1.0))))
        if source_clip_count > 0:
            desired_count = min(desired_count, source_clip_count)
        target_seconds = duration / max(desired_count, 1)
    min_seconds = max(30.0, min(float(cfg.VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS), target_seconds * 0.58))
    max_seconds = max(
        min_seconds + 5.0,
        min(260.0, max(float(cfg.VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS), target_seconds * 1.08)),
    )
    return {
        "policy": "adaptive_duration",
        "duration_seconds": round(duration, 3),
        "source_clip_count": source_clip_count,
        "base_target_seconds": round(base_target, 3),
        "desired_bucket_count": desired_count,
        "target_seconds": round(target_seconds, 3),
        "min_seconds": round(min_seconds, 3),
        "max_seconds": round(max_seconds, 3),
    }


def build_video_copywriting_story_bucket_clip(self, bucket_items, bucket_start, bucket_end):
    scenes = []
    seen = set()
    for item in bucket_items or []:
        for scene in ((item.get("clip") or {}).get("scenes") or []):
            if not isinstance(scene, dict):
                continue
            try:
                start = round(float(scene.get("start_time", bucket_start) or bucket_start), 3)
                end = round(float(scene.get("end_time", start) or start), 3)
            except (TypeError, ValueError):
                continue
            key = (start, end)
            if key in seen:
                continue
            seen.add(key)
            scenes.append(scene)
    source_indexes = [
        int(item.get("index", 0) or 0)
        for item in bucket_items or []
        if int(item.get("index", 0) or 0) > 0
    ]
    return {
        "kind": "story_bucket",
        "start_time": round(float(bucket_start or 0.0), 3),
        "end_time": round(max(float(bucket_end or 0.0), float(bucket_start or 0.0)), 3),
        "scenes": scenes,
        "source_clip_indexes": source_indexes,
        "source_clip_count": len(bucket_items or []),
    }
