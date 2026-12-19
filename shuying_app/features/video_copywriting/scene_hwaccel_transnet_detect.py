# -*- coding: utf-8 -*-
"""TransNetV2 scene detection execution."""

from __future__ import annotations

import os
import time
from pathlib import Path


class VideoCopywritingSceneHwaccelTransnetDetectMixin:
    def detect_video_copywriting_scenes_with_transnetv2(self, video_path, duration, task_id):
        if os.environ.get("SHUYING_DISABLE_TRANSNETV2_SCENE", "").strip().lower() in {"1", "true", "yes", "on"}:
            return [], "TransNetV2 已关闭"
        model_path = self.get_video_copywriting_transnetv2_model_path()
        if model_path is None:
            raise RuntimeError("未找到内置 TransNetV2 ONNX 模型")
        try:
            from scenedetect import SceneManager
            from scenedetect.detectors.transnet_v2 import TransnetV2Detector
        except Exception as error:
            raise RuntimeError(f"客户包未正确内嵌 TransNetV2 检测器：{error}") from error
        try:
            import onnxruntime as ort
        except Exception as error:
            raise RuntimeError(f"客户包未正确内嵌 onnxruntime：{error}") from error

        provider_attempts = []
        available_providers = []
        try:
            available_providers = list(ort.get_available_providers())
            available = set(available_providers)
            for provider in ("DmlExecutionProvider", "CUDAExecutionProvider", "CPUExecutionProvider"):
                if provider in available:
                    provider_attempts.append([provider])
        except Exception:
            provider_attempts = []
        if not provider_attempts:
            provider_attempts = [None]

        def format_provider_label(provider_names):
            if not provider_names:
                return "auto"
            first_provider = provider_names[0] if isinstance(provider_names, (list, tuple)) else str(provider_names)
            if first_provider == "DmlExecutionProvider":
                return "DirectML/D3D12 显卡加速"
            if first_provider == "CUDAExecutionProvider":
                return "CUDA 显卡加速"
            if first_provider == "CPUExecutionProvider":
                return "CPU 推理"
            return str(first_provider)

        provider_label = format_provider_label(provider_attempts[0])
        ort_module_path = str(getattr(ort, "__file__", "") or "")
        duration = max(float(duration or 0.0), 0.0)
        media_info = getattr(self, "video_copywriting_media_info", {}) or {}
        fps = float(media_info.get("fps", 0.0) or 0.0)
        min_scene_len = max(0.35, min(0.65, 12.0 / fps if fps > 0 else 0.45))
        self.append_backend_log(f"场景检测引擎：TransNetV2 ONNX 深度分镜 | 模型 {model_path.name}")
        self.append_backend_log(f"TransNetV2 ONNXRuntime 候选：{provider_label} | 可用 providers={available_providers or 'unknown'} | {Path(ort_module_path).parent if ort_module_path else 'unknown'}")
        self.append_video_copywriting_backend_progress(
            "本地模型分镜",
            0.064,
            f"启动 TransNetV2 模型化分镜 | 候选推理：{provider_label} | providers={provider_attempts[0] or 'auto'}",
            task_id=task_id,
            force=True,
            task_key="transnetv2-runtime",
        )
        self.after(
            0,
            lambda: self.set_video_copywriting_progress(
                0.064,
                "正在本地模型化分镜",
                hint="优先使用内置 TransNetV2 深度分镜，失败自动回退 PySceneDetect",
                cap=0.17,
                running=True,
            ),
        )
        scene_manager = SceneManager()
        detector = None
        providers = None
        provider_errors = []
        last_provider_index = len(provider_attempts) - 1
        for provider_index, candidate_providers in enumerate(provider_attempts):
            candidate_label = format_provider_label(candidate_providers)
            try:
                detector = TransnetV2Detector(
                    model_path=model_path,
                    onnx_providers=candidate_providers,
                    threshold=0.45,
                    min_scene_len=min_scene_len,
                )
                providers = candidate_providers
                break
            except Exception as error:
                provider_errors.append(f"{candidate_label}: {error}")
                if provider_index < last_provider_index:
                    self.append_backend_log(f"TransNetV2 ONNXRuntime：{candidate_label} 初始化失败，自动尝试下一个引擎：{error}")
        if detector is None:
            detail = "；".join(provider_errors) if provider_errors else "unknown"
            raise RuntimeError(f"TransNetV2 模型初始化失败：{detail}")
        actual_providers = providers
        try:
            predictor = getattr(detector, "predictor", None)
            session = getattr(predictor, "session", None)
            if session is not None:
                actual_providers = list(session.get_providers() or providers or [])
        except Exception:
            actual_providers = providers
        provider_label = format_provider_label(actual_providers or providers)
        self.append_backend_log(f"TransNetV2 ONNXRuntime：{provider_label} | 实际 providers={actual_providers or providers or 'auto'}")
        self.append_video_copywriting_backend_progress(
            "本地模型分镜",
            0.066,
            f"TransNetV2 推理引擎就绪 | {provider_label} | providers={actual_providers or providers or 'auto'}",
            task_id=task_id,
            force=True,
            task_key="transnetv2-runtime",
        )
        interface_text = self.patch_video_copywriting_transnetv2_detector_runtime(detector)
        if interface_text:
            self.append_backend_log(f"TransNetV2 模型接口兼容：{interface_text}")
            self.append_video_copywriting_backend_progress(
                "本地模型分镜",
                0.068,
                f"模型接口已兼容 | 推理：{provider_label} | {interface_text}",
                task_id=task_id,
                force=True,
                task_key="transnetv2-runtime",
            )
        predictor = getattr(detector, "predictor", None)
        session = getattr(predictor, "session", None)
        input_name = "input"
        input_type = ""
        output_name = None
        if session is not None:
            try:
                input_meta = list(session.get_inputs() or [])[0]
                output_meta = list(session.get_outputs() or [])
                input_name = str(getattr(input_meta, "name", "") or "input")
                input_type = str(getattr(input_meta, "type", "") or "")
                output_names = [str(getattr(item, "name", "") or "") for item in output_meta]
                output_names = [name for name in output_names if name]
                output_name = "output" if "output" in output_names else (output_names[0] if output_names else None)
            except Exception:
                input_name = "input"
                input_type = ""
                output_name = None
        long_video_plugin_limit = 1800.0
        try:
            long_video_plugin_limit = max(600.0, float(os.environ.get("SHUYING_TRANSNETV2_PLUGIN_LONG_VIDEO_LIMIT", "1800") or 1800.0))
        except (TypeError, ValueError):
            long_video_plugin_limit = 1800.0
        plugin_disabled = os.environ.get("SHUYING_DISABLE_VIDEO_HWACCEL_PLUGIN", "").strip().lower() in {"1", "true", "yes", "on"}
        long_video_plugin_enabled = os.environ.get("SHUYING_ENABLE_LONG_VIDEO_HWACCEL_PLUGIN", "").strip().lower() in {"1", "true", "yes", "on"}
        skip_long_video_plugin = duration >= long_video_plugin_limit and not long_video_plugin_enabled
        if session is not None and skip_long_video_plugin:
            self.append_backend_log(
                f"TransNetV2 视频插件已按长片策略跳过：时长 {duration:.1f}s >= {long_video_plugin_limit:.0f}s，改用流式分镜以降低卡顿和内存占用。"
            )
            self.append_video_copywriting_backend_progress(
                "本地模型分镜",
                0.069,
                "长片已跳过批量视频插件，正在切换流式 TransNetV2 分镜",
                task_id=task_id,
                force=True,
                task_key="transnetv2-runtime",
            )
        if session is not None and not plugin_disabled and not skip_long_video_plugin:
            plugin_errors = []
            for plugin_name, plugin_runner in (
                ("PyNvVideoCodec/NVDEC", self.try_detect_video_copywriting_scenes_with_pynvcodec),
                ("Decord CPU/内存批量", self.try_detect_video_copywriting_scenes_with_decord),
            ):
                try:
                    scenes, source = plugin_runner(video_path, duration, task_id, session, input_name, output_name, input_type, fps)
                    scenes = self.normalize_video_copywriting_scenes(scenes, duration)
                    if scenes:
                        self.append_video_copywriting_backend_progress(
                            "本地模型分镜",
                            0.17,
                            f"{plugin_name} 分镜完成 | 镜头片段 {len(scenes)}",
                            task_id=task_id,
                            force=True,
                            task_key="transnetv2-runtime",
                        )
                        return scenes, source
                    plugin_errors.append(f"{plugin_name}: 未检测到有效切点")
                except Exception as error:
                    plugin_errors.append(f"{plugin_name}: {str(error)[:140]}")
                    self.append_backend_log(f"TransNetV2 视频插件不可用，继续尝试其他通道：{plugin_name} | {str(error)[:180]}", level="ERROR")
            if plugin_errors:
                self.append_backend_log("TransNetV2 视频插件回退原因：" + "；".join(plugin_errors[:3]))
        scene_manager.add_detector(detector)
        video = None
        raw_capture = None
        start_monotonic = time.monotonic()
        detected = {"last_emit": 0.0, "count": 0, "last_scan_seconds": 0.0, "frame_count": 0}

        def emit_transnetv2_scan_progress(frame_timecode=None, force=False):
            if task_id != self.video_copywriting_task_id:
                return
            now = time.monotonic()
            if not force and now - detected["last_emit"] < 0.8:
                return
            try:
                current_seconds = max(float(getattr(frame_timecode, "seconds", 0.0)), 0.0)
            except Exception:
                current_seconds = 0.0
            if current_seconds <= 0:
                current_seconds = float(detected.get("last_scan_seconds", 0.0) or 0.0)
            if duration > 0:
                current_seconds = min(current_seconds, duration)
            detected["last_scan_seconds"] = max(float(detected.get("last_scan_seconds", 0.0) or 0.0), current_seconds)
            detected["last_emit"] = now
            scan_ratio = max(0.0, min(current_seconds / duration, 1.0)) if duration > 0 else 0.0
            ratio = 0.07 + 0.10 * scan_ratio
            self.append_video_copywriting_backend_progress(
                "本地模型分镜",
                ratio,
                f"TransNetV2 正在扫描 | 已扫描 {self.format_video_copywriting_time(current_seconds)}/{self.format_video_copywriting_time(duration)} | 已发现切点 {detected['count']}",
                task_id=task_id,
                force=force,
                task_key="transnetv2-runtime",
            )

        original_process_frame = detector.process_frame

        def process_frame_with_progress(timecode, frame_img):
            detected["frame_count"] += 1
            force_scan_emit = detected["frame_count"] == 1 or detected["frame_count"] % 100 == 0
            emit_transnetv2_scan_progress(timecode, force=force_scan_emit)
            cuts = original_process_frame(timecode, frame_img)
            emit_transnetv2_scan_progress(timecode, force=force_scan_emit)
            return cuts

        detector.process_frame = process_frame_with_progress

        def on_scene_detected(_frame, frame_timecode):
            if task_id != self.video_copywriting_task_id:
                try:
                    scene_manager.stop()
                except Exception:
                    pass
                return
            detected["count"] += 1
            emit_transnetv2_scan_progress(frame_timecode, force=True)

        try:
            video, decode_label, raw_capture = self.open_video_copywriting_scenedetect_stream(video_path, fps=fps)
            self.append_backend_log(f"TransNetV2 解码：{decode_label}")
            self.append_video_copywriting_backend_progress(
                "本地模型分镜",
                0.07,
                f"TransNetV2 解码就绪 | {decode_label}",
                task_id=task_id,
                force=True,
                task_key="transnetv2-runtime",
            )
            scene_manager.detect_scenes(video=video, show_progress=False, callback=on_scene_detected)
        except Exception as error:
            raise RuntimeError(f"TransNetV2 深度分镜失败：{error}") from error
        finally:
            try:
                if video is not None and hasattr(video, "release"):
                    video.release()
            except Exception:
                pass
            try:
                if raw_capture is not None:
                    raw_capture.release()
            except Exception:
                pass
        if task_id != self.video_copywriting_task_id:
            return [], "TransNetV2 深度分镜已取消"
        scenes = []
        for start_timecode, end_timecode in scene_manager.get_scene_list(start_in_scene=True):
            try:
                start = float(getattr(start_timecode, "seconds", 0.0))
                end = float(getattr(end_timecode, "seconds", 0.0))
            except Exception:
                continue
            if duration > 0:
                start = max(0.0, min(start, duration))
                end = max(0.0, min(end, duration))
            if end - start >= 0.18:
                scenes.append({"start_time": start, "end_time": end})
        elapsed = max(time.monotonic() - start_monotonic, 0.001)
        self.append_video_copywriting_backend_progress(
            "本地模型分镜",
            0.17,
            f"TransNetV2 深度分镜完成 | 镜头片段 {len(scenes)} | 耗时 {elapsed:.1f}s",
            task_id=task_id,
            force=True,
            task_key="transnetv2-runtime",
        )
        return scenes, "TransNetV2 ONNX 本地深度分镜"
