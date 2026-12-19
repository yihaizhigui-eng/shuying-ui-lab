# -*- coding: utf-8 -*-
"""Local ASR extraction for video-copywriting audio evidence."""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path

from shuying_app.services.process_manager import get_background_process_creationflags
from shuying_app.workers.asr_runtime import estimate_asr_expected_seconds

from .media_audio_transcript_config import (
    get_asr_model_identity,
    get_asr_model_label,
    get_ffmpeg_path,
    get_ffmpeg_worker_threads,
    get_whisper_cpp_executable,
    get_whisper_model_path,
)


def extract_video_copywriting_audio_transcript(self, video_path, duration, task_id):
    video_path = str(video_path or "").strip()
    if not video_path or not Path(video_path).exists():
        return [], {"enabled": False, "status": "未找到可用于音频识别的视频"}
    whisper_exe = get_whisper_cpp_executable()
    whisper_model = get_whisper_model_path()
    ffmpeg = get_ffmpeg_path()
    asr_model = get_asr_model_identity(whisper_model) if whisper_model else ""
    asr_model_name = get_asr_model_label(asr_model) if asr_model else ""
    if self.should_use_jiying_modelapi():
        root = self.get_jiying_modelapi_root()
        if root:
            cached = self.load_video_copywriting_audio_cache(video_path, duration, root)
            if cached:
                segments, info, cache_path = cached
                self.append_backend_log(f"述影 modelApi ASR 缓存命中：{len(segments)} 行")
                self.append_video_copywriting_backend_progress(
                    "音频对白识别",
                    0.39,
                    f"使用述影 ASR 缓存完成 | 音频行 {len(segments)} | {cache_path.name}",
                    task_id=task_id,
                    force=True,
                )
                return segments, info
        if whisper_exe and whisper_model and asr_model:
            cached = self.load_video_copywriting_audio_cache(video_path, duration, asr_model)
            if cached:
                segments, info, cache_path = cached
                self.append_backend_log(f"完整本地 ASR 缓存命中：{len(segments)} 行，跳过故障服务重试")
                self.append_video_copywriting_backend_progress(
                    "音频对白识别",
                    0.39,
                    f"使用完整本地 ASR 缓存 | 音频行 {len(segments)} | {cache_path.name}",
                    task_id=task_id,
                    force=True,
                )
                return segments, info
        try:
            return self.extract_video_copywriting_audio_transcript_with_jiying_modelapi(video_path, duration, task_id)
        except Exception as error:
            self.mark_jiying_modelapi_temporarily_unhealthy(reason=str(error))
            self.append_backend_log(
                f"述影 modelApi ASR 不可用，立即切换完整本地 ASR，音频证据和后续大模型校准保持启用：{str(error)[:180]}",
                level="WARN",
            )
            self.append_video_copywriting_backend_progress(
                "音频对白识别",
                0.365,
                "述影 ASR 未按时返回，已切换完整本地 ASR",
                task_id=task_id,
                force=True,
                level="WARN",
                task_key="jiying-modelapi-asr-fallback",
            )
    if not whisper_exe or not whisper_model:
        return [], {"enabled": False, "status": "未配置 Whisper 音频识别资源"}
    if not ffmpeg:
        return [], {"enabled": False, "status": "未找到 ffmpeg，无法提取音频"}

    cached = self.load_video_copywriting_audio_cache(video_path, duration, asr_model)
    if cached:
        segments, info, cache_path = cached
        self.append_backend_log(f"音频 ASR 缓存命中：{len(segments)} 行，模型 {info.get('model')}")
        self.append_video_copywriting_backend_progress(
            "音频对白识别",
            0.39,
            f"使用本地缓存完成 | 音频行 {len(segments)} | {cache_path.name}",
            task_id=task_id,
            force=True,
        )
        return segments, info

    duration = max(float(duration or 0.0), 0.0)
    audio_dir = Path(tempfile.gettempdir()) / "video_copywriting_audio" / f"task_{task_id}"
    audio_dir.mkdir(parents=True, exist_ok=True)
    stem = f"audio_{int(time.time() * 1000)}_{os.getpid()}"
    wav_path = audio_dir / f"{stem}.wav"
    output_base = audio_dir / f"{stem}_whisper"
    output_srt = output_base.with_suffix(".srt")
    output_txt = output_base.with_suffix(".txt")
    creationflags = get_background_process_creationflags()
    extract_expected = max(8.0, min(240.0, duration / 25.0 if duration else 20.0))
    whisper_expected = estimate_asr_expected_seconds(duration, asr_model)

    def publish_audio_progress(label, elapsed, base, span, expected):
        raw_ratio = max(0.0, float(elapsed or 0.0) / max(float(expected or 1.0), 1.0))
        local_ratio = max(0.0, min(raw_ratio, 0.95))
        ratio = base + span * local_ratio
        percent = int(local_ratio * 100)
        detail = f"{label} {percent}% | 模型 {asr_model_name}"
        if raw_ratio >= 0.95:
            detail = f"{label} {percent}% | 仍在处理 | 模型 {asr_model_name}"
        self.append_video_copywriting_backend_progress("音频对白识别", ratio, detail, task_id=task_id)
        self.after(
            0,
            lambda ratio=ratio, detail=detail: self.set_video_copywriting_progress(
                ratio,
                "正在听取音频对白",
                hint=detail,
                cap=0.39,
                running=True,
            ),
        )

    try:
        self.append_backend_log(f"音频 ASR 引擎：{asr_model_name}")
        extract_result = self.run_video_copywriting_aux_process(
            [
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
                "-ac",
                "1",
                "-ar",
                "16000",
                str(wav_path),
            ],
            task_id=task_id,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            timeout=max(180, min(3600, duration * 0.45 + 180 if duration else 300)),
            progress_callback=lambda elapsed: publish_audio_progress("正在提取音频", elapsed, 0.36, 0.01, extract_expected),
        )
        if extract_result.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size <= 0:
            return [], {"enabled": False, "status": "音频提取失败，已跳过 ASR 证据"}

        def run_audio_asr(command):
            return self.run_video_copywriting_aux_process(
                command,
                task_id=task_id,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=creationflags,
                timeout=max(900, min(21600, duration * 3.0 + 900 if duration else 3600)),
                progress_callback=lambda elapsed: publish_audio_progress("正在转写音频对白", elapsed, 0.37, 0.02, whisper_expected),
                progress_interval=2.0,
            )

        def switch_video_copywriting_asr_to_fallback(_result):
            nonlocal asr_model, asr_model_name
            asr_model = whisper_model
            asr_model_name = get_asr_model_label(whisper_model)
            self.append_backend_log(f"音频 ASR 加速引擎失败，已自动回退：{asr_model_name}", level="WARN")

        result, asr_model, _asr_fallback_used = self.run_asr_transcribe_command_with_fallback(
            run_audio_asr,
            whisper_exe,
            whisper_model,
            wav_path,
            output_base,
            with_timestamps=True,
            before_fallback=switch_video_copywriting_asr_to_fallback,
        )
        asr_model_name = get_asr_model_label(asr_model)
        srt_text = output_srt.read_text(encoding="utf-8", errors="replace") if output_srt.exists() else ""
        segments = self.parse_video_copywriting_srt_segments(srt_text)
        if not segments:
            transcript = output_txt.read_text(encoding="utf-8", errors="replace").strip() if output_txt.exists() else ""
            if not transcript:
                transcript = self.clean_whisper_stdout(result.stdout)
            segments = self.build_video_copywriting_fallback_audio_segments(transcript, duration)
        if result.returncode != 0 and not segments:
            return [], {"enabled": False, "status": "Whisper 音频转写失败，已跳过 ASR 证据"}
        info = {
            "enabled": bool(segments),
            "status": f"已启用音频 ASR 对照，共 {len(segments)} 行",
            "line_count": len(segments),
            "model": asr_model_name,
        }
        self.save_video_copywriting_audio_cache(video_path, duration, asr_model, segments, info)
        return segments, info
    except subprocess.TimeoutExpired:
        return [], {"enabled": False, "status": "音频 ASR 超时，已跳过音频证据"}
    except RuntimeError as error:
        if str(error) == "全感知识别任务已取消。":
            raise
        return [], {"enabled": False, "status": f"音频 ASR 失败，已跳过音频证据：{error}"}
    except Exception as error:
        return [], {"enabled": False, "status": f"音频 ASR 失败，已跳过音频证据：{error}"}
    finally:
        for temp_path in (wav_path, output_srt, output_txt):
            try:
                if temp_path.exists():
                    temp_path.unlink()
            except OSError:
                pass
