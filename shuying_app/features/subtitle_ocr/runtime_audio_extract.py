# -*- coding: utf-8 -*-
"""Subtitle OCR audio transcript extraction flow."""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path

from shuying_app.workers.asr_runtime import estimate_asr_expected_seconds

from . import runtime_audio_config as cfg
from .runtime_audio_config import (
    describe_asr_command_backend,
    get_asr_command_model,
    get_asr_model_identity,
    get_asr_model_label,
    get_ffmpeg_path,
    get_ffmpeg_worker_threads,
    get_whisper_cpp_executable,
    get_whisper_model_path,
)


def extract_subtitle_audio_transcript(self, video_path):
    video_path = str(video_path or "").strip()
    if not video_path or not Path(video_path).exists():
        return "", {"enabled": False, "status": "未找到可用于音频对照的视频"}
    whisper_exe = get_whisper_cpp_executable()
    whisper_model = get_whisper_model_path()
    ffmpeg = get_ffmpeg_path()
    if not whisper_exe or not whisper_model:
        return "", {"enabled": False, "status": "未配置 Whisper 语音识别资源"}
    if not ffmpeg:
        return "", {"enabled": False, "status": "未找到 ffmpeg，无法提取音频"}

    asr_model = get_asr_model_identity(whisper_model)
    asr_model_name = get_asr_model_label(asr_model)
    video_duration = max(float(getattr(self, "video_duration_seconds", 0.0) or 0.0), 0.0)
    focus_filter, focus_info = self.build_subtitle_audio_focus_filter(video_duration)
    focus_signature = ""
    if focus_filter and focus_info:
        focus_signature = f"{focus_info.get('ranges', 0)}:{int(float(focus_info.get('seconds', 0.0) or 0.0) * 10)}"
    try:
        video_stat = Path(video_path).stat()
        cache_key = (
            str(Path(video_path).resolve()),
            int(video_stat.st_mtime),
            int(video_stat.st_size),
            str(asr_model),
            focus_signature,
            cfg.WHISPER_CHINESE_PROMPT,
        )
        cached = getattr(self, "subtitle_audio_transcript_cache", {}).get(cache_key)
        if cached:
            try:
                cached_info = cached[1] if isinstance(cached, tuple) and len(cached) > 1 else {}
                cached_count = int((cached_info or {}).get("line_count", 0) or 0)
                self.schedule_subtitle_status_from_worker(f"已复用音频对白转写，共 {cached_count} 行", 0.94)
            except Exception:
                pass
            return cached
    except OSError:
        cache_key = None

    asr_audio_seconds = max(float(focus_info.get("seconds", 0.0) if focus_info else 0.0), 0.0) or video_duration
    extract_expected = max(3.0, min(45.0, asr_audio_seconds / 35.0 if asr_audio_seconds else 8.0))
    focus_status = ""
    if focus_filter and focus_info:
        duration = max(float(focus_info.get("duration", 0.0) or 0.0), 0.0)
        seconds = max(float(focus_info.get("seconds", 0.0) or 0.0), 0.0)
        saved = 0
        if duration > 0:
            saved = max(0, min(99, int(round((1 - seconds / duration) * 100))))
        focus_status = f"（已按字幕时间段提速，减少约 {saved}% 音频）"

    self.schedule_subtitle_status_from_worker(f"正在提取音频对白 0%{focus_status}", 0.89, display_text="0%")
    audio_dir = Path(tempfile.gettempdir()) / "cineflow_subtitle_audio"
    audio_dir.mkdir(exist_ok=True)
    stem = f"subtitle_audio_{int(time.time() * 1000)}_{os.getpid()}"
    wav_path = audio_dir / f"{stem}.wav"
    output_base = audio_dir / f"{stem}_whisper"
    output_srt = output_base.with_suffix(".srt")
    output_txt = output_base.with_suffix(".txt")
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    ffmpeg_command = [
        str(ffmpeg),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        str(get_ffmpeg_worker_threads()),
        "-i",
        video_path,
        "-vn",
    ]
    if focus_filter:
        ffmpeg_command.extend(["-af", focus_filter])
    ffmpeg_command.extend(
        [
            "-ac",
            "1",
            "-ar",
            "16000",
            str(wav_path),
        ]
    )
    try:
        extract_result = self.run_subtitle_aux_process(
            ffmpeg_command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            timeout=max(180, min(3600, asr_audio_seconds * 0.45 + 180 if asr_audio_seconds else 300)),
            progress_callback=lambda elapsed: self.schedule_subtitle_audio_realtime_progress(
                "正在提取音频对白",
                elapsed,
                extract_expected,
                0.88,
                0.02,
            ),
        )
        if extract_result.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size <= 0:
            return "", {"enabled": False, "status": "音频提取失败，已退回 OCR 标注"}

        self.schedule_subtitle_status_from_worker("正在转写音频对白 0%", 0.90, display_text="0%")

        def run_subtitle_asr(command):
            backend_label = describe_asr_command_backend(command)
            command_model = get_asr_command_model(command) or asr_model
            command_expected = estimate_asr_expected_seconds(asr_audio_seconds, command_model, backend_label)
            return self.run_subtitle_aux_process(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
                timeout=max(900, min(21600, asr_audio_seconds * 3.0 + 900 if asr_audio_seconds else 3600)),
                progress_callback=lambda elapsed: self.schedule_subtitle_audio_realtime_progress(
                    "正在转写音频对白",
                    elapsed,
                    command_expected,
                    0.90,
                    0.04,
                ),
            )

        def switch_subtitle_asr_to_fallback(_result):
            nonlocal asr_model, asr_model_name
            asr_model = whisper_model
            asr_model_name = get_asr_model_label(whisper_model)

        result, asr_model, _asr_fallback_used = self.run_asr_transcribe_command_with_fallback(
            run_subtitle_asr,
            whisper_exe,
            whisper_model,
            wav_path,
            output_base,
            with_timestamps=True,
            before_fallback=switch_subtitle_asr_to_fallback,
        )
        asr_model_name = get_asr_model_label(asr_model)
        transcript = ""
        srt_text = output_srt.read_text(encoding="utf-8", errors="replace") if output_srt.exists() else ""
        segments = self.parse_video_copywriting_srt_segments(srt_text)
        if segments:
            transcript = self.build_plain_audio_transcript(segments)
        else:
            if output_txt.exists():
                transcript = output_txt.read_text(encoding="utf-8", errors="replace").strip()
            if transcript:
                transcript = "\n".join(self.clean_subtitle_lines(transcript))
        if not transcript:
            transcript = self.clean_whisper_stdout(result.stdout)
        if result.returncode != 0 and not transcript:
            return "", {"enabled": False, "status": "Whisper 音频转写失败，已退回 OCR 标注"}
        line_count = len(self.clean_subtitle_lines(transcript))
        self.schedule_subtitle_status_from_worker(f"音频对白转写完成，共 {line_count} 行", 0.94)
        result_payload = (
            transcript,
            {
                "enabled": True,
                "status": f"已启用音频 ASR 对照（{asr_model_name}），共 {line_count} 行",
                "line_count": line_count,
                "model": asr_model_name,
            },
        )
        if cache_key:
            cache = getattr(self, "subtitle_audio_transcript_cache", {})
            cache[cache_key] = result_payload
            if len(cache) > 6:
                for old_key in list(cache.keys())[:-6]:
                    cache.pop(old_key, None)
            self.subtitle_audio_transcript_cache = cache
        return result_payload
    except subprocess.TimeoutExpired:
        return "", {"enabled": False, "status": "音频识别超时，已退回 OCR 标注"}
    except Exception as error:
        return "", {"enabled": False, "status": f"音频识别失败，已退回 OCR 标注：{error}"}
    finally:
        for temp_path in (wav_path, output_srt, output_txt):
            try:
                if temp_path.exists():
                    temp_path.unlink()
            except OSError:
                pass
