# -*- coding: utf-8 -*-
"""Preparation stage for adaptive AI full-recognition batches."""

from __future__ import annotations

import os

from .full_recognition_config import redact_ai_secret


def prepare_video_copywriting_full_recognition_ai_batches(self, video_path, selected_model, provider, task_id, state):
    clip_payloads = state["clip_payloads"]
    pending_clip_payloads = state["pending_clip_payloads"]
    clip_results = state["clip_results"]
    total = state["total"]
    reused_clips = state["reused_clips"]
    pending_count = state["pending_count"]
    recognition_start = state["recognition_start"]
    prepare_span = state["prepare_span"]
    ai_span = state["ai_span"]
    recognition_unit_label = state["recognition_unit_label"]
    bucket_ready = state["bucket_ready"]
    provider_capability_profile = state.get("provider_capability_profile") or {}
    if pending_clip_payloads:
        self.after(
            0,
            lambda recognition_unit_label=recognition_unit_label: self.set_video_copywriting_progress(
                recognition_start + prepare_span,
                "正在批量送入AI模型",
                hint=f"多{recognition_unit_label}成批、多批次并发识别，未完成会保留断点重跑",
                cap=0.91,
                running=True,
            ),
        )
    if pending_clip_payloads:
        provider_capability_profile = self.load_video_copywriting_provider_capability_profile(selected_model, provider)
        if provider_capability_profile:
            self.append_backend_log("已读取接口画像；本轮按当前模型能力选择视频URL、本地 videoBucket、关键帧和结构证据链。")
    bucket_frame_count = sum(
        1
        for item in pending_clip_payloads
        for info in item.get("frame_infos") or []
        if str((info or {}).get("bucket_url") or "").strip()
    )
    bucket_manifest_count = sum(1 for item in pending_clip_payloads if str((item or {}).get("bucket_manifest_url") or "").strip())
    bucket_video_count = sum(1 for item in pending_clip_payloads if str((item or {}).get("bucket_video_url") or "").strip())
    local_video_count = sum(
        1
        for item in pending_clip_payloads
        if str((item or {}).get("bucket_video_local_path") or (item or {}).get("local_video_path") or "").strip()
    )
    local_frame_count = sum(
        1
        for item in pending_clip_payloads
        for info in item.get("frame_infos") or []
        if (
            (info or {}).get("local_evidence_ready")
            or str((info or {}).get("local_evidence_path") or "").strip()
            or str((info or {}).get("path") or "").strip()
        )
    )
    local_manifest_count = sum(
        1
        for item in pending_clip_payloads
        if str((item or {}).get("local_manifest_path") or "").strip() or (item or {}).get("local_manifest_available")
    )
    pending_frame_total = sum(len(item.get("frame_infos") or []) for item in pending_clip_payloads)
    if pending_clip_payloads:
        provider_capability_profile = self.apply_video_copywriting_provider_capability_profile(
            task_id,
            pending_clip_payloads,
            selected_model=selected_model,
            provider=provider,
        )
        bucket_frame_count = sum(
            1
            for item in pending_clip_payloads
            for info in item.get("frame_infos") or []
            if str((info or {}).get("bucket_url") or "").strip()
            and not (info or {}).get("bucket_local_retry")
        )
        bucket_manifest_count = sum(
            1
            for item in pending_clip_payloads
            if str((item or {}).get("bucket_manifest_url") or "").strip()
            and not (item or {}).get("bucket_local_retry")
        )
        bucket_video_count = sum(1 for item in pending_clip_payloads if str((item or {}).get("bucket_video_url") or "").strip())
        local_video_count = sum(
            1
            for item in pending_clip_payloads
            if str((item or {}).get("bucket_video_local_path") or (item or {}).get("local_video_path") or "").strip()
        )
        local_frame_count = sum(
            1
            for item in pending_clip_payloads
            for info in item.get("frame_infos") or []
            if (
                (info or {}).get("local_evidence_ready")
                or str((info or {}).get("local_evidence_path") or "").strip()
                or str((info or {}).get("path") or "").strip()
            )
        )
        local_manifest_count = sum(
            1
            for item in pending_clip_payloads
            if str((item or {}).get("local_manifest_path") or "").strip() or (item or {}).get("local_manifest_available")
        )
    if pending_clip_payloads and bucket_video_count > 0:
        self.append_backend_log(
            f"远程桶视频预检开始：候选视频 {bucket_video_count}/{pending_count}，模型 {selected_model or '自动'}。"
        )
        video_ai_ok, video_ai_message = self.validate_video_copywriting_ai_remote_video_access(
            pending_clip_payloads,
            selected_model,
            task_id,
        )
        if not video_ai_ok:
            self.append_backend_log(
                f"桶视频路线未启用本轮AI批次，继续使用本地 videoBucket + txt 证据：{redact_ai_secret(video_ai_message)[:180]}",
                level="INFO",
            )
        else:
            self.append_backend_log(
                f"远程桶视频预检完成：{redact_ai_secret(video_ai_message)[:180]}"
            )
    if pending_clip_payloads:
        self.append_backend_log(
            f"正在创建AI批次计划：待识别{recognition_unit_label} {pending_count}/{total}。"
        )
    adaptive_batch_state = self.create_video_copywriting_adaptive_ai_batch_state(pending_clip_payloads)
    self.video_copywriting_adaptive_ai_batch_state = adaptive_batch_state
    self.video_copywriting_adaptive_ai_batch_state_task_id = task_id
    start_max_clips, start_max_frames = self.get_video_copywriting_adaptive_ai_batch_limits(adaptive_batch_state)
    estimated_batches = self.build_video_copywriting_ai_batches(
        pending_clip_payloads,
        max_clips=start_max_clips,
        max_frames=start_max_frames,
    )
    estimated_batch_count = len(estimated_batches)
    if pending_clip_payloads:
        self.append_backend_log(
            f"AI批次计划已生成：预计批次 {estimated_batch_count}，起始档位 {start_max_clips}段/{start_max_frames}帧。"
        )
    max_workers = self.get_video_copywriting_ai_batch_workers(estimated_batch_count, clip_payloads=pending_clip_payloads) if estimated_batches else 1
    worker_override = os.environ.get("SHUYING_AI_BATCH_WORKERS", "").strip()
    executor_max_workers = max_workers
    profile_for_worker_cache = adaptive_batch_state.get("profile", {}) if isinstance(adaptive_batch_state, dict) else {}
    ignore_provider_worker_cache = bool(profile_for_worker_cache.get("ignore_provider_worker_cache"))
    if pending_clip_payloads and not worker_override and not ignore_provider_worker_cache:
        try:
            safe_workers = int((provider_capability_profile or {}).get("safe_workers", 0) or 0)
        except (TypeError, ValueError):
            safe_workers = 0
        try:
            probe_workers = int((provider_capability_profile or {}).get("probe_max_workers", 0) or 0)
        except (TypeError, ValueError):
            probe_workers = 0
        if safe_workers > 0:
            provider_worker_limit = max(1, min(executor_max_workers, max(safe_workers, probe_workers or safe_workers)))
            executor_max_workers = provider_worker_limit
            adaptive_batch_state["provider_worker_limit"] = provider_worker_limit
            adaptive_batch_state["max_workers"] = max(
                1,
                min(
                    int(adaptive_batch_state.get("max_workers", provider_worker_limit) or provider_worker_limit),
                    provider_worker_limit,
                ),
            )
            adaptive_batch_state["current_workers"] = max(
                1,
                min(
                    int(adaptive_batch_state.get("current_workers", safe_workers) or safe_workers),
                    safe_workers,
                    adaptive_batch_state["max_workers"],
                ),
            )
    if pending_clip_payloads:
        executor_max_workers = max(
            1,
            min(
                executor_max_workers,
                max(estimated_batch_count, 1),
                8,
            ),
        )
        adaptive_batch_state["executor_max_workers"] = executor_max_workers
        state_worker_limit = max(1, int(adaptive_batch_state.get("max_workers", executor_max_workers) or executor_max_workers))
        adaptive_batch_state["max_workers"] = max(1, min(state_worker_limit, executor_max_workers))
        max_workers = executor_max_workers
        if worker_override:
            adaptive_batch_state["current_workers"] = max_workers
            adaptive_batch_state["max_workers"] = max_workers
        adaptive_batch_state["current_workers"] = max(
            1,
            min(
                int(adaptive_batch_state.get("current_workers", max_workers) or max_workers),
                int(adaptive_batch_state.get("max_workers", max_workers) or max_workers),
                max_workers,
                max(estimated_batch_count, 1),
            ),
        )
        if not self.is_video_copywriting_ai_provider_verified(selected_model):
            adaptive_batch_state["provider_probe_workers"] = int(adaptive_batch_state.get("current_workers", 1) or 1)
            profile = adaptive_batch_state.get("profile", {}) if isinstance(adaptive_batch_state, dict) else {}
            default_probe_workers = 3 if profile.get("story_bucket_video_ready") else 2
            first_probe_workers = self.get_video_copywriting_env_int(
                "SHUYING_AI_PROVIDER_PROBE_WORKERS",
                default_probe_workers,
                1,
                4,
            )
            adaptive_batch_state["current_workers"] = max(
                1,
                min(
                    int(first_probe_workers or 1),
                    int(adaptive_batch_state.get("provider_probe_workers", 1) or 1),
                    max_workers,
                    max(estimated_batch_count, 1),
                ),
            )
            adaptive_batch_state["max_workers"] = max(1, min(int(adaptive_batch_state.get("max_workers", max_workers) or max_workers), max_workers))
            if adaptive_batch_state["current_workers"] > 1:
                adaptive_batch_state["last_adjustment"] = f"首批官网API并发探针 {adaptive_batch_state['current_workers']} 路"
        adaptive_batch_state["min_workers"] = max(
            1,
            min(
                int(adaptive_batch_state.get("min_workers", 1) or 1),
                int(adaptive_batch_state.get("current_workers", 1) or 1),
                max_workers,
            ),
        )
    self.append_video_copywriting_backend_progress(
        "AI批量全感知识别",
        recognition_start + prepare_span,
        (
            (
                f"待识别{recognition_unit_label} {pending_count}/{total} | 已复用 {reused_clips} | 预计批次 {estimated_batch_count} "
                f"| 并发 {self.format_video_copywriting_adaptive_ai_worker_detail(adaptive_batch_state, max_workers)} "
                f"| 档位 {start_max_clips}段/{start_max_frames}帧 "
                f"| 上限 {adaptive_batch_state.get('max_clips', start_max_clips)}段/{adaptive_batch_state.get('max_frames', start_max_frames)}帧 "
                f"| 远程视频 {bucket_video_count}/{pending_count} | 本地视频 {local_video_count}/{pending_count} "
                f"| 图片证据 {bucket_frame_count + local_frame_count}/{pending_frame_total}"
            )
            if pending_clip_payloads
            else f"待识别{recognition_unit_label} 0/{total} | 已复用 {reused_clips} | 全部命中缓存，无需提交AI批次"
        ),
        task_id=task_id,
        force=True,
    )
    if pending_clip_payloads and bucket_video_count <= 0 and local_video_count > 0:
        self.append_backend_log(
            f"未配置或未命中远程桶，本轮使用本地 videoBucket + txt 批量识别：剧情桶 {pending_count}，本地视频 {local_video_count}/{pending_count}。"
        )
    elif pending_clip_payloads and (not bucket_ready or (bucket_frame_count + local_frame_count + bucket_video_count + local_video_count) <= 0):
        self.append_backend_log(
            f"证据包未完整可用：远程视频 {bucket_video_count}/{pending_count}，本地视频 {local_video_count}/{pending_count}，图片证据 {bucket_frame_count + local_frame_count}/{pending_frame_total}。",
            level="ERROR",
        )
    return {
        "adaptive_batch_state": adaptive_batch_state,
        "ai_span": ai_span,
        "bucket_frame_count": bucket_frame_count,
        "bucket_manifest_count": bucket_manifest_count,
        "bucket_ready": bucket_ready,
        "bucket_video_count": bucket_video_count,
        "clip_payloads": clip_payloads,
        "clip_results": clip_results,
        "estimated_batch_count": estimated_batch_count,
        "local_frame_count": local_frame_count,
        "local_manifest_count": local_manifest_count,
        "local_video_count": local_video_count,
        "max_workers": max_workers,
        "pending_clip_payloads": pending_clip_payloads,
        "pending_count": pending_count,
        "pending_frame_total": pending_frame_total,
        "prepare_span": prepare_span,
        "provider_capability_profile": provider_capability_profile,
        "recognition_start": recognition_start,
        "recognition_unit_label": recognition_unit_label,
        "reused_clips": reused_clips,
        "start_max_clips": start_max_clips,
        "start_max_frames": start_max_frames,
        "total": total,
    }
