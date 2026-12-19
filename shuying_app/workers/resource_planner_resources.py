# -*- coding: utf-8 -*-
"""Runtime CPU, memory, and worker-count planning."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path


def _env_positive_int(name, upper_bound=32):
    env_value = os.environ.get(name, "").strip()
    if env_value:
        try:
            value = int(env_value)
            if value > 0:
                return max(1, min(value, upper_bound))
        except ValueError:
            pass
    return None


def get_ffmpeg_worker_threads(limit=8):
    value = _env_positive_int("SHUYING_FFMPEG_THREADS")
    if value is not None:
        return value
    cpu_count = os.cpu_count() or 4
    if cpu_count <= 2:
        return max(1, cpu_count)
    reserve = 2 if cpu_count >= 8 else 1
    return max(1, min(cpu_count - reserve, limit, 4))


def get_whisper_worker_threads(limit=8):
    value = _env_positive_int("SHUYING_WHISPER_THREADS")
    if value is not None:
        return value
    cpu_count = os.cpu_count() or 4
    if cpu_count <= 2:
        return max(1, cpu_count)
    if cpu_count >= 16:
        base = 8
    elif cpu_count >= 12:
        base = 6
    elif cpu_count >= 8:
        base = 5
    elif cpu_count >= 4:
        base = 3
    else:
        base = max(1, cpu_count - 1)
    pressure = _resource_pressure_penalty(get_system_memory_info())
    if pressure:
        base = max(2 if cpu_count >= 6 else 1, base - pressure)
    return max(1, min(base, int(limit or 8)))


def get_system_memory_info():
    info = {"total_gb": None, "available_gb": None, "load_percent": None}
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                info["total_gb"] = status.ullTotalPhys / (1024 ** 3)
                info["available_gb"] = status.ullAvailPhys / (1024 ** 3)
                info["load_percent"] = int(status.dwMemoryLoad)
                return info
        if hasattr(os, "sysconf"):
            pages = os.sysconf("SC_PHYS_PAGES")
            page_size = os.sysconf("SC_PAGE_SIZE")
            info["total_gb"] = (pages * page_size) / (1024 ** 3)
            meminfo_path = Path("/proc/meminfo")
            if meminfo_path.exists():
                for line in meminfo_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    if line.startswith("MemAvailable:"):
                        parts = line.split()
                        if len(parts) >= 2:
                            info["available_gb"] = int(parts[1]) / (1024 ** 2)
                        break
    except Exception:
        return {"total_gb": None, "available_gb": None, "load_percent": None}
    return info


def get_system_memory_gb():
    return get_system_memory_info().get("total_gb")


def _resource_pressure_penalty(memory_info):
    available_memory_gb = memory_info.get("available_gb")
    memory_load_percent = memory_info.get("load_percent")
    penalty = 0
    if available_memory_gb is not None:
        if available_memory_gb < 2.5:
            penalty = max(penalty, 3)
        elif available_memory_gb < 4:
            penalty = max(penalty, 2)
        elif available_memory_gb < 7:
            penalty = max(penalty, 1)
    if memory_load_percent is not None:
        if memory_load_percent >= 92:
            penalty = max(penalty, 3)
        elif memory_load_percent >= 84:
            penalty = max(penalty, 2)
        elif memory_load_percent >= 76:
            penalty = max(penalty, 1)
    return penalty


def get_video_frame_extract_workers(limit=6):
    value = _env_positive_int("SHUYING_FRAME_EXTRACT_WORKERS", 12)
    if value is not None:
        return value
    cpu_count = os.cpu_count() or 4
    memory_info = get_system_memory_info()
    memory_gb = memory_info.get("total_gb")

    cpu_workers = 1
    if cpu_count >= 16:
        cpu_workers = 5
    elif cpu_count >= 12:
        cpu_workers = 4
    elif cpu_count >= 8:
        cpu_workers = 3
    elif cpu_count >= 6:
        cpu_workers = 3
    elif cpu_count >= 4:
        cpu_workers = 2

    memory_workers = 4
    if memory_gb is not None:
        if memory_gb >= 24:
            memory_workers = 6
        elif memory_gb >= 16:
            memory_workers = 5
        elif memory_gb >= 10:
            memory_workers = 4
        elif memory_gb >= 6:
            memory_workers = 3
        else:
            memory_workers = 2

    base_workers = max(1, min(cpu_workers, memory_workers, limit, max(cpu_count - 2, 1)))
    floor_workers = 1 if base_workers <= 2 else 2
    return max(floor_workers, base_workers - _resource_pressure_penalty(memory_info))


def get_video_frame_batch_extract_size(default=16):
    value = _env_positive_int("SHUYING_BATCH_FRAME_EXTRACT_SIZE", 32)
    if value is not None:
        return max(4, value)
    return max(4, min(int(default or 16), 32))


def get_video_copywriting_ai_fallback_workers(total_items=1, limit=4):
    try:
        total_items = max(int(total_items or 1), 1)
    except (TypeError, ValueError):
        total_items = 1
    try:
        limit = max(int(limit or 4), 1)
    except (TypeError, ValueError):
        limit = 4
    value = _env_positive_int("SHUYING_AI_FALLBACK_WORKERS", limit)
    if value is not None:
        return max(1, min(value, limit, total_items))
    if total_items >= 3:
        return min(3, total_items, limit)
    return 1


def get_video_copywriting_bucket_upload_workers(total_items=1, limit=12):
    try:
        total_items = max(int(total_items or 1), 1)
    except (TypeError, ValueError):
        total_items = 1
    try:
        limit = max(int(limit or 12), 1)
    except (TypeError, ValueError):
        limit = 12
    value = _env_positive_int("SHUYING_BUCKET_UPLOAD_WORKERS", 24)
    if value is not None:
        return max(1, min(value, 24, total_items))
    cpu_count = os.cpu_count() or 4
    if cpu_count >= 16:
        workers = 12
    elif cpu_count >= 10:
        workers = 10
    elif cpu_count >= 6:
        workers = 8
    else:
        workers = 5
    workers -= {0: 0, 1: 1, 2: 3, 3: 5}.get(_resource_pressure_penalty(get_system_memory_info()), 0)
    return max(2 if total_items >= 4 else 1, min(workers, limit, total_items))


def get_video_clip_prepare_workers(total_clips=1, limit=6):
    try:
        total_clips = max(int(total_clips or 1), 1)
    except (TypeError, ValueError):
        total_clips = 1
    value = _env_positive_int("SHUYING_CLIP_PREPARE_WORKERS", 8)
    if value is not None:
        return max(1, min(value, 8, total_clips))
    cpu_count = os.cpu_count() or 4
    if cpu_count >= 16:
        base = 5
    elif cpu_count >= 12:
        base = 4
    elif cpu_count >= 8:
        base = 3
    elif cpu_count >= 6:
        base = 3
    else:
        base = 1
    memory_info = get_system_memory_info()
    available_memory_gb = memory_info.get("available_gb")
    memory_load_percent = memory_info.get("load_percent")
    if available_memory_gb is not None and available_memory_gb < 4:
        base = min(base, 1)
    elif available_memory_gb is not None and available_memory_gb < 7:
        base = min(base, 3)
    if memory_load_percent is not None and memory_load_percent >= 84:
        base = min(base, 1)
    elif memory_load_percent is not None and memory_load_percent >= 76:
        base = min(base, 3)
    return max(1, min(base, int(limit or 4), max(cpu_count - 2, 1), total_clips))
