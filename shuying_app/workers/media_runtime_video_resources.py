# -*- coding: utf-8 -*-
"""Video copywriting resource planning helpers."""

from __future__ import annotations

import os

from shuying_app.app.runtime_state import VIDEO_HWACCEL_DIRS
from shuying_app.workers import resource_planner as modular_resource_planner

def get_video_copywriting_acceleration_label():
    plugin_names = []
    for hwaccel_dir in VIDEO_HWACCEL_DIRS:
        if (hwaccel_dir / "PyNvVideoCodec").exists():
            plugin_names.append("PyNvVideoCodec/NVDEC")
        if (hwaccel_dir / "decord").exists():
            plugin_names.append("Decord CPU/内存批量")
    plugin_names = list(dict.fromkeys(plugin_names))
    plugin_text = " + ".join(plugin_names) if plugin_names else "内置视频插件未启用"
    try:
        import onnxruntime as ort

        providers = list(ort.get_available_providers() or [])
    except Exception:
        providers = []
    if "DmlExecutionProvider" in providers:
        inference_text = "DirectML/D3D12 推理"
    elif "CUDAExecutionProvider" in providers:
        inference_text = "CUDA 推理"
    elif "CPUExecutionProvider" in providers:
        inference_text = "CPU 推理"
    else:
        inference_text = "ONNXRuntime 自动推理"
    return f"{plugin_text}；TransNetV2 {inference_text}；必要时使用 OpenCV 兼容解码"


def get_video_copywriting_plugin_resource_plan(total_frames=0):
    env_batch = os.environ.get("SHUYING_VIDEO_HWACCEL_BATCH_SIZE", "").strip()
    env_threads = os.environ.get("SHUYING_VIDEO_HWACCEL_THREADS", "").strip()
    cpu_count = os.cpu_count() or 4
    memory_info = get_system_memory_info()
    total_memory_gb = memory_info.get("total_gb")
    available_memory_gb = memory_info.get("available_gb")
    memory_load_percent = memory_info.get("load_percent")

    if cpu_count >= 24:
        batch_size = 1800
        decord_threads = 12
    elif cpu_count >= 16:
        batch_size = 1400
        decord_threads = 10
    elif cpu_count >= 10:
        batch_size = 1100
        decord_threads = 8
    elif cpu_count >= 6:
        batch_size = 850
        decord_threads = 6
    else:
        batch_size = 600
        decord_threads = 4

    if total_memory_gb is not None:
        if total_memory_gb >= 48:
            batch_size += 600
        elif total_memory_gb >= 32:
            batch_size += 350
        elif total_memory_gb < 8:
            batch_size -= 350
        elif total_memory_gb < 12:
            batch_size -= 250

    pressure_penalty = 0
    if available_memory_gb is not None:
        if available_memory_gb < 2.5:
            pressure_penalty = max(pressure_penalty, 3)
        elif available_memory_gb < 4:
            pressure_penalty = max(pressure_penalty, 2)
        elif available_memory_gb < 7:
            pressure_penalty = max(pressure_penalty, 1)
    if memory_load_percent is not None:
        if memory_load_percent >= 92:
            pressure_penalty = max(pressure_penalty, 3)
        elif memory_load_percent >= 84:
            pressure_penalty = max(pressure_penalty, 2)
        elif memory_load_percent >= 76:
            pressure_penalty = max(pressure_penalty, 1)
    if pressure_penalty:
        batch_size -= 180 * pressure_penalty
        decord_threads -= pressure_penalty

    try:
        if env_batch:
            batch_size = int(env_batch)
    except (TypeError, ValueError):
        pass
    try:
        if env_threads:
            decord_threads = int(env_threads)
    except (TypeError, ValueError):
        pass

    batch_size = max(300, min(int(batch_size), 2400))
    decord_threads = max(2, min(int(decord_threads), 12))
    if total_frames:
        batch_size = min(batch_size, max(int(total_frames), 1))
    pressure_text = "正常"
    if pressure_penalty >= 3:
        pressure_text = "很高"
    elif pressure_penalty == 2:
        pressure_text = "偏高"
    elif pressure_penalty == 1:
        pressure_text = "轻微"
    return {
        "batch_size": batch_size,
        "decord_threads": decord_threads,
        "cpu_count": cpu_count,
        "memory_info": memory_info,
        "pressure_text": pressure_text,
    }


def get_system_memory_info():
    return modular_resource_planner.get_system_memory_info()


def get_system_memory_gb():
    return modular_resource_planner.get_system_memory_gb()


def get_video_frame_extract_workers(limit=6):
    return modular_resource_planner.get_video_frame_extract_workers(limit)


def get_video_frame_batch_extract_size(default=16):
    return modular_resource_planner.get_video_frame_batch_extract_size(default)


def get_video_copywriting_ai_fallback_workers(total_items=1, limit=4):
    return modular_resource_planner.get_video_copywriting_ai_fallback_workers(total_items, limit)


def get_video_copywriting_bucket_upload_workers(total_items=1, limit=12):
    return modular_resource_planner.get_video_copywriting_bucket_upload_workers(total_items, limit)


def get_video_clip_prepare_workers(total_clips=1, limit=6):
    return modular_resource_planner.get_video_clip_prepare_workers(total_clips, limit)
