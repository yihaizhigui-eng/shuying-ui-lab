# -*- coding: utf-8 -*-
"""Video copywriting story bucket local video transcoding helpers."""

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

from shuying_app.services.process_manager import (
    build_background_process_env,
    get_background_process_creationflags,
)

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


def configure_evidence_video_transcode_dependencies(**deps):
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


class VideoCopywritingEvidenceVideoTranscodeMixin:
    def get_video_copywriting_story_bucket_video_encoder_candidates(self, ffmpeg):
        disabled = os.environ.get("SHUYING_DISABLE_STORY_BUCKET_HWENC", "").strip().lower() in {"1", "true", "yes", "on"}
        encoders = set()
        if not disabled:
            cached = getattr(self, "_video_copywriting_story_bucket_video_encoders", None)
            if isinstance(cached, set):
                encoders = set(cached)
            else:
                creationflags = get_background_process_creationflags()
                try:
                    result = subprocess.run(
                        [str(ffmpeg), "-hide_banner", "-encoders"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        creationflags=creationflags,
                        env=build_background_process_env(thread_budget=2),
                        timeout=8,
                    )
                    output = result.stdout or ""
                    for encoder in ("h264_nvenc", "h264_qsv", "h264_amf"):
                        if encoder in output:
                            encoders.add(encoder)
                except Exception:
                    encoders = set()
                self._video_copywriting_story_bucket_video_encoders = set(encoders)
        candidates = []
        for encoder in ("h264_nvenc", "h264_qsv", "h264_amf"):
            if encoder in encoders:
                candidates.append(encoder)
        candidates.append("libx264")
        return candidates

    def get_video_copywriting_story_bucket_video_threads(self):
        mode = os.environ.get("SHUYING_LOCAL_EVIDENCE_PIPELINE", "").strip().lower()
        default = 1 if mode in {"stagger", "smooth", "safe"} else 2
        raw = os.environ.get("SHUYING_STORY_BUCKET_VIDEO_FFMPEG_THREADS", "").strip()
        if raw:
            try:
                return max(1, min(int(float(raw)), 4))
            except (TypeError, ValueError):
                pass
        return default

    def build_video_copywriting_story_bucket_video_transcode_command(self, ffmpeg, video_path, local_path, start, length, encoder):
        scale_filter = f"scale=min({int(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAX_WIDTH)}\\,iw):-2"
        command = [
            str(ffmpeg),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-threads",
            str(self.get_video_copywriting_story_bucket_video_threads()),
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{length:.3f}",
            "-i",
            str(video_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-vf",
            scale_filter,
            "-c:v",
            str(encoder),
        ]
        if encoder == "h264_nvenc":
            command.extend(
                [
                    "-preset",
                    "fast",
                    "-b:v",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE),
                    "-maxrate",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE),
                    "-bufsize",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE),
                    "-pix_fmt",
                    "yuv420p",
                ]
            )
        elif encoder == "h264_qsv":
            command.extend(
                [
                    "-preset",
                    "veryfast",
                    "-b:v",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE),
                    "-maxrate",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE),
                    "-bufsize",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE),
                ]
            )
        elif encoder == "h264_amf":
            command.extend(
                [
                    "-quality",
                    "speed",
                    "-b:v",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE),
                    "-maxrate",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE),
                    "-bufsize",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE),
                ]
            )
        else:
            command.extend(
                [
                    "-preset",
                    "veryfast",
                    "-b:v",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BITRATE),
                    "-maxrate",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_MAXRATE),
                    "-bufsize",
                    str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_BUFSIZE),
                    "-pix_fmt",
                    "yuv420p",
                ]
            )
        command.extend(
            [
                "-c:a",
                "aac",
                "-b:a",
                str(VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_AUDIO_BITRATE),
                "-ac",
                "2",
                "-ar",
                "44100",
                "-movflags",
                "+faststart",
                str(local_path),
            ]
        )
        return command

    def transcode_video_copywriting_story_bucket_video_file(self, video_path, local_path, start, length, expected_duration, task_id):
        if not local_path:
            return None
        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            return None
        if task_id != getattr(self, "video_copywriting_task_id", None):
            return None
        try:
            start = max(float(start or 0.0), 0.0)
            length = max(float(length or 0.0), 0.05)
            expected_duration = max(float(expected_duration or length), 0.05)
        except (TypeError, ValueError):
            return None
        creationflags = get_background_process_creationflags()
        local_path = Path(local_path)
        local_path.parent.mkdir(parents=True, exist_ok=True)
        for encoder in self.get_video_copywriting_story_bucket_video_encoder_candidates(ffmpeg):
            transcode_command = self.build_video_copywriting_story_bucket_video_transcode_command(
                ffmpeg,
                video_path,
                local_path,
                start,
                length,
                encoder,
            )
            try:
                result = subprocess.run(
                    transcode_command,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creationflags,
                    env=build_background_process_env(thread_budget=2),
                    timeout=max(60, min(900, length * 8 + 60)),
                )
                if result.returncode == 0 and self.is_video_copywriting_story_bucket_video_file_ready(local_path, expected_duration):
                    if encoder != "libx264" and not getattr(self, "_video_copywriting_story_bucket_hwenc_logged", False):
                        self._video_copywriting_story_bucket_hwenc_logged = True
                        try:
                            self.append_backend_log(f"剧情桶视频已启用硬件编码：{encoder}，不减少证据数据量。")
                        except Exception:
                            pass
                    return local_path
            except Exception:
                pass
            try:
                if local_path.exists():
                    local_path.unlink()
            except OSError:
                pass
        if os.environ.get("SHUYING_STORY_BUCKET_VIDEO_ALLOW_COPY_FALLBACK", "").strip().lower() not in {"1", "true", "yes", "on"}:
            return None
        copy_command = [
            str(ffmpeg),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{length:.3f}",
            "-i",
            str(video_path),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            "-avoid_negative_ts",
            "make_zero",
            str(local_path),
        ]
        try:
            result = subprocess.run(
                copy_command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
                env=build_background_process_env(thread_budget=2),
                timeout=max(18, min(240, length * 3 + 18)),
            )
            if result.returncode == 0 and self.is_video_copywriting_story_bucket_video_file_ready(local_path, expected_duration):
                return local_path
        except Exception:
            pass
        try:
            if local_path.exists():
                local_path.unlink()
        except OSError:
            pass
        return None

    def prepare_video_copywriting_story_bucket_local_video_file(self, video_path, item, prefix, task_id):
        local_path, _key, start, end = self.build_video_copywriting_story_bucket_video_paths(video_path, item, prefix)
        if not local_path:
            return None
        expected_duration = max(end - start, 0.05)
        try:
            if self.is_video_copywriting_story_bucket_video_file_ready(local_path, expected_duration):
                return local_path
        except OSError:
            pass
        return self.transcode_video_copywriting_story_bucket_video_file(
            video_path,
            local_path,
            start,
            expected_duration,
            expected_duration,
            task_id,
        )
