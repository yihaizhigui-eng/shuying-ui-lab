# -*- coding: utf-8 -*-
"""Video copywriting hardware profile diagnostics facade."""

from __future__ import annotations

import os
import subprocess

from shuying_app.services.process_manager import (
    build_background_process_env,
    get_background_process_creationflags,
)
from shuying_app.features.video_copywriting import runtime_hardware_config as _config
from shuying_app.features.video_copywriting.runtime_hardware_config import (
    configure_runtime_hardware_dependencies,
    get_ffmpeg_path,
    get_ffprobe_path,
    get_funasr_model_path,
    get_video_clip_prepare_workers,
    get_video_copywriting_plugin_resource_plan,
    iter_ffmpeg_video_input_commands,
)
from shuying_app.features.video_copywriting.runtime_hardware_probe import VideoCopywritingRuntimeHardwareProbeMixin


def _dep(name):
    return _config.dep(name)


def __getattr__(name):
    if name in {
        "LOCAL_SENSING_VERSION",
        "RUNTIME_DIR",
        "SEMANTIC_VISION_VERSION",
        "SPEAKER_TRACK_VERSION",
        "VENDOR_DIR",
        "VIDEO_COPYWRITING_AI_BATCH_CACHE_VERSION",
        "VIDEO_COPYWRITING_AI_CLIP_CACHE_VERSION",
        "VIDEO_COPYWRITING_PROJECT_EVIDENCE_VERSION",
        "VIDEO_COPYWRITING_QUALITY_ENGINE_VERSION",
        "VIDEO_COPYWRITING_QUALITY_SELF_TEST_CACHE_VERSION",
        "VIDEO_COPYWRITING_RECOGNITION_EVIDENCE_MODE",
        "VIDEO_COPYWRITING_SCENE_CACHE_VERSION",
        "VIDEO_HWACCEL_DIRS",
    }:
        return getattr(_config, name)
    raise AttributeError(name)


class VideoCopywritingRuntimeHardwareMixin(VideoCopywritingRuntimeHardwareProbeMixin):
    def get_video_copywriting_hardware_status_lines(self):
        lines = []
        profile = self.probe_video_copywriting_hardware_profile()
        summary = profile.get("summary") or {}
        if summary:
            lines.append(
                "99%全感知硬件档案："
                f"GPU={summary.get('gpu') or '未检测到独显'}，"
                f"推理={summary.get('inference') or 'CPU/兼容'}，"
                f"ASR={summary.get('asr') or '自动'}，"
                f"依赖={summary.get('dependencies') or '检测中'}"
            )
        gpu_profile = profile.get("gpu") or {}
        gpu_names = gpu_profile.get("names") or []
        vendors = gpu_profile.get("vendors") or []
        if gpu_names or vendors:
            vendor_text = "/".join(str(item).upper() for item in vendors) or "UNKNOWN"
            name_text = " / ".join(str(item) for item in gpu_names[:2]) or str(gpu_profile.get("name") or "")
            lines.append(f"显卡自检：厂商={vendor_text}，设备={name_text or '未读取到名称'}，ASR路线={summary.get('asr') or '自动'}")
        plugin_names = []
        for hwaccel_dir in _config.VIDEO_HWACCEL_DIRS:
            if (hwaccel_dir / "PyNvVideoCodec").exists():
                plugin_names.append("PyNvVideoCodec/NVDEC")
            if (hwaccel_dir / "decord").exists():
                plugin_names.append("Decord CPU/内存批量")
        if plugin_names:
            lines.append(f"视频解码插件：{' + '.join(dict.fromkeys(plugin_names))}")
        else:
            lines.append("视频解码插件：未检测到独立硬件插件，将使用兼容通道")
        try:
            import onnxruntime as ort

            providers = list(ort.get_available_providers() or [])
            if providers:
                lines.append(f"TransNetV2 推理引擎：{', '.join(providers)}")
        except Exception:
            lines.append("TransNetV2 推理引擎：待运行时探测")
        resource_plan = get_video_copywriting_plugin_resource_plan()
        memory_info = resource_plan.get("memory_info") or {}
        memory_parts = []
        total_gb = memory_info.get("total_gb")
        available_gb = memory_info.get("available_gb")
        load_percent = memory_info.get("load_percent")
        if total_gb is not None:
            memory_parts.append(f"总内存 {float(total_gb):.1f}GB")
        if available_gb is not None:
            memory_parts.append(f"可用 {float(available_gb):.1f}GB")
        if load_percent is not None:
            memory_parts.append(f"压力 {int(load_percent)}%")
        plan_text = f"批量 {resource_plan['batch_size']} 帧，Decord {resource_plan['decord_threads']} 线程，内存压力 {resource_plan['pressure_text']}"
        if memory_parts:
            plan_text = f"{plan_text}（{'; '.join(memory_parts)}）"
        lines.append(f"视频插件资源档：CPU {resource_plan['cpu_count']} 核，{plan_text}")
        try:
            creationflags = get_background_process_creationflags()
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,memory.used,memory.free",
                    "--format=csv,noheader,nounits",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
                env=build_background_process_env(thread_budget=1),
                timeout=4,
            )
            if result.returncode == 0:
                first = (result.stdout or "").splitlines()[0].strip()
                parts = [part.strip() for part in first.split(",")]
                if len(parts) >= 4:
                    lines.extend(
                        [
                            f"您的显卡是：{parts[0]}",
                            f"显卡总显存：{parts[1]} MB",
                            f"已使用显存：{parts[2]} MB",
                            f"剩余显存：{parts[3]} MB",
                        ]
                    )
        except Exception:
            pass
        lines.append("全感知视频桶模式：本地小视频 + txt，配置桶后优先远程视频URL")
        if os.environ.get("SHUYING_DISABLE_PARALLEL_CLIP_PREPARE", "").strip().lower() in {"1", "true", "yes", "on"}:
            lines.append("全感知证据准备：单片段顺序模式")
        else:
            lines.append(f"全感知证据准备：多片段并发，最多 {get_video_clip_prepare_workers(99)} 路")
        lines.append("全感知证据缓存：开启，同素材重跑复用视频桶和识别结果")
        lines.append("字幕识别驱动：自动")
        return lines


__all__ = [
    "VideoCopywritingRuntimeHardwareMixin",
    "configure_runtime_hardware_dependencies",
    "_dep",
    "get_ffmpeg_path",
    "get_ffprobe_path",
    "get_funasr_model_path",
    "get_video_clip_prepare_workers",
    "get_video_copywriting_plugin_resource_plan",
    "iter_ffmpeg_video_input_commands",
]
