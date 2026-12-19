# -*- coding: utf-8 -*-
"""Subtitle extraction process helpers."""

from __future__ import annotations

import json
import subprocess

from shuying_app.services.process_manager import (
    build_background_process_env,
    get_background_process_creationflags,
)
from shuying_app.workers.media_runtime_paths import get_ffprobe_path, get_subocr_dir
from shuying_app.workers.runner_commands import (
    append_subocr_acceleration_args,
    build_subocr_runner_command,
    format_subocr_acceleration_diagnostic,
    get_subocr_runner_path,
)


class VideoCopywritingMediaSubtitlesExtractMixin:
    def terminate_process_quietly(self, process):
        try:
            self.terminate_process_tree(process, timeout=1.0)
        except Exception:
            pass

    def extract_video_copywriting_subtitles(
        self,
        video_path,
        duration,
        task_id,
        ocr_fps=12,
        min_subtitle_ms=250,
        target_language="zh",
    ):
        subocr_dir = get_subocr_dir()
        if not subocr_dir or not get_subocr_runner_path():
            return [], {"enabled": False, "status": "本地 OCR 资源不完整"}
        cached = self.load_video_copywriting_ocr_cache(
            video_path,
            duration,
            subocr_dir,
            ocr_fps,
            min_subtitle_ms,
            target_language,
        )
        if cached:
            subtitles, cache_path = cached
            return subtitles, {
                "enabled": True,
                "status": f"已读取 OCR 缓存，共 {len(subtitles)} 行",
                "cache_path": str(cache_path),
            }

        command = build_subocr_runner_command() + [
            "--video",
            str(video_path),
            "--subocr-dir",
            str(subocr_dir),
            "--mode",
            "pipeline",
            "--fps",
            str(int(ocr_fps)),
            "--min-subtitle-ms",
            str(int(min_subtitle_ms)),
            "--target-language",
            str(target_language or "auto"),
            "--backend",
            "auto",
        ]
        ffprobe = get_ffprobe_path()
        if ffprobe:
            command.extend(["--ffprobe-path", str(ffprobe)])
        append_subocr_acceleration_args(command)
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=get_background_process_creationflags(),
            env=build_background_process_env(thread_budget=4),
        )
        self.register_child_process(process, "视频文案中文字幕OCR")
        subtitles = []
        done_seen = False
        error_message = ""
        try:
            if process.stdout:
                for raw in process.stdout:
                    if task_id != self.video_copywriting_task_id:
                        self.terminate_process_quietly(process)
                        raise RuntimeError("全感知识别任务已取消。")
                    try:
                        payload = json.loads(str(raw or "").strip())
                    except json.JSONDecodeError:
                        continue
                    event = payload.get("event")
                    if event == "diagnostic":
                        self.append_backend_log(format_subocr_acceleration_diagnostic(payload))
                    elif event == "progress":
                        percent = max(0.0, min(float(payload.get("percent", 0.0) or 0.0), 1.0))
                        speed = float(payload.get("speed_up", 0.0) or 0.0)
                        detail = f"中文字幕 OCR {int(percent * 100)}%"
                        if speed > 0:
                            detail += f" | {speed:.1f}x"
                        detail += f" | 已识别 {len(subtitles)} 行"
                        self.append_video_copywriting_backend_progress(
                            "对白文字校对",
                            0.22 + percent * 0.12,
                            detail,
                            task_id=task_id,
                        )
                    elif event == "subtitle":
                        item = payload.get("subtitle") if isinstance(payload.get("subtitle"), dict) else {}
                        texts = [str(text or "").strip() for text in item.get("texts") or []]
                        text = " ".join(part for part in texts if part).strip()
                        if text:
                            subtitles.append(
                                {
                                    "start": max(float(item.get("start_us", 0) or 0) / 1000000.0, 0.0),
                                    "end": max(float(item.get("end_us", 0) or 0) / 1000000.0, 0.0),
                                    "text": text,
                                    "source": "ocr_subtitle",
                                }
                            )
                    elif event == "done":
                        done_seen = True
                    elif event == "error":
                        error_message = str(payload.get("message") or "OCR 识别失败")
            return_code = process.wait()
            subtitles = self.dedupe_video_copywriting_subtitles(subtitles)
            # Some Wangyan builds report EOF as exit code 1 after emitting a
            # complete done event. The explicit done marker is authoritative.
            if error_message:
                raise RuntimeError(error_message)
            if not done_seen and return_code != 0:
                raise RuntimeError(f"OCR 原生进程异常退出（错误码 {return_code}）")
            if not subtitles:
                raise RuntimeError("OCR 完成但没有识别到中文字幕")
            cache_path = self.save_video_copywriting_ocr_cache(
                video_path,
                duration,
                subocr_dir,
                ocr_fps,
                min_subtitle_ms,
                target_language,
                subtitles,
            )
            return subtitles, {
                "enabled": True,
                "status": f"中文字幕 OCR 完成，共 {len(subtitles)} 行",
                "cache_path": str(cache_path or ""),
                "eof_exit_accepted": bool(done_seen and return_code != 0),
            }
        finally:
            if process.poll() is None:
                self.terminate_process_quietly(process)
            self.unregister_child_process(process)
