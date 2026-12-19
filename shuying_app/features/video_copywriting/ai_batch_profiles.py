# -*- coding: utf-8 -*-
"""Video copywriting AI batch profile and queue slicing helpers."""

from __future__ import annotations

import math
import os
import time

_deps = {}
VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_MAX_WORKERS = 3
VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_START_WORKERS = 2
VIDEO_COPYWRITING_AI_REMOTE_MIN_ATTEMPT_LIMIT = 2
VIDEO_COPYWRITING_AI_REQUEST_CLIP_FRAME_LIMIT = 24
VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT = 3
VIDEO_COPYWRITING_AI_REQUEST_LOCAL_STORY_BUCKET_FRAME_LIMIT = 8
VIDEO_COPYWRITING_AI_REQUEST_REMOTE_STORY_BUCKET_FRAME_LIMIT = 8
VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_FRAME_LIMIT = 36
VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT = 72



def configure_video_copywriting_ai_batch_profiles_dependencies(**deps):
    global VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_MAX_WORKERS, VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_START_WORKERS, VIDEO_COPYWRITING_AI_REMOTE_MIN_ATTEMPT_LIMIT, VIDEO_COPYWRITING_AI_REQUEST_CLIP_FRAME_LIMIT, VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT, VIDEO_COPYWRITING_AI_REQUEST_LOCAL_STORY_BUCKET_FRAME_LIMIT, VIDEO_COPYWRITING_AI_REQUEST_REMOTE_STORY_BUCKET_FRAME_LIMIT, VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_FRAME_LIMIT, VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT
    _deps.update(deps)
    VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_MAX_WORKERS = deps.get("VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_MAX_WORKERS", VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_MAX_WORKERS)
    VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_START_WORKERS = deps.get("VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_START_WORKERS", VIDEO_COPYWRITING_AI_LOCAL_IMAGE_BATCH_START_WORKERS)
    VIDEO_COPYWRITING_AI_REMOTE_MIN_ATTEMPT_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REMOTE_MIN_ATTEMPT_LIMIT", VIDEO_COPYWRITING_AI_REMOTE_MIN_ATTEMPT_LIMIT)
    VIDEO_COPYWRITING_AI_REQUEST_CLIP_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_CLIP_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_CLIP_FRAME_LIMIT)
    VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT)
    VIDEO_COPYWRITING_AI_REQUEST_LOCAL_STORY_BUCKET_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_LOCAL_STORY_BUCKET_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_LOCAL_STORY_BUCKET_FRAME_LIMIT)
    VIDEO_COPYWRITING_AI_REQUEST_REMOTE_STORY_BUCKET_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_REMOTE_STORY_BUCKET_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_REMOTE_STORY_BUCKET_FRAME_LIMIT)
    VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_FRAME_LIMIT)
    VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT", VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video copywriting AI batching dependency not configured: {name}")
    return value


def get_system_memory_info(*args, **kwargs):
    return _dep("get_system_memory_info")(*args, **kwargs)


def is_video_copywriting_vision_model(*args, **kwargs):
    return _dep("is_video_copywriting_vision_model")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


def score_video_copywriting_vision_model_speed(*args, **kwargs):
    return _dep("score_video_copywriting_vision_model_speed")(*args, **kwargs)


class VideoCopywritingAIBatchProfilesMixin:
    def get_video_copywriting_ai_batch_profile(self, clip_payloads):
        clip_payloads = list(clip_payloads or [])
        clip_count = len(clip_payloads)
        frame_count = sum(len(item.get("frame_infos") or []) for item in clip_payloads)
        average_frames = frame_count / max(clip_count, 1)
        story_bucket_ready = any(self.get_video_copywriting_unit_kind(item) == "story_bucket" for item in clip_payloads)
        story_bucket_video_ready = self.video_copywriting_payloads_have_story_bucket_video(clip_payloads)
        bucket_frames = sum(
            1
            for item in clip_payloads
            for info in item.get("frame_infos") or []
            if str((info or {}).get("bucket_url") or "").strip()
        )
        local_ready_frames = sum(
            1
            for item in clip_payloads
            for info in item.get("frame_infos") or []
            if (info or {}).get("local_evidence_ready") or str((info or {}).get("local_evidence_path") or "").strip()
        )
        manifest_count = sum(
            1
            for item in clip_payloads
            if str((item or {}).get("bucket_manifest_url") or "").strip()
            or str((item or {}).get("local_manifest_path") or "").strip()
            or bool((item or {}).get("local_manifest_available"))
        )
        bucket_ready = (
            clip_count > 0
            and (
                story_bucket_ready
                or manifest_count >= max(1, int(clip_count * 0.8))
                or bucket_frames >= max(1, int(frame_count * 0.8))
                or local_ready_frames >= max(1, int(frame_count * 0.8))
            )
        )
        force_local_images = False
        if bucket_ready:
            if story_bucket_ready:
                cpu_count = os.cpu_count() or 4
                memory_info = get_system_memory_info() or {}
                available_memory_gb = memory_info.get("available_gb")
                memory_load_percent = memory_info.get("load_percent")
                if story_bucket_video_ready:
                    default_story_workers = 4
                    default_story_max_workers = 6
                    if cpu_count <= 4 or (available_memory_gb is not None and available_memory_gb < 3.5) or (
                        memory_load_percent is not None and memory_load_percent >= 88
                    ):
                        default_story_workers = 2
                        default_story_max_workers = 2
                    elif cpu_count <= 8 or (available_memory_gb is not None and available_memory_gb < 6) or (
                        memory_load_percent is not None and memory_load_percent >= 78
                    ):
                        default_story_workers = 3
                        default_story_max_workers = 4
                    elif cpu_count >= 16 and (available_memory_gb is None or available_memory_gb >= 12) and (
                        memory_load_percent is None or memory_load_percent < 70
                    ):
                        default_story_workers = 6
                        default_story_max_workers = 8
                else:
                    default_story_workers = 1
                    default_story_max_workers = 4
                story_start_workers = self.get_video_copywriting_env_int(
                    "SHUYING_AI_STORY_BUCKET_START_WORKERS",
                    default_story_workers,
                    1,
                    8,
                )
                story_max_workers = self.get_video_copywriting_env_int(
                    "SHUYING_AI_STORY_BUCKET_MAX_WORKERS",
                    default_story_max_workers,
                    1,
                    8,
                )
                story_max_workers = max(story_start_workers, story_max_workers)
                profile = {
                    "max_clips": 1,
                    "max_frames": 72,
                    "workers": story_start_workers,
                    "adaptive_min_clips": 1,
                    "adaptive_max_clips": 1,
                    "adaptive_min_frames": 48,
                    "adaptive_max_frames": 96,
                    "adaptive_min_workers": story_start_workers,
                    "adaptive_max_workers": story_max_workers,
                }
            elif clip_count >= 180 or frame_count >= 9000 or average_frames >= 60:
                profile = {"max_clips": 2, "max_frames": 112, "workers": 2, "adaptive_min_clips": 1, "adaptive_max_clips": 3, "adaptive_min_frames": 48, "adaptive_max_frames": 160, "adaptive_min_workers": 1}
            elif clip_count >= 80 or frame_count >= 4500 or average_frames >= 42:
                profile = {"max_clips": 2, "max_frames": 128, "workers": 2, "adaptive_min_clips": 1, "adaptive_max_clips": 3, "adaptive_min_frames": 56, "adaptive_max_frames": 180, "adaptive_min_workers": 1}
            elif clip_count >= 30 or frame_count >= 1800 or average_frames >= 28:
                profile = {"max_clips": 3, "max_frames": 150, "workers": 3, "adaptive_min_clips": 1, "adaptive_max_clips": 4, "adaptive_min_frames": 64, "adaptive_max_frames": 220, "adaptive_min_workers": 1}
            else:
                profile = {"max_clips": 3, "max_frames": 180, "workers": 3, "adaptive_min_clips": 1, "adaptive_max_clips": 4, "adaptive_min_frames": 72, "adaptive_max_frames": 260, "adaptive_min_workers": 1}
        elif clip_count >= 180 or frame_count >= 9000 or average_frames >= 60:
            profile = {"max_clips": 2, "max_frames": 96, "workers": 2, "adaptive_min_clips": 1, "adaptive_max_clips": 3, "adaptive_min_frames": 64, "adaptive_max_frames": 128, "adaptive_min_workers": 1}
        elif clip_count >= 80 or frame_count >= 4500 or average_frames >= 42:
            profile = {"max_clips": 2, "max_frames": 96, "workers": 2, "adaptive_min_clips": 1, "adaptive_max_clips": 3, "adaptive_min_frames": 64, "adaptive_max_frames": 144, "adaptive_min_workers": 1}
        elif clip_count >= 30 or frame_count >= 1800 or average_frames >= 28:
            profile = {"max_clips": 3, "max_frames": 120, "workers": 3, "adaptive_min_clips": 1, "adaptive_max_clips": 4, "adaptive_min_frames": 80, "adaptive_max_frames": 180, "adaptive_min_workers": 1}
        else:
            profile = {"max_clips": 4, "max_frames": 160, "workers": 4, "adaptive_min_clips": 1, "adaptive_max_clips": 5, "adaptive_min_frames": 96, "adaptive_max_frames": 220, "adaptive_min_workers": 1}

        override_start_clips = self.get_video_copywriting_env_int("SHUYING_AI_BATCH_START_CLIPS", None, 1, 12)
        override_max_clips = self.get_video_copywriting_env_int("SHUYING_AI_BATCH_MAX_CLIPS", None, 1, 12)
        override_start_frames = self.get_video_copywriting_env_int("SHUYING_AI_BATCH_START_FRAMES", None, 32, 900)
        override_max_frames = self.get_video_copywriting_env_int("SHUYING_AI_BATCH_MAX_FRAMES", None, 32, 1200)
        if override_max_clips is not None:
            profile["adaptive_max_clips"] = override_max_clips
            profile["adaptive_min_clips"] = min(int(profile.get("adaptive_min_clips", 1) or 1), override_max_clips)
        if override_start_clips is not None:
            profile["max_clips"] = override_start_clips
            profile["adaptive_max_clips"] = max(int(profile.get("adaptive_max_clips", override_start_clips) or override_start_clips), override_start_clips)
        if override_max_frames is not None:
            profile["adaptive_max_frames"] = override_max_frames
            profile["adaptive_min_frames"] = min(int(profile.get("adaptive_min_frames", 32) or 32), override_max_frames)
        if override_start_frames is not None:
            profile["max_frames"] = override_start_frames
            profile["adaptive_max_frames"] = max(int(profile.get("adaptive_max_frames", override_start_frames) or override_start_frames), override_start_frames)
        allow_multi_story = os.environ.get("SHUYING_ALLOW_MULTI_STORY_BUCKET_BATCH", "").strip().lower()
        disable_multi_story = os.environ.get("SHUYING_DISABLE_MULTI_STORY_BUCKET_BATCH", "").strip().lower() in {"1", "true", "yes", "on"}
        if allow_multi_story in {"0", "false", "no", "off"}:
            disable_multi_story = True
        if story_bucket_ready and disable_multi_story:
            profile["max_clips"] = 1
            profile["adaptive_min_clips"] = 1
            profile["adaptive_max_clips"] = 1
            profile["max_frames"] = max(int(profile.get("max_frames", 112) or 112), 112)
            profile["adaptive_min_frames"] = max(96, int(profile.get("adaptive_min_frames", 96) or 96))
            profile["adaptive_max_frames"] = max(profile["max_frames"], min(int(profile.get("adaptive_max_frames", 128) or 128), 160))
        profile["bucket_ready"] = bucket_ready
        profile["story_bucket_ready"] = story_bucket_ready
        profile["story_bucket_video_ready"] = story_bucket_video_ready
        profile["ignore_provider_worker_cache"] = bool(story_bucket_ready)
        profile["force_local_images"] = force_local_images
        profile["local_frame_count"] = local_ready_frames
        profile["clip_count"] = clip_count
        profile["frame_count"] = frame_count
        profile["average_frames"] = average_frames
        profile["adaptive_min_clips"] = max(1, int(profile.get("adaptive_min_clips", 1) or 1))
        profile["adaptive_max_clips"] = max(profile["adaptive_min_clips"], int(profile.get("adaptive_max_clips", profile["max_clips"]) or profile["max_clips"]))
        profile["max_clips"] = max(profile["adaptive_min_clips"], min(int(profile.get("max_clips", 1) or 1), profile["adaptive_max_clips"]))
        profile["adaptive_min_frames"] = max(1, int(profile.get("adaptive_min_frames", 1) or 1))
        profile["adaptive_max_frames"] = max(profile["adaptive_min_frames"], int(profile.get("adaptive_max_frames", profile["max_frames"]) or profile["max_frames"]))
        profile["max_frames"] = max(profile["adaptive_min_frames"], min(int(profile.get("max_frames", 1) or 1), profile["adaptive_max_frames"]))
        profile["workers"] = max(1, int(profile.get("workers", 1) or 1))
        profile["adaptive_max_workers"] = max(profile["workers"], int(profile.get("adaptive_max_workers", profile["workers"]) or profile["workers"]))
        profile["adaptive_min_workers"] = max(1, min(int(profile.get("adaptive_min_workers", 1) or 1), profile["workers"]))
        return profile

    def build_video_copywriting_ai_batches(self, clip_payloads, max_clips=None, max_frames=None):
        if max_clips is None or max_frames is None:
            profile = self.get_video_copywriting_ai_batch_profile(clip_payloads)
            max_clips = profile["max_clips"] if max_clips is None else max_clips
            max_frames = profile["max_frames"] if max_frames is None else max_frames
        max_clips = max(1, int(max_clips or 1))
        max_frames = max(1, int(max_frames or 1))
        batches = []
        current = []
        current_frames = 0
        for item in clip_payloads or []:
            frame_count = len(item.get("frame_infos") or [])
            if current and (len(current) >= max_clips or current_frames + frame_count > max_frames):
                batches.append(current)
                current = []
                current_frames = 0
            current.append(item)
            current_frames += frame_count
        if current:
            batches.append(current)
        return batches

    def get_video_copywriting_ai_batch_workers(self, batch_count, clip_payloads=None):
        env_value = os.environ.get("SHUYING_AI_BATCH_WORKERS", "").strip()
        try:
            batch_count = max(int(batch_count or 1), 1)
        except (TypeError, ValueError):
            batch_count = 1
        if env_value:
            try:
                return max(1, min(int(env_value), 8, batch_count))
            except (TypeError, ValueError):
                pass
        if clip_payloads is not None:
            profile = self.get_video_copywriting_ai_batch_profile(clip_payloads)
            profile_workers = int(profile.get("workers", 1) or 1)
            profile_max_workers = int(profile.get("adaptive_max_workers", profile_workers) or profile_workers)
            cpu_count = os.cpu_count() or 4
            memory_info = get_system_memory_info()
            available_memory_gb = memory_info.get("available_gb")
            memory_load_percent = memory_info.get("load_percent")
            adaptive_cap = profile_max_workers
            if not profile.get("story_bucket_ready"):
                if batch_count >= 12 and cpu_count >= 16:
                    adaptive_cap = max(adaptive_cap, 6)
                elif batch_count >= 8 and cpu_count >= 10:
                    adaptive_cap = max(adaptive_cap, 5)
                elif batch_count >= 5 and cpu_count >= 8:
                    adaptive_cap = max(adaptive_cap, 4)
            if available_memory_gb is not None:
                if available_memory_gb < 3:
                    adaptive_cap = min(adaptive_cap, 2)
                elif available_memory_gb < 5:
                    adaptive_cap = min(adaptive_cap, 3)
            if memory_load_percent is not None:
                if memory_load_percent >= 90:
                    adaptive_cap = min(adaptive_cap, 2)
                elif memory_load_percent >= 82:
                    adaptive_cap = min(adaptive_cap, 3)
            return max(1, min(adaptive_cap, 8, batch_count))
        if batch_count >= 30:
            return min(6, batch_count)
        if batch_count >= 10:
            return min(5, batch_count)
        return max(1, min(4, batch_count))

    def build_video_copywriting_ai_batch_from_queue(self, pending_items, max_clips, max_frames):
        max_clips = max(1, int(max_clips or 1))
        max_frames = max(1, int(max_frames or 1))
        batch = []
        frame_total = 0
        while pending_items and len(batch) < max_clips:
            item = pending_items[0]
            frame_count = len((item or {}).get("frame_infos") or [])
            if batch and frame_total + frame_count > max_frames:
                break
            batch.append(pending_items.popleft())
            frame_total += frame_count
        if not batch and pending_items:
            batch.append(pending_items.popleft())
        return batch
