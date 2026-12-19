# -*- coding: utf-8 -*-
"""Parallel scene, subtitle, audio, and early payload evidence preparation."""

from __future__ import annotations

import concurrent.futures
import math
import os

from shuying_app.workers.resource_planner_resources import get_system_memory_info

from .full_recognition_config import redact_ai_secret


def should_stagger_video_copywriting_local_evidence():
    mode = os.environ.get("SHUYING_LOCAL_EVIDENCE_PIPELINE", "").strip().lower()
    if mode in {"parallel", "fast", "1"}:
        return False
    if mode in {"stagger", "smooth", "safe"}:
        return True
    cpu_count = os.cpu_count() or 4
    memory_info = get_system_memory_info()
    available_gb = memory_info.get("available_gb")
    load_percent = memory_info.get("load_percent")
    if cpu_count <= 12:
        return True
    if available_gb is not None and available_gb < 12:
        return True
    if load_percent is not None and load_percent >= 60:
        return True
    return False


class VideoCopywritingFullRecognitionEvidenceMixin:
    def is_video_copywriting_ocr_dialogue_complete(self, subtitles, duration):
        subtitles = list(subtitles or [])
        if not subtitles:
            return False
        duration = max(float(duration or 0.0), 0.0)
        minimum_lines = max(8, int(math.ceil(duration / 120.0))) if duration else 8
        if len(subtitles) < minimum_lines:
            return False
        latest_end = max(float((item or {}).get("end", 0.0) or 0.0) for item in subtitles)
        return duration <= 180.0 or latest_end >= duration * 0.55

    def build_video_copywriting_ocr_primary_audio_segments(self, subtitles, audio_segments):
        audio_segments = sorted(
            [item for item in (audio_segments or []) if isinstance(item, dict)],
            key=lambda item: (float(item.get("start", 0.0) or 0.0), float(item.get("end", 0.0) or 0.0)),
        )
        speaker_keys = (
            "speaker",
            "speaker_id",
            "speaker_label",
            "speaker_track_id",
            "voiceprint_id",
            "role",
        )
        output = []
        audio_index = 0
        for subtitle in sorted(
            [item for item in (subtitles or []) if isinstance(item, dict)],
            key=lambda item: (float(item.get("start", 0.0) or 0.0), float(item.get("end", 0.0) or 0.0)),
        ):
            start = max(float(subtitle.get("start", 0.0) or 0.0), 0.0)
            end = max(float(subtitle.get("end", start) or start), start)
            text = str(subtitle.get("text", "") or "").strip()
            if not text:
                continue
            while audio_index < len(audio_segments) and float(audio_segments[audio_index].get("end", 0.0) or 0.0) < start - 0.8:
                audio_index += 1
            best = None
            best_overlap = -1.0
            for candidate in audio_segments[audio_index : audio_index + 8]:
                candidate_start = float(candidate.get("start", 0.0) or 0.0)
                candidate_end = max(float(candidate.get("end", candidate_start) or candidate_start), candidate_start)
                if candidate_start > end + 0.8:
                    break
                overlap = max(0.0, min(end, candidate_end) - max(start, candidate_start))
                if overlap > best_overlap:
                    best = candidate
                    best_overlap = overlap
            item = {
                "start": start,
                "end": end,
                "text": text,
                "source": "ocr_subtitle",
                "asr_quality": 0.99,
                "quality_issues": [],
                "verbatim_allowed": True,
                "ocr_confirmed": True,
            }
            if best:
                for key in speaker_keys:
                    if best.get(key) not in (None, ""):
                        item[key] = best.get(key)
            output.append(item)
        return output

    def prepare_video_copywriting_full_recognition_evidence(
        self,
        video_path,
        duration,
        task_id,
        acceleration_label,
        selected_model="",
    ):
        def scene_job():
            self.append_video_copywriting_backend_progress("检测场景切换点", 0.06, "启动述影 modelApi scene-cut", task_id=task_id, force=True)
            return self.detect_video_copywriting_scenes(video_path, duration, task_id)

        def subtitle_job():
            self.append_video_copywriting_backend_progress(
                "对白文字校对",
                0.22,
                "正在读取同名字幕或启动本地中文字幕 OCR",
                task_id=task_id,
                force=True,
            )
            subtitles, sidecar_path = self.load_video_copywriting_sidecar_srt_segments(video_path)
            if subtitles:
                self.append_backend_log(f"中文字幕边车证据命中：{sidecar_path}，共 {len(subtitles)} 行")
                return subtitles
            subtitles, ocr_info = self.extract_video_copywriting_subtitles(
                video_path,
                duration,
                task_id,
            )
            self.append_backend_log(str((ocr_info or {}).get("status") or "中文字幕 OCR 已完成"))
            return subtitles

        def audio_job():
            self.after(0, lambda: self.set_video_copywriting_progress(0.36, "正在听取音频对白", hint="述影API正在提取对白", cap=0.39, running=True))
            self.append_video_copywriting_backend_progress("音频对白识别", 0.36, "述影 modelApi ASR 并发任务已启动", task_id=task_id, force=True)
            return self.extract_video_copywriting_audio_transcript(video_path, duration, task_id)

        def finish_scene_result(scenes, scene_source):
            self.append_backend_log(f"分镜来源(scene source)：{scene_source}，镜头片段 {len(scenes or [])}")
            self.after(0, lambda scene_source=scene_source: self.set_video_copywriting_progress(0.18, "分镜处理完成", hint=f"{scene_source} · 已获得 {len(scenes or [])} 个镜头片段", running=True, cap=0.22))
            self.append_video_copywriting_backend_progress("检测场景切换点", 0.18, f"场景切换点检测完成 | {scene_source} | 镜头片段 {len(scenes or [])}", task_id=task_id, force=True)
            clip_target_seconds = 1.0 if "述影 modelApi" in str(scene_source or "") else 18.0
            clips = self.build_video_copywriting_clip_ranges(scenes, duration, target_seconds=clip_target_seconds)
            if not clips:
                clips = [{"start_time": 0.0, "end_time": max(duration, 0.0), "scenes": []}]
            return self.prepare_video_copywriting_clip_slices(video_path, clips, task_id)

        early_frame_evidence_plan = None
        early_clip_payload_future = None
        early_clip_payloads = None
        if should_stagger_video_copywriting_local_evidence():
            self.append_video_copywriting_backend_progress(
                "流水线证据准备",
                0.06,
                "当前电脑资源优先保证流畅，分镜和对白将顺序执行，证据完整度不降低",
                task_id=task_id,
                force=True,
                task_key="pipeline-evidence-mode",
            )
            scenes, scene_source = scene_job()
            if task_id != self.video_copywriting_task_id:
                return None
            clips = finish_scene_result(scenes, scene_source)
            try:
                subtitles = subtitle_job()
            except Exception as error:
                self.append_backend_log(f"OCR 对白文字校对任务失败，继续使用画面和 ASR：{redact_ai_secret(str(error))[:160]}", level="ERROR")
                subtitles = []
            if task_id != self.video_copywriting_task_id:
                return None
            self.video_copywriting_current_subtitles = subtitles
            self.after(0, lambda: self.set_video_copywriting_progress(0.34, "正在校对对白文字", hint="正在整理对白线索，并和画面信息对齐", cap=0.39, running=True))
            try:
                audio_segments, audio_info = audio_job()
            except Exception as error:
                if task_id != self.video_copywriting_task_id:
                    return None
                raise RuntimeError(f"音频 ASR 失败，已停止生成以避免对白证据缺失：{redact_ai_secret(str(error))[:180]}") from error
            if task_id != self.video_copywriting_task_id:
                return None
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as evidence_executor:
                scene_future = evidence_executor.submit(scene_job)
                subtitle_future = evidence_executor.submit(subtitle_job)
                audio_future = evidence_executor.submit(audio_job)

                try:
                    scenes, scene_source = scene_future.result()
                except Exception as error:
                    for pending in (subtitle_future, audio_future):
                        pending.cancel()
                    raise error

                if task_id != self.video_copywriting_task_id:
                    for pending in (subtitle_future, audio_future):
                        pending.cancel()
                    return None
                clips = finish_scene_result(scenes, scene_source)
                try:
                    if audio_future is not None and not audio_future.done():
                        early_clip_payload_future = evidence_executor.submit(
                            self.prepare_video_copywriting_video_clip_payloads,
                            video_path,
                            clips,
                            [],
                            [],
                            {"enabled": False, "status": "音频 ASR 并行中"},
                            task_id,
                            0.18,
                            0.21,
                            acceleration_label,
                            frame_evidence_plan=early_frame_evidence_plan,
                            prewarmed_frames=0,
                        )
                        self.append_video_copywriting_backend_progress(
                            "流水线证据准备",
                            0.18,
                            "分镜完成后已提前启动画面证据准备，正在与 ASR 并行",
                            task_id=task_id,
                            force=True,
                            task_key="pipeline-evidence",
                        )
                except Exception:
                    early_clip_payload_future = None

                try:
                    subtitles = subtitle_future.result()
                except Exception as error:
                    if task_id != self.video_copywriting_task_id:
                        audio_future.cancel()
                        return None
                    self.append_backend_log(f"OCR 对白文字校对任务失败，继续使用画面和 ASR：{redact_ai_secret(str(error))[:160]}", level="ERROR")
                    subtitles = []
                if task_id != self.video_copywriting_task_id:
                    audio_future.cancel()
                    return None
                self.video_copywriting_current_subtitles = subtitles
                self.after(0, lambda: self.set_video_copywriting_progress(0.34, "正在校对对白文字", hint="正在整理对白线索，并和画面信息对齐", cap=0.39, running=True))

                try:
                    audio_segments, audio_info = audio_future.result()
                except Exception as error:
                    if task_id != self.video_copywriting_task_id:
                        return None
                    raise RuntimeError(f"音频 ASR 失败，已停止生成以避免对白证据缺失：{redact_ai_secret(str(error))[:180]}") from error
                if task_id != self.video_copywriting_task_id:
                    return None
        audio_segments = self.enrich_video_copywriting_audio_with_speaker_tracks(audio_segments, task_id=task_id)
        calibration_info = {}
        if self.is_video_copywriting_ocr_dialogue_complete(subtitles, duration):
            raw_audio_count = len(audio_segments or [])
            audio_segments = self.build_video_copywriting_ocr_primary_audio_segments(subtitles, audio_segments)
            group_count = max(1, int(math.ceil(len(audio_segments) / 40.0)))
            calibration_info = {
                "enabled": True,
                "mode": "ocr_primary_local_confirmation",
                "status": f"中文字幕 OCR 本地校准完成，共确认 {len(audio_segments)} 行",
                "groups": group_count,
                "failed_groups": 0,
                "confirmed_lines": len(audio_segments),
                "unverified_lines": 0,
                "raw_asr_lines": raw_audio_count,
                "ocr_lines": len(subtitles or []),
            }
            self.append_backend_log(calibration_info["status"])
        else:
            try:
                audio_segments, calibration_info = self.calibrate_video_copywriting_audio_segments_with_ai(
                    video_path,
                    audio_segments,
                    task_id,
                    selected_model=selected_model,
                )
            except Exception as error:
                calibration_info = {
                    "enabled": False,
                    "status": f"音频大模型校准未完成：{redact_ai_secret(str(error))[:160]}",
                }
                self.append_backend_log(calibration_info["status"], level="ERROR")
                raise RuntimeError(
                    f"{calibration_info['status']}。已停止生成，避免旧 ASR 错字进入原片对白池。"
                ) from error
        self.video_copywriting_current_audio_segments = audio_segments
        self.video_copywriting_current_audio_info = audio_info
        if isinstance(audio_info, dict) and calibration_info:
            raw_line_count = int(audio_info.get("line_count", 0) or 0)
            calibrated_line_count = len(audio_segments or [])
            if raw_line_count != calibrated_line_count:
                audio_info["raw_line_count"] = raw_line_count
            audio_info["line_count"] = calibrated_line_count
            audio_info["ai_audio_calibration"] = calibration_info
            if calibration_info.get("enabled"):
                audio_info["status"] = (
                    f"{audio_info.get('status', '音频 ASR 已完成')}；"
                    f"{calibration_info.get('status', '音频大模型校准完成')}"
                )
        audio_status = audio_info.get("status", "未启用音频 ASR") if isinstance(audio_info, dict) else "未启用音频 ASR"
        self.append_video_copywriting_backend_progress(
            "音频对白识别",
            0.39,
            f"{audio_status} | 音频行 {len(audio_segments or [])}",
            task_id=task_id,
            force=True,
        )
        self.after(0, lambda: self.set_video_copywriting_progress(0.39, "画面和对白整理完成", hint="已完成基础素材整理，准备进入剧情分析", cap=0.405, running=True))

        early_clip_payloads = None
        if "early_clip_payload_future" in locals() and early_clip_payload_future is not None:
            try:
                early_result = early_clip_payload_future.result()
                if early_result:
                    early_clip_payloads = list(early_result or [])
            except Exception as error:
                self.append_backend_log("前置片段画面证据暂未完成，继续按常规并发准备。", level="INFO")
                early_clip_payloads = None
        frame_evidence_plan = early_frame_evidence_plan if "early_frame_evidence_plan" in locals() else None
        return {
            "scenes": scenes,
            "scene_source": scene_source,
            "clips": clips,
            "subtitles": subtitles,
            "audio_segments": audio_segments,
            "audio_info": audio_info,
            "audio_status": audio_status,
            "early_clip_payloads": early_clip_payloads,
            "frame_evidence_plan": frame_evidence_plan,
        }
