# -*- coding: utf-8 -*-
"""FFmpeg execution helpers for video transcode."""

from __future__ import annotations

import re
import subprocess
import threading
from pathlib import Path

from .runtime_config import creation_flags, get_ffmpeg_path
from .runtime_probe import build_output_path, summarize_process_error


def build_stream_copy_args(input_path, output_path):
    return [
        "-hide_banner",
        "-y",
        "-i",
        str(input_path),
        "-map",
        "0:v:0?",
        "-map",
        "0:a?",
        "-sn",
        "-dn",
        "-c:v",
        "copy",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        str(output_path),
    ]


def build_reencode_args(input_path, output_path):
    return [
        "-hide_banner",
        "-y",
        "-i",
        str(input_path),
        "-map",
        "0:v:0?",
        "-map",
        "0:a?",
        "-sn",
        "-dn",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(output_path),
    ]


def run_ffmpeg_with_progress(
    args,
    duration_seconds=0,
    progress_callback=None,
    should_cancel=None,
    process_started=None,
    process_finished=None,
):
    ffmpeg = get_ffmpeg_path()
    if not ffmpeg or not Path(ffmpeg).exists():
        raise RuntimeError("未找到内嵌 FFmpeg，无法转码。")
    full_command = [str(ffmpeg), "-progress", "pipe:1", "-nostats", *args]
    process = subprocess.Popen(
        full_command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creation_flags(),
    )
    if process_started:
        process_started(process)

    stderr_lines = []

    def read_stderr():
        if process.stderr is None:
            return
        for line in process.stderr:
            if line:
                stderr_lines.append(line.rstrip())

    stderr_thread = threading.Thread(target=read_stderr, daemon=True)
    stderr_thread.start()
    cancelled = False
    try:
        if process.stdout is not None:
            for raw_line in process.stdout:
                if should_cancel and should_cancel():
                    cancelled = True
                    try:
                        process.terminate()
                    except OSError:
                        pass
                    break
                line = raw_line.strip()
                match = re.match(r"out_time_(?:ms|us)=(\d+)", line)
                if match and duration_seconds:
                    current_seconds = int(match.group(1)) / 1_000_000
                    progress = max(0, min(99, round(current_seconds / max(duration_seconds, 0.001) * 100)))
                    if progress_callback:
                        progress_callback(progress)
                elif line == "progress=end" and progress_callback:
                    progress_callback(99)
        return_code = process.wait()
        stderr_thread.join(timeout=0.4)
        if cancelled or (should_cancel and should_cancel()):
            raise RuntimeError("用户已停止转码。")
        if return_code != 0:
            raise RuntimeError("\n".join(stderr_lines[-24:]) or f"FFmpeg 退出码：{return_code}")
        if progress_callback:
            progress_callback(100)
    finally:
        if process_finished:
            process_finished(process)


def convert_to_mp4(
    input_path,
    output_dir=None,
    duration_seconds=0,
    progress_callback=None,
    should_cancel=None,
    process_started=None,
    process_finished=None,
):
    source = Path(input_path)
    output_path = build_output_path(source, output_dir=output_dir)
    first_error = None
    try:
        run_ffmpeg_with_progress(
            build_stream_copy_args(source, output_path),
            duration_seconds=duration_seconds,
            progress_callback=progress_callback,
            should_cancel=should_cancel,
            process_started=process_started,
            process_finished=process_finished,
        )
        return {"output_path": str(output_path), "method": "无损封装"}
    except RuntimeError as error:
        first_error = error
        if should_cancel and should_cancel():
            raise
        try:
            if output_path.exists():
                output_path.unlink()
        except OSError:
            pass

    run_ffmpeg_with_progress(
        build_reencode_args(source, output_path),
        duration_seconds=duration_seconds,
        progress_callback=progress_callback,
        should_cancel=should_cancel,
        process_started=process_started,
        process_finished=process_finished,
    )
    return {
        "output_path": str(output_path),
        "method": "兼容转码",
        "fallback_reason": summarize_process_error(first_error),
    }
