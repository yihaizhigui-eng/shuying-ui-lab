# -*- coding: utf-8 -*-
"""Embedded video downloader engine helpers."""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from shuying_app.config.paths import base_dir, iter_existing_runtime_dirs


MEDIA_SUFFIXES = {".mp4", ".mkv", ".mov", ".m4v", ".webm", ".flv", ".ts"}
TEMP_SUFFIXES = {".part", ".ytdl", ".temp", ".tmp", ".download"}
ANSI_PATTERN = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def _candidate_downloader_dirs():
    seen = set()
    candidates = list(iter_existing_runtime_dirs("extra_resources", "downloaders"))
    candidates.extend(
        [
            base_dir() / "extra_resources" / "downloaders",
            base_dir() / "resources" / "extra_resources" / "downloaders",
            base_dir().parent / "resources" / "extra_resources" / "downloaders",
        ]
    )
    for path in candidates:
        if not path:
            continue
        try:
            resolved = Path(path).resolve()
        except OSError:
            resolved = Path(path)
        key = str(resolved).casefold() if os.name == "nt" else str(resolved)
        if key in seen:
            continue
        seen.add(key)
        yield resolved


def find_embedded_downloader(name: str) -> Path | None:
    executable_names = {
        "lux": ("lux.exe", "lux"),
        "n_m3u8dl_re": ("N_m3u8DL-RE.exe", "N_m3u8DL-RE"),
    }.get(str(name or "").strip().lower(), ())
    if not executable_names:
        return None
    for root in _candidate_downloader_dirs():
        for executable_name in executable_names:
            candidates = [
                root / executable_name,
                root / "lux" / executable_name,
                root / "N_m3u8DL-RE" / executable_name,
            ]
            for candidate in candidates:
                if candidate.exists() and candidate.is_file():
                    return candidate.resolve()
    return None


def clean_engine_output(text: str, limit: int = 1200) -> str:
    text = ANSI_PATTERN.sub("", str(text or ""))
    lines = []
    stack_markers = (
        "github.com/",
        "/home/runner/",
        "/opt/hostedtoolcache/",
        "runtime.",
        "main.main",
        "runtime.goexit",
    )
    for raw_line in text.replace("\r", "\n").split("\n"):
        line = raw_line.strip()
        if line and not any(marker in line for marker in stack_markers):
            lines.append(line)
    priority_markers = (
        "error",
        "failed",
        "unexpected",
        "unsupported",
        "cookie",
        "forbidden",
        "denied",
        "timeout",
        "json",
        "登录",
        "验证",
        "权限",
        "失败",
        "错误",
    )
    selected = []
    for line in lines:
        lower = line.lower()
        if any(marker in lower for marker in priority_markers):
            selected.append(line)
    selected.extend(lines[-6:])
    deduped = []
    seen = set()
    for line in selected:
        key = line.casefold()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(line)
    joined = " | ".join(deduped)
    return joined[-limit:]


def sanitize_download_stem(value: str, prefix: str = "video") -> str:
    value = str(value or "").strip()
    value = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "_", value)
    value = re.sub(r"\s+", " ", value).strip(" .")
    if not value:
        value = f"{prefix}_{int(time.time())}"
    return value[:80]


def build_engine_save_stem(engine: str, index: int, total: int) -> str:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    suffix = f"{index:02d}_of_{total:02d}" if total > 1 else "01"
    return sanitize_download_stem(f"shuying_{engine}_{timestamp}_{suffix}", prefix=f"shuying_{engine}")


def is_stream_manifest_url(url: str) -> bool:
    parsed = urlparse(str(url or ""))
    path = parsed.path.lower()
    text = str(url or "").lower()
    return (
        path.endswith(".m3u8")
        or path.endswith(".mpd")
        or ".m3u8" in text
        or ".mpd" in text
        or "/manifest" in path
        or "manifest(format=" in text
    )


def find_recent_media_file(output_dir: Path, started_at: float, name_prefix: str = "") -> str:
    output_dir = Path(output_dir)
    recent_files: list[Path] = []
    name_prefix = str(name_prefix or "").casefold()

    def consider_file(path: Path):
        if not path.is_file():
            return
        suffix = path.suffix.lower()
        if suffix in TEMP_SUFFIXES:
            return
        if suffix not in MEDIA_SUFFIXES and suffix not in {".mp3", ".aac", ".m4a"}:
            return
        if name_prefix and not path.stem.casefold().startswith(name_prefix):
            return
        try:
            if path.stat().st_mtime >= started_at - 2:
                recent_files.append(path)
        except OSError:
            return

    try:
        children = list(output_dir.iterdir())
    except OSError:
        return ""

    for path in children:
        if path.is_file():
            consider_file(path)
            continue
        try:
            if not path.is_dir() or path.stat().st_mtime < started_at - 2:
                continue
            nested = list(path.iterdir())
        except OSError:
            continue
        for child in nested:
            consider_file(child)

    if not recent_files and name_prefix:
        for pattern in (f"{name_prefix}*", f"{name_prefix.replace('_', ' ')}*"):
            try:
                for path in output_dir.glob(pattern):
                    consider_file(path)
            except OSError:
                continue
    if not recent_files:
        return ""
    recent_files.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    return str(recent_files[0].resolve())


def run_engine_command(command: list[str], timeout: int, ffmpeg: str | Path | None = None) -> tuple[bool, str]:
    env = os.environ.copy()
    if ffmpeg:
        ffmpeg_dir = str(Path(ffmpeg).resolve().parent)
        env["PATH"] = ffmpeg_dir + os.pathsep + env.get("PATH", "")
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=creationflags,
            env=env,
        )
    except subprocess.TimeoutExpired as error:
        output = clean_engine_output(getattr(error, "output", "") or "")
        return False, f"download timeout | {output}" if output else "download timeout"
    except OSError as error:
        return False, str(error)
    output = clean_engine_output(completed.stdout or "")
    if completed.returncode == 0:
        return True, output
    return False, output or f"process exited with code {completed.returncode}"
