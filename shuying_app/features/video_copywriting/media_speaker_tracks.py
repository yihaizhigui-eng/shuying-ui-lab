# -*- coding: utf-8 -*-
"""Video copywriting speaker track enrichment helpers."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from shuying_app.config import paths as modular_paths

_deps = {}
BASE_DIR = Path(".")
SPEAKER_TRACK_VERSION = "speaker-track-unavailable"
SpeakerTrackEngine = None
VIDEO_COPYWRITING_OCR_FPS = 12
VIDEO_COPYWRITING_OCR_MIN_SUBTITLE_MS = 250
VIDEO_COPYWRITING_OCR_TARGET_LANGUAGE = "auto"
VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_SECONDS = 30.0
VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_GAP_SECONDS = 3.0
VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MIN_LINES = 2
VIDEO_COPYWRITING_ORIGINAL_SEGMENT_PREFERRED_MIN_LINES = 2



def configure_video_copywriting_media_speaker_tracks_dependencies(**deps):
    global BASE_DIR, SPEAKER_TRACK_VERSION, SpeakerTrackEngine, VIDEO_COPYWRITING_OCR_FPS, VIDEO_COPYWRITING_OCR_MIN_SUBTITLE_MS, VIDEO_COPYWRITING_OCR_TARGET_LANGUAGE, VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_SECONDS, VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_GAP_SECONDS, VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MIN_LINES, VIDEO_COPYWRITING_ORIGINAL_SEGMENT_PREFERRED_MIN_LINES
    _deps.update(deps)
    BASE_DIR = deps.get("BASE_DIR", BASE_DIR)
    SPEAKER_TRACK_VERSION = deps.get("SPEAKER_TRACK_VERSION", SPEAKER_TRACK_VERSION)
    SpeakerTrackEngine = deps.get("SpeakerTrackEngine", SpeakerTrackEngine)
    VIDEO_COPYWRITING_OCR_FPS = deps.get("VIDEO_COPYWRITING_OCR_FPS", VIDEO_COPYWRITING_OCR_FPS)
    VIDEO_COPYWRITING_OCR_MIN_SUBTITLE_MS = deps.get("VIDEO_COPYWRITING_OCR_MIN_SUBTITLE_MS", VIDEO_COPYWRITING_OCR_MIN_SUBTITLE_MS)
    VIDEO_COPYWRITING_OCR_TARGET_LANGUAGE = deps.get("VIDEO_COPYWRITING_OCR_TARGET_LANGUAGE", VIDEO_COPYWRITING_OCR_TARGET_LANGUAGE)
    VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_SECONDS = deps.get("VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_SECONDS", VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_SECONDS)
    VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_GAP_SECONDS = deps.get("VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_GAP_SECONDS", VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MAX_GAP_SECONDS)
    VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MIN_LINES = deps.get("VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MIN_LINES", VIDEO_COPYWRITING_ORIGINAL_SEGMENT_MIN_LINES)
    VIDEO_COPYWRITING_ORIGINAL_SEGMENT_PREFERRED_MIN_LINES = deps.get("VIDEO_COPYWRITING_ORIGINAL_SEGMENT_PREFERRED_MIN_LINES", VIDEO_COPYWRITING_ORIGINAL_SEGMENT_PREFERRED_MIN_LINES)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video copywriting media evidence dependency not configured: {name}")
    return value


def append_subocr_acceleration_args(*args, **kwargs):
    return _dep("append_subocr_acceleration_args")(*args, **kwargs)


def asr_output_has_content(*args, **kwargs):
    return _dep("asr_output_has_content")(*args, **kwargs)


def build_subocr_runner_command(*args, **kwargs):
    return _dep("build_subocr_runner_command")(*args, **kwargs)


def build_whisper_cpp_transcribe_command(*args, **kwargs):
    return _dep("build_whisper_cpp_transcribe_command")(*args, **kwargs)


def cleanup_asr_outputs(*args, **kwargs):
    return _dep("cleanup_asr_outputs")(*args, **kwargs)


def describe_asr_command_backend(*args, **kwargs):
    return _dep("describe_asr_command_backend")(*args, **kwargs)


def format_subocr_acceleration_diagnostic(*args, **kwargs):
    return _dep("format_subocr_acceleration_diagnostic")(*args, **kwargs)


def get_asr_model_identity(*args, **kwargs):
    return _dep("get_asr_model_identity")(*args, **kwargs)


def get_asr_model_label(*args, **kwargs):
    return _dep("get_asr_model_label")(*args, **kwargs)


def get_faster_whisper_model_path(*args, **kwargs):
    return _dep("get_faster_whisper_model_path")(*args, **kwargs)


def get_ffmpeg_path(*args, **kwargs):
    return _dep("get_ffmpeg_path")(*args, **kwargs)


def get_ffmpeg_worker_threads(*args, **kwargs):
    return _dep("get_ffmpeg_worker_threads")(*args, **kwargs)


def get_ort_directml_capi_dir(*args, **kwargs):
    return _dep("get_ort_directml_capi_dir")(*args, **kwargs)


def get_subocr_dir(*args, **kwargs):
    return _dep("get_subocr_dir")(*args, **kwargs)


def get_subocr_runner_path(*args, **kwargs):
    return _dep("get_subocr_runner_path")(*args, **kwargs)


def get_whisper_cpp_executable(*args, **kwargs):
    return _dep("get_whisper_cpp_executable")(*args, **kwargs)


def get_whisper_model_path(*args, **kwargs):
    return _dep("get_whisper_model_path")(*args, **kwargs)


def is_fast_asr_command(*args, **kwargs):
    return _dep("is_fast_asr_command")(*args, **kwargs)


def is_funasr_command(*args, **kwargs):
    return _dep("is_funasr_command")(*args, **kwargs)



class VideoCopywritingMediaSpeakerTracksMixin:
    def enrich_video_copywriting_audio_with_speaker_tracks(self, audio_segments, task_id=None, audio_path=None):
        segments = list(audio_segments or [])
        if not segments or SpeakerTrackEngine is None:
            self.video_copywriting_speaker_track_meta = {
                "version": SPEAKER_TRACK_VERSION,
                "enabled": False,
                "reason": "speaker track engine unavailable",
            }
            return segments
        if os.environ.get("SHUYING_DISABLE_SPEAKER_TRACKS", "").strip().lower() in {"1", "true", "yes", "on"}:
            self.video_copywriting_speaker_track_meta = {
                "version": SPEAKER_TRACK_VERSION,
                "enabled": False,
                "reason": "disabled by environment",
            }
            return segments
        try:
            if self.video_copywriting_speaker_track_engine is None:
                self.video_copywriting_speaker_track_engine = SpeakerTrackEngine(
                    cache_dir=modular_paths.runtime_state_dir() / "cache" / "speaker_tracks"
                )
            enriched, meta = self.video_copywriting_speaker_track_engine.annotate_segments(segments, audio_path=audio_path)
        except Exception as error:
            self.video_copywriting_speaker_track_meta = {
                "version": SPEAKER_TRACK_VERSION,
                "enabled": False,
                "reason": str(error)[:160],
            }
            return segments
        self.video_copywriting_speaker_track_meta = meta if isinstance(meta, dict) else {}
        if task_id is None or task_id == self.video_copywriting_task_id:
            speaker_count = int((self.video_copywriting_speaker_track_meta or {}).get("speaker_count", 0) or 0)
            mode = str((self.video_copywriting_speaker_track_meta or {}).get("mode") or "")
            self.append_video_copywriting_backend_progress(
                "声纹轨迹整理",
                getattr(self, "backend_live_progress_target_ratio", 0.0),
                f"ASR 说话人轨迹完成 | 稳定声纹 {speaker_count} | {mode or 'continuity'}",
                task_id=task_id,
                force=True,
                task_key="speaker-track",
            )
        return enriched or segments
