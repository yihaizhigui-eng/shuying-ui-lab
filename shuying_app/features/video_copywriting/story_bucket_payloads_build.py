# -*- coding: utf-8 -*-
"""Story bucket payload aggregation."""

from __future__ import annotations

import os

from . import story_bucket_payloads_config as cfg


def build_video_copywriting_story_bucket_payloads(
    self,
    video_path,
    source_clip_payloads,
    subtitles,
    audio_segments,
    audio_info,
    duration,
    task_id=None,
):
    source_items = [
        item for item in list(source_clip_payloads or [])
        if isinstance(item, dict) and isinstance(item.get("clip"), dict)
    ]
    if not source_items:
        return []
    source_items.sort(
        key=lambda item: (
            float(((item.get("clip") or {}).get("start_time", 0.0)) or 0.0),
            int(item.get("index", 0) or 0),
        )
    )
    duration = max(float(duration or 0.0), 0.0)
    bucket_policy = self.resolve_video_copywriting_story_bucket_policy(duration, len(source_items))
    target_seconds = float(bucket_policy.get("target_seconds") or cfg.VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS)
    min_seconds = float(bucket_policy.get("min_seconds") or cfg.VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS)
    max_seconds = float(bucket_policy.get("max_seconds") or cfg.VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS)
    buckets = []
    current = []

    def item_start(item):
        try:
            return float(((item.get("clip") or {}).get("start_time", 0.0)) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def item_end(item):
        start_value = item_start(item)
        try:
            return max(float(((item.get("clip") or {}).get("end_time", start_value)) or start_value), start_value)
        except (TypeError, ValueError):
            return start_value

    for item in source_items:
        if task_id is not None and task_id != getattr(self, "video_copywriting_task_id", task_id):
            return []
        if not current:
            current = [item]
            continue
        start = item_start(current[0])
        current_end = item_end(current[-1])
        next_end = item_end(item)
        current_span = max(current_end - start, 0.0)
        next_span = max(next_end - start, 0.0)
        remaining_after_next = max(duration - next_end, 0.0)
        should_close = False
        if current_span >= target_seconds and remaining_after_next >= min_seconds:
            should_close = True
        elif next_span > max_seconds and current_span >= min_seconds:
            should_close = True
        if should_close:
            buckets.append(current)
            current = [item]
        else:
            current.append(item)
    if current:
        if buckets and max(item_end(current[-1]) - item_start(current[0]), 0.0) < min_seconds * 0.55:
            buckets[-1].extend(current)
        else:
            buckets.append(current)

    story_payloads = []
    total = len(buckets)
    for bucket_index, bucket_items in enumerate(buckets, 1):
        if task_id is not None and task_id != getattr(self, "video_copywriting_task_id", task_id):
            return []
        bucket_start = item_start(bucket_items[0])
        bucket_end = max(item_end(bucket_items[-1]), bucket_start)
        bucket_clip = self.build_video_copywriting_story_bucket_clip(bucket_items, bucket_start, bucket_end)
        frame_infos = self.select_video_copywriting_story_bucket_frames(
            bucket_items,
            bucket_start,
            bucket_end,
        )
        source_frame_count = sum(len(item.get("frame_infos") or []) for item in bucket_items)
        force_frame_extract = os.environ.get("SHUYING_FORCE_STORY_BUCKET_FRAME_EXTRACT", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        should_extract_direct_frames = bool(force_frame_extract or not cfg.VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_FIRST_TRANSPORT)
        if not frame_infos and should_extract_direct_frames:
            actual_task_id = task_id if task_id is not None else getattr(self, "video_copywriting_task_id", None)
            try:
                frame_infos = self.extract_video_copywriting_clip_frames(
                    video_path,
                    bucket_clip,
                    actual_task_id,
                    bucket_index,
                    max_frames=cfg.VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT,
                    subtitles=subtitles,
                )
            except Exception as error:
                frame_infos = []
                try:
                    self.append_backend_log(
                        f"story bucket {bucket_index}/{total} frame evidence extraction failed: {str(error)[:160]}",
                        level="ERROR",
                    )
                except Exception:
                    pass
            if frame_infos:
                source_frame_count = max(source_frame_count, len(frame_infos))
                for frame_offset, info in enumerate(frame_infos, 1):
                    if not isinstance(info, dict):
                        continue
                    info["source_clip_index"] = 0
                    info["story_bucket_frame_index"] = frame_offset
                    info["frame_source"] = "story_bucket_direct"
                    reason = str(info.get("reason") or "story bucket representative frame")
                    if "story bucket" not in reason.lower():
                        info["reason"] = f"story bucket representative frame/{reason}"
        elif not frame_infos:
            try:
                self.append_backend_log(
                    f"story bucket {bucket_index}/{total} uses videoBucket+txt evidence first; direct frame extraction deferred."
                )
            except Exception:
                pass
        source_indexes = [
            int(item.get("index", 0) or 0)
            for item in bucket_items
            if int(item.get("index", 0) or 0) > 0
        ]
        source_clip_summary = self.summarize_video_copywriting_story_bucket_source(bucket_items)
        payload = {
            "index": bucket_index,
            "total": total,
            "kind": "story_bucket",
            "clip": bucket_clip,
            "frame_infos": frame_infos,
            "subtitle_text": self.format_video_copywriting_subtitle_evidence(subtitles, bucket_start, bucket_end),
            "audio_text": self.format_video_copywriting_audio_evidence(audio_segments, bucket_start, bucket_end),
            "audio_info": audio_info,
            "source_clip_indexes": source_indexes,
            "source_clip_count": len(bucket_items),
            "source_frame_count": source_frame_count,
            "source_clip_summary": source_clip_summary,
            "source_clip_payloads": bucket_items,
            "bucket_seconds": round(max(bucket_end - bucket_start, 0.0), 3),
            "story_bucket_policy": dict(bucket_policy),
        }
        event_nodes = self.build_video_copywriting_event_timeline_nodes(payload)
        payload["event_nodes"] = event_nodes
        payload["event_node_count"] = len(event_nodes)
        payload["structure_card"] = self.build_video_copywriting_story_structure_card(payload)
        story_payloads.append(payload)
    for item in story_payloads:
        item["total"] = len(story_payloads)
        clip = item.get("clip") or {}
        clip["story_bucket_total"] = len(story_payloads)
        clip["story_bucket_policy"] = dict(bucket_policy)
    return story_payloads
