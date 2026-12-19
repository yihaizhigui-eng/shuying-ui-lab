# -*- coding: utf-8 -*-
"""Clip payload, story bucket, and resume-cache preparation."""

from __future__ import annotations

import json


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class VideoCopywritingFullRecognitionPayloadMixin:
    def restore_video_copywriting_cached_bucket_transport(self, item, local_path):
        local_path = local_path if hasattr(local_path, "exists") else None
        if not local_path or not local_path.exists():
            return
        item["local_video_path"] = str(local_path)
        item["bucket_video_local_path"] = str(local_path)
        item["local_video_available"] = True
        list_path = local_path.parent.parent / "videoBucketList.json"
        try:
            payload = json.loads(list_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        index = int((item or {}).get("index", 0) or 0)
        for movie_entry in payload if isinstance(payload, list) else []:
            for video_entry in (movie_entry or {}).get("videoList") or []:
                try:
                    entry_index = int(video_entry.get("index", 0) or 0)
                    clip_index = int(video_entry.get("clipIndex", 0) or 0)
                except (AttributeError, TypeError, ValueError):
                    continue
                if index not in {entry_index, clip_index}:
                    continue
                online = str(video_entry.get("online") or "").strip()
                if online:
                    item["bucket_video_url"] = online
                    item["bucket_video_available"] = True
                return

    def require_video_copywriting_audio_calibration_ready_for_bucket(
        self,
        audio_segments,
        audio_info,
        subtitles=None,
        duration=0.0,
    ):
        audio_count = len(audio_segments or [])
        subtitle_count = len(subtitles or [])
        if audio_count <= 0 and subtitle_count <= 0:
            raise RuntimeError("ASR/OCR 文本证据为空，已停止进入剧情桶，避免生成缺对白的证据包。")
        if audio_count <= 0:
            return
        try:
            calibration_required = bool(self.is_video_copywriting_audio_ai_calibration_enabled())
        except Exception:
            calibration_required = False
        if not calibration_required:
            return
        audio_info = audio_info if isinstance(audio_info, dict) else {}
        calibration = audio_info.get("ai_audio_calibration")
        if not isinstance(calibration, dict):
            raise RuntimeError("ASR 大模型对白校准状态缺失，已停止进入剧情桶。")
        groups = _as_int(calibration.get("groups"), 0)
        failed_groups = _as_int(calibration.get("failed_groups"), 0)
        confirmed_lines = _as_int(calibration.get("confirmed_lines"), 0)
        unverified_lines = _as_int(calibration.get("unverified_lines"), 0)
        if not calibration.get("enabled") or groups <= 0:
            raise RuntimeError("ASR 大模型对白校准未完整启动，已停止进入剧情桶。")
        if failed_groups > 0:
            raise RuntimeError(f"ASR 大模型对白校准仍有 {failed_groups}/{max(groups, 1)} 批失败，已停止进入剧情桶。")
        if confirmed_lines <= 0:
            raise RuntimeError("ASR 大模型对白校准没有确认任何对白行，已停止进入剧情桶。")
        checked_lines = confirmed_lines + unverified_lines
        if checked_lines > 0 and unverified_lines / checked_lines > 0.05:
            raise RuntimeError(
                f"ASR 大模型对白校准未确认行超过 5%：{unverified_lines}/{checked_lines}，已停止进入剧情桶。"
            )

    def prepare_video_copywriting_full_recognition_payloads(self, video_path, selected_model, task_id, evidence):
        clips = evidence["clips"]
        subtitles = evidence["subtitles"]
        audio_segments = evidence["audio_segments"]
        audio_info = evidence["audio_info"]
        duration = evidence["duration"]
        scenes = evidence["scenes"]
        scene_source = evidence["scene_source"]
        acceleration_label = evidence["acceleration_label"]
        early_clip_payloads = evidence.get("early_clip_payloads")
        frame_evidence_plan = evidence.get("frame_evidence_plan")
        clip_payloads = []
        frame_total = 0
        total = len(clips)
        recognition_start = 0.39
        recognition_span = 0.51
        prepare_span = 0.20
        ai_span = recognition_span - prepare_span
        self.get_video_copywriting_clip_result_dir(video_path, task_id)
        self.require_video_copywriting_audio_calibration_ready_for_bucket(
            audio_segments,
            audio_info,
            subtitles=subtitles,
            duration=duration,
        )
        if total:
            if total <= 40:
                queue_log_points = range(1, total + 1)
            else:
                step = max(1, total // 20)
                queue_log_points = sorted({1, total, *range(step, total + 1, step)})
            for queue_index in queue_log_points:
                self.append_backend_log(f"已加入任务队列：视频 {queue_index} / {total}")
        if early_clip_payloads:
            for item in early_clip_payloads:
                clip = item.get("clip") or {}
                start = float(clip.get("start_time", 0.0) or 0.0)
                end = float(clip.get("end_time", 0.0) or 0.0)
                item["subtitle_text"] = self.format_video_copywriting_subtitle_evidence(subtitles, start, end)
                item["audio_text"] = self.format_video_copywriting_audio_evidence(audio_segments, start, end)
                item["audio_info"] = audio_info
            parallel_clip_payloads = early_clip_payloads
            self.append_video_copywriting_backend_progress(
                "流水线证据准备",
                recognition_start,
                f"已复用前置画面证据 {len(parallel_clip_payloads)}/{total}，正在回填 OCR/ASR 文本",
                task_id=task_id,
                force=True,
                task_key="pipeline-evidence",
            )
        else:
            parallel_clip_payloads = self.prepare_video_copywriting_video_clip_payloads(
                video_path,
                clips,
                subtitles,
                audio_segments,
                audio_info,
                task_id,
                recognition_start,
                prepare_span,
                acceleration_label,
                frame_evidence_plan=frame_evidence_plan,
                prewarmed_frames=0,
            )
        if parallel_clip_payloads is None:
            self.append_backend_log("视频桶证据准备暂未返回结果，正在重新生成 videoBucket + txt 证据。", level="INFO")
            parallel_clip_payloads = self.prepare_video_copywriting_video_clip_payloads(
                video_path,
                clips,
                subtitles,
                audio_segments,
                audio_info,
                task_id,
                recognition_start,
                prepare_span,
                acceleration_label,
                frame_evidence_plan=frame_evidence_plan,
                prewarmed_frames=0,
            )
        clip_payloads = list(parallel_clip_payloads or [])
        frame_total = sum(len(item.get("frame_infos") or []) for item in clip_payloads)

        if task_id != self.video_copywriting_task_id:
            return None
        source_clip_payloads = list(clip_payloads or [])
        source_frame_total = int(frame_total or 0)
        story_bucket_payloads = self.build_video_copywriting_story_bucket_payloads(
            video_path,
            source_clip_payloads,
            subtitles,
            audio_segments,
            audio_info,
            duration,
            task_id=task_id,
        )
        if not story_bucket_payloads:
            self.video_copywriting_last_source_clip_payloads = source_clip_payloads
            self.video_copywriting_last_story_bucket_payloads = []
            self.video_copywriting_ai_unit_label = "剧情桶"
            self.append_backend_log(
                "剧情桶聚合失败：旧片段识别/抽帧图文兜底已关闭，本次停止，避免生成顺序混乱或笼统的文案证据。",
                level="ERROR",
            )
            self.append_video_copywriting_backend_progress(
                "剧情桶聚合",
                recognition_start + prepare_span,
                "剧情桶未生成，已停止旧片段路线",
                task_id=task_id,
                force=True,
                level="ERROR",
                task_key="story-bucket-required",
            )
            return None
        clip_payloads = story_bucket_payloads
        total = len(clip_payloads)
        frame_total = sum(len(item.get("frame_infos") or []) for item in clip_payloads)
        recognition_unit_label = "剧情桶"
        self.video_copywriting_ai_unit_label = recognition_unit_label
        avg_bucket_seconds = sum(float(item.get("bucket_seconds", 0.0) or 0.0) for item in clip_payloads) / max(total, 1)
        self.video_copywriting_last_source_clip_payloads = source_clip_payloads
        self.video_copywriting_last_story_bucket_payloads = story_bucket_payloads
        bucket_policy = dict((clip_payloads[0] or {}).get("story_bucket_policy") or {})
        target_bucket_seconds = float(bucket_policy.get("target_seconds") or avg_bucket_seconds or 0.0)
        desired_bucket_count = int(bucket_policy.get("desired_bucket_count") or total or 0)
        self.append_backend_log(
            f"自适应剧情桶聚合完成：原始细片段 {len(source_clip_payloads)} -> 本素材剧情桶 {total}，"
            f"按当前视频时长预估 {desired_bucket_count} 个剧情桶 / {target_bucket_seconds:.1f}s 每桶，"
            f"主链路将生成 videoBucket 小视频 + txt，平均桶时长 {avg_bucket_seconds:.1f}s"
        )
        self.append_video_copywriting_backend_progress(
            "剧情桶聚合",
            recognition_start + prepare_span,
            f"按素材自动分桶：原始细片段 {len(source_clip_payloads)} -> 剧情桶 {total} | 目标 {target_bucket_seconds:.1f}s/桶 | 平均 {avg_bucket_seconds:.1f}s | videoBucket 小视频 + txt",
            task_id=task_id,
            force=True,
            task_key="story-bucket-merge",
        )
        self.after(
            0,
            lambda total=total, source_total=len(source_clip_payloads), target_bucket_seconds=target_bucket_seconds: self.set_video_copywriting_progress(
                recognition_start + prepare_span,
                "剧情桶聚合完成",
                hint=f"按素材自动分桶：原始细片段 {source_total} -> 剧情桶 {total}，目标 {target_bucket_seconds:.1f}s/桶，准备 videoBucket 小视频 + txt",
                cap=0.91,
                running=True,
            ),
        )
        provider_capability_profile = {}
        clip_results = {}
        pending_clip_payloads = []
        for item in clip_payloads:
            index = int((item or {}).get("index", 0) or 0)
            if index <= 0:
                pending_clip_payloads.append(item)
                continue
            cached_text = self.load_video_copywriting_clip_result(video_path, task_id, index)
            cache_source = "videoBucket同桶txt"
            if not cached_text:
                cached_text = self.load_video_copywriting_ai_clip_cache(video_path, selected_model, item)
                cache_source = f"AI{recognition_unit_label}缓存"
            if not cached_text:
                cached_text = self.load_video_copywriting_ai_batch_clip_cache(video_path, selected_model, item)
                cache_source = "AI批次缓存"
            if cached_text:
                clip_results[index] = cached_text
                try:
                    prefix = self.build_video_copywriting_bucket_prefix(video_path)
                    local_path, _key, _start, _end = self.build_video_copywriting_story_bucket_video_paths(
                        video_path,
                        item,
                        prefix,
                    )
                except Exception:
                    local_path = None
                self.restore_video_copywriting_cached_bucket_transport(item, local_path)
                if cache_source != "videoBucket同桶txt":
                    result_path = self.save_video_copywriting_clip_result(video_path, task_id, index, total, item.get("clip"), cached_text)
                    if not result_path:
                        self.append_backend_log(f"{recognition_unit_label} {index}/{total} 缓存未写入同桶txt：缺少 videoBucket 本地路径。", level="ERROR")
                self.append_video_copywriting_backend_progress(
                    "AI缓存复用",
                    recognition_start + prepare_span,
                    f"{recognition_unit_label} {index}/{total} 命中{cache_source}，已跳过模型请求",
                    task_id=task_id,
                    force=True,
                    task_key=f"ai-resume-cache-{index}",
                )
            else:
                pending_clip_payloads.append(item)

        reused_clips = len(clip_results)
        pending_count = len(pending_clip_payloads)
        if pending_clip_payloads:
            bucket_ready = self.prepare_video_copywriting_bucket_evidence(
                video_path,
                pending_clip_payloads,
                task_id,
                selected_model=selected_model,
                list_payloads=clip_payloads,
            )
        else:
            bucket_ready = True
            self.append_video_copywriting_backend_progress(
                "桶证据包",
                recognition_start + prepare_span,
                f"全部 {total} 个{recognition_unit_label}已命中质量缓存，跳过转码与上传",
                task_id=task_id,
                force=True,
                task_key="bucket-evidence-cache-skip",
            )
        resume_detail = f"断点恢复：已复用 {reused_clips}/{total}，待识别 {pending_count}"
        if reused_clips:
            self.append_backend_log(f"{resume_detail}。已成功{recognition_unit_label}不会再次请求模型，只处理未命中缓存的{recognition_unit_label}。")
        self.append_video_copywriting_backend_progress(
            "AI批量全感知识别",
            recognition_start + prepare_span,
            resume_detail,
            task_id=task_id,
            force=True,
            task_key="ai-resume",
        )
        self.after(
            0,
            lambda reused_clips=reused_clips, pending_count=pending_count: self.set_video_copywriting_progress(
                recognition_start + prepare_span,
                "正在断点续跑AI识别" if pending_count else f"已复用全部{recognition_unit_label}识别结果",
                hint=f"已复用 {reused_clips}/{total} 个成功{recognition_unit_label}，待识别 {pending_count} 个{recognition_unit_label}",
                cap=0.91,
                running=True,
            ),
        )
        return {
            "clip_payloads": clip_payloads,
            "source_clip_payloads": source_clip_payloads,
            "source_frame_total": source_frame_total,
            "frame_total": frame_total,
            "total": total,
            "recognition_start": recognition_start,
            "recognition_span": recognition_span,
            "prepare_span": prepare_span,
            "ai_span": ai_span,
            "recognition_unit_label": recognition_unit_label,
            "provider_capability_profile": provider_capability_profile,
            "bucket_ready": bucket_ready,
            "clip_results": clip_results,
            "pending_clip_payloads": pending_clip_payloads,
            "reused_clips": reused_clips,
            "pending_count": pending_count,
        }
