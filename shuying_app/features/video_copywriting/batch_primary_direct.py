# -*- coding: utf-8 -*-
"""Direct story-bucket AI batch recognition."""

from __future__ import annotations

import threading
import time

from shuying_app.features.video_copywriting import batch_primary_config as _config
from shuying_app.features.video_copywriting.batch_primary_config import (
    AIManager,
    get_ai_retry_cooldown_seconds,
    is_retryable_ai_error,
    redact_ai_secret,
)
from shuying_app.features.video_copywriting.batch_primary_cache import (
    VideoCopywritingBatchPrimaryCacheMixin,
)
from shuying_app.features.video_copywriting.batch_primary_model import (
    VideoCopywritingBatchPrimaryModelMixin,
)
from shuying_app.features.video_copywriting.recognition_errors import (
    VideoCopywritingRecognitionFatalError,
)


class VideoCopywritingStoryBucketQualityError(Exception):
    def __init__(self, message, low_quality=None):
        super().__init__(message)
        self.low_quality = dict(low_quality or {})


def format_story_bucket_failure_reason(error) -> str:
    reason = redact_ai_secret(str(error) or error.__class__.__name__)
    low_quality = getattr(error, "low_quality", None)
    if not low_quality:
        return reason
    details = []
    try:
        quality_items = sorted((low_quality or {}).items(), key=lambda pair: int(pair[0]))
    except Exception:
        quality_items = list((low_quality or {}).items())
    for index, quality in quality_items[:8]:
        if isinstance(quality, dict):
            detail = (
                quality.get("identity_conflict")
                or quality.get("reason")
                or quality.get("status")
                or "质量未通过"
            )
        else:
            detail = str(quality or "质量未通过")
        details.append(f"剧情桶 {index}：{detail}")
    if details:
        return f"{reason}；" + "；".join(details)
    return reason


class VideoCopywritingBatchPrimaryDirectMixin(
    VideoCopywritingBatchPrimaryCacheMixin,
    VideoCopywritingBatchPrimaryModelMixin,
):
    def recognize_video_copywriting_story_bucket_batch_direct(
        self,
        video_path,
        batch,
        clip_total,
        selected_model,
        task_id,
    ):
        batch = list(batch or [])
        if not batch or task_id != self.video_copywriting_task_id:
            return {}
        batch_label = self.format_video_copywriting_batch_label(batch)
        active_model = str(selected_model or "").strip()
        cached_results = self.load_valid_video_copywriting_story_bucket_batch_cache(
            video_path,
            active_model,
            batch,
            batch_label,
        )
        if cached_results:
            return cached_results

        ai = AIManager(self.ai_api)
        active_batch = list(batch)
        messages = self.build_video_copywriting_batch_recognition_messages(
            video_path,
            active_batch,
            clip_total,
            task_id=task_id,
            selected_model=active_model,
        )
        evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
            self.summarize_video_copywriting_batch_evidence(active_batch, messages),
            batch,
        )
        max_tokens = min(7600, max(4200, 3200 * len(batch)))
        last_error = None
        last_raw = ""
        request_timeout = None

        attempt = 1
        max_attempts = 4
        escalated_models = set()

        def format_low_quality_reasons(low_quality):
            return "；".join(
                f"{index}:{quality.get('identity_conflict') or quality.get('reason') or 'quality_failed'}"
                for index, quality in sorted((low_quality or {}).items())
                if isinstance(quality, dict)
            )

        def has_repeated_visual_content(low_quality):
            return any(
                isinstance(quality, dict)
                and str(quality.get("reason") or "").strip() == "repeated_visual_content"
                for quality in (low_quality or {}).values()
            )

        def mark_static_scene_retry(low_quality):
            changed = 0
            item_by_index = {
                int((item or {}).get("index", 0) or 0): item
                for item in active_batch
                if isinstance(item, dict)
            }
            for index, quality in (low_quality or {}).items():
                if not isinstance(quality, dict):
                    continue
                if str(quality.get("reason") or "").strip() != "repeated_visual_content":
                    continue
                item = item_by_index.get(int(index or 0))
                if not item or item.get("_ai_static_scene_retry"):
                    continue
                item["_ai_static_scene_retry"] = True
                item["_ai_static_scene_retry_reason"] = format_low_quality_reasons({index: quality})
                changed += 1
            return changed

        while attempt <= max_attempts:
            if task_id != self.video_copywriting_task_id:
                return {}
            try:
                request_timeout = self.get_video_copywriting_ai_request_timeout(
                    evidence_summary,
                    max_tokens=max_tokens,
                    attempt=attempt,
                )
                transport_detail = self.format_video_copywriting_ai_request_transport_detail(
                    evidence_summary,
                    task_id=task_id,
                )
                self.append_backend_log(
                    f"AI批次[{batch_label}] 述影式 videoBucket 识别 第 {attempt}/{max_attempts} 次：{transport_detail}"
                )
                self.append_video_copywriting_backend_progress(
                    "AI批次识别",
                    getattr(self, "backend_live_progress_target_ratio", 0.0),
                    f"批次 {batch_label} | 剧情桶 {len(batch)} | {transport_detail} | 第 {attempt}/{max_attempts} 次",
                    task_id=task_id,
                    force=True,
                    task_key=f"ai-story-bucket-direct-{batch_label}",
                )
                heartbeat_started = time.monotonic()
                heartbeat_stop = threading.Event()

                def batch_request_heartbeat():
                    while not heartbeat_stop.wait(6.0):
                        if task_id != self.video_copywriting_task_id:
                            return
                        elapsed = int(time.monotonic() - heartbeat_started)
                        self.append_video_copywriting_backend_progress(
                            "AI批次识别",
                            getattr(self, "backend_live_progress_target_ratio", 0.0),
                            f"批次 {batch_label} | 等待模型 {elapsed}s | 第 {attempt}/{max_attempts} 次",
                            task_id=task_id,
                            force=True,
                            task_key=f"ai-story-bucket-direct-{batch_label}",
                        )

                threading.Thread(target=batch_request_heartbeat, daemon=True).start()
                try:
                    last_raw = ""
                    response = ai.chat(
                        messages,
                        retries=0,
                        model=active_model,
                        temperature=0.16,
                        max_tokens=max_tokens,
                        request_timeout=request_timeout,
                        task_kind="video_recognition",
                    )
                finally:
                    heartbeat_stop.set()

                raw = self.clean_video_copywriting_ai_text(self.ai_api.extract_text(response))
                last_raw = raw
                parsed = self.parse_video_copywriting_batch_result(raw, active_batch)
                if not parsed:
                    debug_path = self.save_video_copywriting_batch_debug(
                        video_path,
                        task_id,
                        batch_label,
                        {
                            "event": "story_bucket_direct_parse_empty",
                            "attempt": attempt,
                            "request_timeout": request_timeout,
                            "model": str(active_model or ""),
                            "evidence": evidence_summary,
                            "raw_excerpt": raw,
                        },
                    )
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 剧情桶返回不可解析，只重试当前批次；诊断：{debug_path or '未写入'}",
                        level="ERROR",
                    )
                    raise _config.AITransientError("剧情桶批次返回不可解析")

                missing_batch = self.get_video_copywriting_missing_batch_items(active_batch, parsed)
                if missing_batch:
                    missing_indexes = [
                        int(item.get("index", 0) or 0)
                        for item in missing_batch
                    ]
                    debug_path = self.save_video_copywriting_batch_debug(
                        video_path,
                        task_id,
                        batch_label,
                        {
                            "event": "story_bucket_direct_missing",
                            "attempt": attempt,
                            "request_timeout": request_timeout,
                            "model": str(active_model or ""),
                            "evidence": evidence_summary,
                            "parsed_indexes": sorted(int(index) for index in parsed.keys()),
                            "missing_indexes": missing_indexes,
                            "raw_excerpt": raw,
                        },
                    )
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 剧情桶缺少编号 {', '.join(str(index) for index in missing_indexes)}，只重试当前批次；诊断：{debug_path or '未写入'}",
                        level="ERROR",
                    )
                    raise _config.AITransientError("剧情桶批次返回缺少编号")

                item_by_index = {
                    int((item or {}).get("index", 0) or 0): item
                    for item in active_batch
                    if int((item or {}).get("index", 0) or 0) > 0
                }
                low_quality = {}
                for parsed_index, parsed_text in list(parsed.items()):
                    item = item_by_index.get(int(parsed_index or 0))
                    quality = self.validate_video_copywriting_clip_result_text(
                        parsed_text,
                        item=item,
                        clip_index=parsed_index,
                    )
                    if not quality.get("ok"):
                        low_quality[int(parsed_index)] = quality
                    else:
                        if quality.get("audio_dialogue_overlap_warning"):
                            self.append_backend_log(
                                f"AI批次[{batch_label}] 剧情桶 {parsed_index} 未完全命中ASR对白锚点，但时间线/画面覆盖通过，已保留ASR证据继续识别。",
                                level="WARN",
                            )
                if low_quality:
                    should_escalate = self.should_escalate_video_copywriting_story_bucket_model(low_quality)
                    reason_text = format_low_quality_reasons(low_quality)
                    static_scene_retry_count = mark_static_scene_retry(low_quality)
                    if static_scene_retry_count:
                        debug_path = self.save_video_copywriting_batch_debug(
                            video_path,
                            task_id,
                            batch_label,
                            {
                                "event": "story_bucket_static_scene_retry",
                                "attempt": attempt,
                                "request_timeout": request_timeout,
                                "model": str(active_model or ""),
                                "evidence": evidence_summary,
                                "low_quality": low_quality,
                                "raw_excerpt": raw,
                            },
                        )
                        self.append_backend_log(
                            f"AI批次[{batch_label}] 固定场景疑似被误判为重复画面，已保留完整 videoBucket 证据复识别 {static_scene_retry_count} 个剧情桶：{reason_text or 'repeated_visual_content'}；诊断：{debug_path or '未写入'}",
                            level="WARN",
                        )
                        messages = self.build_video_copywriting_batch_recognition_messages(
                            video_path,
                            active_batch,
                            clip_total,
                            task_id=task_id,
                            selected_model=active_model,
                        )
                        evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                            self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                            batch,
                        )
                        attempt += 1
                        continue
                    debug_path = self.save_video_copywriting_batch_debug(
                        video_path,
                        task_id,
                        batch_label,
                        {
                            "event": (
                                "story_bucket_direct_low_quality_escalate"
                                if should_escalate
                                else "story_bucket_direct_low_quality"
                            ),
                            "attempt": attempt,
                            "request_timeout": request_timeout,
                            "model": str(active_model or ""),
                            "evidence": evidence_summary,
                            "low_quality": low_quality,
                            "raw_excerpt": raw,
                        },
                    )
                    if should_escalate:
                        self.append_backend_log(
                            f"AI批次[{batch_label}] 剧情桶质量不足（{reason_text or 'quality_failed'}），准备切换证据形态或升级模型；诊断：{debug_path or '未写入'}",
                            level="INFO",
                        )
                        raise VideoCopywritingStoryBucketQualityError(
                            "story bucket quality failed",
                            low_quality=low_quality,
                        )
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 剧情桶质量未通过（{reason_text}），只重试当前批次；诊断：{debug_path or '未写入'}",
                        level="ERROR",
                    )
                    raise _config.AITransientError("剧情桶批次质量未通过")

                self.save_video_copywriting_ai_batch_cache(
                    video_path,
                    active_model,
                    batch,
                    parsed,
                    status="story_bucket_direct",
                )
                self.update_video_copywriting_provider_capability_profile(
                    active_model,
                    event=(
                        "video_url_success"
                        if int(evidence_summary.get("video_payload_count", 0) or 0)
                        > int(evidence_summary.get("local_video_count", 0) or 0)
                        else "local_video_success"
                    ),
                    evidence_summary=evidence_summary,
                    task_id=task_id,
                )
                self.append_video_copywriting_backend_progress(
                    "AI批次识别",
                    getattr(self, "backend_live_progress_target_ratio", 0.0),
                    f"批次 {batch_label} 已完成 | 返回 {len(parsed)}/{len(active_batch)} 个剧情桶",
                    task_id=task_id,
                    force=True,
                    task_key=f"ai-story-bucket-direct-{batch_label}",
                )
                return parsed
            except Exception as caught:
                last_error = caught
                message = redact_ai_secret(str(caught) or caught.__class__.__name__)
                caught_low_quality = getattr(caught, "low_quality", None)
                self.save_video_copywriting_batch_debug(
                    video_path,
                    task_id,
                    batch_label,
                    {
                        "event": "story_bucket_direct_request_error",
                        "attempt": attempt,
                        "request_timeout": request_timeout,
                        "model": str(active_model or ""),
                        "evidence": evidence_summary,
                        "low_quality": caught_low_quality,
                        "raw_excerpt": last_raw,
                        "error": message,
                    },
                )
                if (
                    int((evidence_summary or {}).get("video_payload_count", 0) or 0) > 0
                    and self.is_video_copywriting_video_url_unsupported_error(caught)
                ):
                    self.update_video_copywriting_provider_capability_profile(
                        active_model,
                        event="video_url_failed",
                        evidence_summary=evidence_summary,
                        error=caught,
                        task_id=task_id,
                    )
                    self.disable_video_copywriting_story_bucket_video_urls_for_task(
                        task_id,
                        reason=message,
                    )
                    self.disable_video_copywriting_video_payloads_for_retry(
                        active_batch,
                        reason=message,
                    )
                    self.append_backend_log(
                        f"AI batch[{batch_label}] model does not support video_url; retry with story structure + frames + ASR evidence: {active_model}",
                        level="WARN",
                    )
                    messages = self.build_video_copywriting_batch_recognition_messages(
                        video_path,
                        active_batch,
                        clip_total,
                        task_id=task_id,
                        selected_model=active_model,
                    )
                    evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                        self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                        batch,
                    )
                    attempt += 1
                    continue
                low_quality = getattr(caught, "low_quality", None)
                has_video_payload = int((evidence_summary or {}).get("video_payload_count", 0) or 0) > 0
                videos_already_disabled = all(
                    bool((item or {}).get("_ai_disable_video_payloads"))
                    for item in active_batch
                )
                if low_quality and has_video_payload and has_repeated_visual_content(low_quality):
                    static_scene_retry_count = mark_static_scene_retry(low_quality)
                    if static_scene_retry_count:
                        reason_text = format_low_quality_reasons(low_quality)
                        self.append_backend_log(
                            f"AI批次[{batch_label}] 重复画面质量门禁触发，先不降级证据，使用完整视频做固定场景推进复跑：{reason_text or message}",
                            level="WARN",
                        )
                        messages = self.build_video_copywriting_batch_recognition_messages(
                            video_path,
                            active_batch,
                            clip_total,
                            task_id=task_id,
                            selected_model=active_model,
                        )
                        evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                            self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                            batch,
                        )
                        attempt += 1
                        continue
                if low_quality and has_video_payload and not videos_already_disabled:
                    reason_text = format_low_quality_reasons(low_quality)
                    self.disable_video_copywriting_video_payloads_for_retry(
                        active_batch,
                        reason=reason_text or message,
                    )
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 视频载荷返回质量不足（{reason_text or 'quality_failed'}），同模型改用关键帧+结构时间线+ASR重试：{active_model}",
                        level="WARN",
                    )
                    messages = self.build_video_copywriting_batch_recognition_messages(
                        video_path,
                        active_batch,
                        clip_total,
                        task_id=task_id,
                        selected_model=active_model,
                    )
                    evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                        self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                        batch,
                    )
                    attempt += 1
                    continue
                if (
                    self.is_video_copywriting_account_level_ai_error(caught)
                    and not self.is_video_copywriting_image_safety_error(caught)
                    and not self.is_video_copywriting_payload_size_error(caught, evidence_summary)
                ):
                    self.record_video_copywriting_model_failure(active_model, error=caught, task_id=task_id)
                    self.block_video_copywriting_ai_provider_for_task(active_model, error=caught, task_id=task_id)
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 当前 AI 通道账号级不可用，已停止继续提交批次并保留断点缓存：{redact_ai_secret(str(caught) or caught.__class__.__name__)[:180]}",
                        level="ERROR",
                    )
                    break
                if (
                    self.is_video_copywriting_permanent_model_error(caught)
                    and not self.is_video_copywriting_image_safety_error(caught)
                    and not self.is_video_copywriting_payload_size_error(caught, evidence_summary)
                ):
                    next_model = self.choose_video_copywriting_retry_model(
                        active_model,
                        task_id=task_id,
                        error=caught,
                    )
                    if next_model:
                        self.append_backend_log(
                            f"AI批次[{batch_label}] 当前模型/通道不可用，已熔断并自动切换视觉模型：{active_model} -> {next_model}",
                            level="WARN",
                        )
                        active_model = next_model
                        messages = self.build_video_copywriting_batch_recognition_messages(
                            video_path,
                            active_batch,
                            clip_total,
                            task_id=task_id,
                            selected_model=active_model,
                        )
                        evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                            self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                            batch,
                        )
                        attempt += 1
                        continue
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 当前模型/通道不可用，且没有其它可用视觉模型可切换：{active_model}",
                        level="ERROR",
                    )
                    break
                has_image_payload = (
                    int((evidence_summary or {}).get("image_payload_count", 0) or 0) > 0
                    or int((evidence_summary or {}).get("base64_image_count", 0) or 0) > 0
                    or int((evidence_summary or {}).get("remote_image_count", 0) or 0) > 0
                )
                images_already_disabled = all(
                    bool((item or {}).get("_ai_disable_image_payloads"))
                    for item in active_batch
                )
                if (
                    has_image_payload
                    and not images_already_disabled
                    and (
                        self.is_video_copywriting_image_safety_error(caught)
                        or self.is_video_copywriting_payload_size_error(caught, evidence_summary)
                        or str(caught or "").strip() in {"剧情桶批次返回不可解析", "鍓ф儏妗舵壒娆¤繑鍥炰笉鍙В鏋?"}
                    )
                ):
                    self.disable_video_copywriting_image_payloads_for_retry(
                        active_batch,
                        reason=message,
                    )
                    self.append_backend_log(
                        f"AI batch[{batch_label}] image evidence transport failed; retry with structure timeline + ASR + videoBucket text only: {active_model}",
                        level="WARN",
                    )
                    messages = self.build_video_copywriting_batch_recognition_messages(
                        video_path,
                        active_batch,
                        clip_total,
                        task_id=task_id,
                        selected_model=active_model,
                    )
                    evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                        self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                        batch,
                    )
                    attempt += 1
                    continue
                if (
                    low_quality
                    and self.should_escalate_video_copywriting_story_bucket_model(low_quality)
                    and len(escalated_models) < 2
                ):
                    next_model = self.choose_video_copywriting_story_bucket_escalation_model(
                        active_model,
                        task_id=task_id,
                    )
                    if next_model and next_model not in escalated_models:
                        escalated_models.add(next_model)
                        self.record_video_copywriting_model_failure(active_model, error=caught, task_id=task_id)
                        self.append_backend_log(
                            f"AI批次[{batch_label}] 当前视觉模型质量不足，自动升级模型重试：{active_model} -> {next_model}",
                            level="INFO",
                        )
                        active_model = next_model
                        messages = self.build_video_copywriting_batch_recognition_messages(
                            video_path,
                            active_batch,
                            clip_total,
                            task_id=task_id,
                            selected_model=active_model,
                        )
                        evidence_summary = self.annotate_video_copywriting_batch_runtime_summary(
                            self.summarize_video_copywriting_batch_evidence(active_batch, messages),
                            batch,
                        )
                        attempt += 1
                        continue
                if attempt < max_attempts and is_retryable_ai_error(caught):
                    cooldown = get_ai_retry_cooldown_seconds(caught, attempt)
                    self.append_backend_log(
                        f"AI批次[{batch_label}] 剧情桶本批次暂未成功，{cooldown:.0f}s 后重试 {attempt + 1}/{max_attempts}：{message[:160]}",
                        level="INFO",
                    )
                    time.sleep(cooldown)
                    attempt += 1
                    continue
                break
            attempt += 1

        error = last_error or RuntimeError("剧情桶AI批次请求失败")
        self.record_video_copywriting_model_failure(active_model, error=error, task_id=task_id)
        reason = format_story_bucket_failure_reason(error)[:360]
        message = f"AI批次[{batch_label}] 剧情桶最终失败：{reason}"
        self.append_backend_log(
            f"{message}。已停止本轮识别，避免继续生成残缺全感知数据。",
            level="ERROR",
        )
        raise VideoCopywritingRecognitionFatalError(message) from error
