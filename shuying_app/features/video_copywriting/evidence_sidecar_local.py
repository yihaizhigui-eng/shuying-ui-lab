# -*- coding: utf-8 -*-
"""Video copywriting local story bucket evidence preparation."""

from __future__ import annotations

import base64
import concurrent.futures
import json
import math
import os
import re
import subprocess
import uuid
from pathlib import Path

_deps = {}
BUCKET_PROXY_RETRY_ATTEMPTS = 3
VIDEO_COPYWRITING_AI_LOCAL_IMAGE_HARD_BYTES = 1024 * 1024
VIDEO_COPYWRITING_AI_LOCAL_IMAGE_MAX_DIM = 960
VIDEO_COPYWRITING_AI_LOCAL_IMAGE_TARGET_BYTES = 420 * 1024
VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT = 3
VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT = 6
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_COUNT = 8
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_SECONDS = 36
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_TARGET_BYTES = 8 * 1024 * 1024
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_MAX_BYTES = 18 * 1024 * 1024
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_COUNT = 6
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_SECONDS = 60
VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_TARGET_BYTES = 12 * 1024 * 1024
VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS = 240
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE = "96k"
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE = "900k"
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE = "1800k"
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CACHE_VERSION = "story-bucket-video-v1"
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CONTENT_TYPE = "video/mp4"
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE = "1200k"
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH = 960
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_BYTES = 64 * 1024
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_DURATION_RATIO = 0.65


def configure_video_copywriting_evidence_sidecar_local_dependencies(**deps):
    global BUCKET_PROXY_RETRY_ATTEMPTS, VIDEO_COPYWRITING_AI_LOCAL_IMAGE_HARD_BYTES, VIDEO_COPYWRITING_AI_LOCAL_IMAGE_MAX_DIM, VIDEO_COPYWRITING_AI_LOCAL_IMAGE_TARGET_BYTES, VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT, VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_COUNT, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_TARGET_BYTES, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_MAX_BYTES, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_COUNT, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_TARGET_BYTES, VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CACHE_VERSION, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CONTENT_TYPE, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_BYTES, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_DURATION_RATIO
    _deps.update(deps)
    BUCKET_PROXY_RETRY_ATTEMPTS = deps.get("BUCKET_PROXY_RETRY_ATTEMPTS", BUCKET_PROXY_RETRY_ATTEMPTS)
    VIDEO_COPYWRITING_AI_LOCAL_IMAGE_HARD_BYTES = deps.get("VIDEO_COPYWRITING_AI_LOCAL_IMAGE_HARD_BYTES", VIDEO_COPYWRITING_AI_LOCAL_IMAGE_HARD_BYTES)
    VIDEO_COPYWRITING_AI_LOCAL_IMAGE_MAX_DIM = deps.get("VIDEO_COPYWRITING_AI_LOCAL_IMAGE_MAX_DIM", VIDEO_COPYWRITING_AI_LOCAL_IMAGE_MAX_DIM)
    VIDEO_COPYWRITING_AI_LOCAL_IMAGE_TARGET_BYTES = deps.get("VIDEO_COPYWRITING_AI_LOCAL_IMAGE_TARGET_BYTES", VIDEO_COPYWRITING_AI_LOCAL_IMAGE_TARGET_BYTES)
    VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_LOCAL_MIN_FRAME_LIMIT)
    VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT", VIDEO_COPYWRITING_AI_REQUEST_STORY_BUCKET_VIDEO_ANCHOR_FRAME_LIMIT)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_COUNT = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_COUNT", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_COUNT)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_SECONDS = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_SECONDS", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_MAX_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_TARGET_BYTES = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_TARGET_BYTES", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_FINE_PART_TARGET_BYTES)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_MAX_BYTES = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_MAX_BYTES", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_MAX_BYTES)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_COUNT = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_COUNT", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_COUNT)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_SECONDS = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_SECONDS", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_MAX_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_TARGET_BYTES = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_TARGET_BYTES", VIDEO_COPYWRITING_STORY_BUCKET_INLINE_VIDEO_PART_TARGET_BYTES)
    VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS", VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CACHE_VERSION = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CACHE_VERSION", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CACHE_VERSION)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CONTENT_TYPE = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CONTENT_TYPE", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_CONTENT_TYPE)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_BYTES = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_BYTES", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_BYTES)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_DURATION_RATIO = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_DURATION_RATIO", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MIN_DURATION_RATIO)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video copywriting evidence payload dependency not configured: {name}")
    return value


def format_bucket_proxy_error_summary(*args, **kwargs):
    return _dep("format_bucket_proxy_error_summary")(*args, **kwargs)


def get_ffmpeg_path(*args, **kwargs):
    return _dep("get_ffmpeg_path")(*args, **kwargs)


def get_ffprobe_path(*args, **kwargs):
    return _dep("get_ffprobe_path")(*args, **kwargs)


def get_tos_module(*args, **kwargs):
    return _dep("get_tos_module")(*args, **kwargs)


def get_video_copywriting_bucket_upload_workers(*args, **kwargs):
    return _dep("get_video_copywriting_bucket_upload_workers")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


def save_bucket_proxy_settings(*args, **kwargs):
    return _dep("save_bucket_proxy_settings")(*args, **kwargs)


class VideoCopywritingEvidenceSidecarLocalMixin:
        def prepare_video_copywriting_local_story_bucket_evidence(self, video_path, clip_payloads, task_id, reason="", list_payloads=None):
            clip_payloads = list(clip_payloads or [])
            if not clip_payloads:
                return False
            list_payloads = list(list_payloads or clip_payloads)
            root = self.get_video_copywriting_local_evidence_root(video_path)
            if not root:
                self.append_backend_log("本地剧情桶证据包不可用：无法创建本地缓存目录", level="ERROR")
                return False
            prefix = self.build_video_copywriting_bucket_prefix(video_path)
            ready_frames = 0
            ready_videos = 0
            text_count = 0
            manifest_count = 0
            for item in clip_payloads:
                if task_id != getattr(self, "video_copywriting_task_id", None):
                    return False
                if not isinstance(item, dict):
                    continue
                clip_index = int(item.get("index", 0) or 0)
                unit_kind = self.get_video_copywriting_unit_kind(item)
                unit_folder = f"story_buckets/bucket_{clip_index:04d}" if unit_kind == "story_bucket" else f"clips/clip_{clip_index:04d}"
                local_unit_dir = root / Path(unit_folder.replace("/", os.sep))
                try:
                    (local_unit_dir / "frames").mkdir(parents=True, exist_ok=True)
                except OSError:
                    continue
                prepared_video = self.prepare_video_copywriting_story_bucket_local_video_file(video_path, item, prefix, task_id)
                if prepared_video:
                    item["local_video_path"] = str(prepared_video)
                    item["bucket_video_local_path"] = str(prepared_video)
                    item["local_video_available"] = True
                    ready_videos += 1
                    try:
                        text_path = Path(prepared_video).with_suffix(".txt")
                        text_payload = ""
                        if text_path.exists():
                            try:
                                existing_text = text_path.read_text(encoding="utf-8")
                            except OSError:
                                existing_text = ""
                            existing_raw = self.extract_valid_video_copywriting_video_bucket_recognition_raw(
                                existing_text,
                                item=item,
                                clip_index=clip_index,
                            )
                            has_source_tracks = bool(
                                item.get("video_bucket_writing_entries")
                                or item.get("video_bucket_corrected_entries")
                                or item.get("video_bucket_raw_text")
                                or item.get("video_bucket_recognition_text")
                            )
                            if existing_raw and not has_source_tracks:
                                text_payload = existing_text.strip() + "\n"
                                item["video_bucket_raw_text"] = existing_raw
                                item["video_bucket_recognition_text"] = existing_raw
                        if not text_payload:
                            text_payload = self.build_video_copywriting_video_bucket_text_evidence(item)
                            text_path.write_text(text_payload, encoding="utf-8")
                        item["local_video_text_path"] = str(text_path)
                        item["video_bucket_text"] = text_payload
                        text_count += 1
                    except OSError:
                        item["local_video_text_path"] = ""
                if unit_kind == "story_bucket":
                    item["local_manifest_available"] = False
                    item["local_manifest_path"] = ""
                    item["local_evidence_root"] = str(root)
                    continue
                for frame_index, info in enumerate(item.get("frame_infos") or [], 1):
                    if not isinstance(info, dict):
                        continue
                    frame_path = Path(str(info.get("path") or ""))
                    if not frame_path.exists():
                        continue
                    frame_ms = int(round(float(info.get("time", 0.0) or 0.0) * 1000))
                    local_key = f"{prefix}/{unit_folder}/frames/frame_{frame_index:03d}_{frame_ms}.jpg"
                    info["local_evidence_key"] = local_key
                    info["local_evidence_path"] = str(frame_path)
                    info["local_evidence_ready"] = True
                    ready_frames += 1
                if not (item.get("frame_infos") or []):
                    continue
                manifest = self.build_video_copywriting_transport_manifest(video_path, item, clip_payloads)
                manifest_path = local_unit_dir / "manifest.json"
                try:
                    temp_path = manifest_path.with_name(f"{manifest_path.name}.{uuid.uuid4().hex}.tmp")
                    temp_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
                    os.replace(temp_path, manifest_path)
                    item["local_manifest_key"] = f"{prefix}/{unit_folder}/manifest.json"
                    item["local_manifest_path"] = str(manifest_path)
                    item["local_manifest_available"] = True
                    item["local_evidence_root"] = str(root)
                    manifest_count += 1
                except OSError:
                    item["local_manifest_available"] = False
            video_bucket_list_path = self.write_video_copywriting_video_bucket_sidecars(video_path, list_payloads)
            if video_bucket_list_path:
                self.append_backend_log(f"视频桶列表已写入：{video_bucket_list_path}")
            reason_text = f" | {reason}" if str(reason or "").strip() else ""
            unit_label = self.get_video_copywriting_item_unit_label(clip_payloads[0] if clip_payloads else {})
            self.append_video_copywriting_backend_progress(
                "本地证据包",
                getattr(self, "backend_live_progress_target_ratio", 0.0),
                (
                    f"本地{unit_label}证据包已就绪 | 小视频 {ready_videos}/{len(clip_payloads)} | txt {text_count}/{len(clip_payloads)} | 旧抽帧路线已禁用{reason_text}"
                    if unit_label == "剧情桶"
                    else f"本地{unit_label}证据包已就绪 | 帧图 {ready_frames}/{sum(len((item or {}).get('frame_infos') or []) for item in clip_payloads)} | manifest {manifest_count}/{len(clip_payloads)}{reason_text}"
                ),
                task_id=task_id,
                force=True,
                task_key="local-story-bucket-evidence",
            )
            self.append_video_copywriting_backend_progress(
                "本地视频桶",
                getattr(self, "backend_live_progress_target_ratio", 0.0),
                f"本地{unit_label}视频桶已就绪 | 小视频 {ready_videos}/{len(clip_payloads)} | txt {text_count}/{len(clip_payloads)} | 图片证据 0{reason_text}",
                task_id=task_id,
                force=True,
                task_key="local-video-bucket-evidence",
            )
            return ready_videos > 0 or text_count > 0 or (ready_frames > 0 and manifest_count > 0)
