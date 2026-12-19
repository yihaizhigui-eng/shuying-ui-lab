# -*- coding: utf-8 -*-
"""Manifest helpers for video copywriting project evidence saves."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from shuying_app.features.video_copywriting import project_timeline_save_config as config


def get_story_bucket_video_counts(story_bucket_payloads):
    bucket_remote_video_count = sum(
        1 for item in story_bucket_payloads if isinstance(item, dict) and str(item.get("bucket_video_url") or "").strip()
    )
    local_bucket_video_count = sum(
        1
        for item in story_bucket_payloads
        if isinstance(item, dict) and str(item.get("bucket_video_local_path") or item.get("local_video_path") or "").strip()
    )
    story_bucket_seconds = []
    for item in story_bucket_payloads:
        if not isinstance(item, dict):
            continue
        try:
            story_bucket_seconds.append(float(item.get("bucket_seconds", 0.0) or 0.0))
        except (TypeError, ValueError):
            pass
    avg_story_bucket_seconds = sum(story_bucket_seconds) / max(len(story_bucket_seconds), 1)
    return bucket_remote_video_count, local_bucket_video_count, avg_story_bucket_seconds


def _as_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def build_audio_calibration_status(audio_info):
    audio_info = audio_info if isinstance(audio_info, dict) else {}
    calibration = audio_info.get("ai_audio_calibration")
    line_count = _as_int(audio_info.get("line_count"), 0)
    audio_enabled = bool(audio_info.get("enabled")) or line_count > 0
    status = {
        "required": audio_enabled and line_count > 0,
        "present": isinstance(calibration, dict),
        "ok": True,
        "audio_enabled": audio_enabled,
        "audio_line_count": line_count,
        "groups": 0,
        "source_groups": 0,
        "confirmed_lines": 0,
        "unverified_lines": 0,
        "failed_groups": 0,
        "failed_attempts": 0,
        "retry_rounds": 0,
        "warnings": [],
        "issues": [],
    }
    if not status["required"]:
        return status
    if not isinstance(calibration, dict):
        status["ok"] = False
        status["issues"].append("ASR 大模型对白校准状态缺失")
        return status
    groups = _as_int(calibration.get("groups"), 0)
    source_groups = _as_int(calibration.get("source_groups"), groups)
    confirmed_lines = _as_int(calibration.get("confirmed_lines"), 0)
    unverified_lines = _as_int(calibration.get("unverified_lines"), 0)
    failed_groups = _as_int(calibration.get("failed_groups"), 0)
    failed_attempts = _as_int(calibration.get("failed_attempts"), 0)
    retry_rounds = _as_int(calibration.get("retry_rounds"), 0)
    status.update(
        {
            "enabled": bool(calibration.get("enabled")),
            "provider_key": str(calibration.get("provider_key") or ""),
            "provider_label": str(calibration.get("provider_label") or ""),
            "model": str(calibration.get("model") or ""),
            "groups": groups,
            "source_groups": source_groups,
            "confirmed_lines": confirmed_lines,
            "unverified_lines": unverified_lines,
            "failed_groups": failed_groups,
            "failed_attempts": failed_attempts,
            "retry_rounds": retry_rounds,
            "status": str(calibration.get("status") or ""),
        }
    )
    if not status["enabled"]:
        status["issues"].append("ASR 大模型对白校准未启用或未完成")
    if groups <= 0:
        status["issues"].append("ASR 大模型对白校准批次为空")
    if failed_groups > 0:
        status["issues"].append(f"ASR 大模型对白校准仍有 {failed_groups}/{max(groups, 1)} 批失败")
    if confirmed_lines <= 0:
        status["issues"].append("ASR 大模型对白校准没有确认任何对白行")
    checked_lines = confirmed_lines + unverified_lines
    if checked_lines > 0 and unverified_lines / checked_lines > 0.05:
        status["issues"].append(f"ASR 大模型对白校准未确认行超过 5%：{unverified_lines}/{checked_lines}")
    if failed_attempts > 0 and failed_groups <= 0:
        status["warnings"].append(
            f"ASR 大模型对白校准曾发生 {failed_attempts} 次请求失败，已在 {retry_rounds or 1} 轮内重试恢复"
        )
    status["ok"] = not status["issues"]
    return status


def build_quality_self_test(
    evidence_dir,
    scenes,
    source_clip_manifests,
    clip_manifests,
    video_bucket_list_path,
    final_story_track_path,
    final_story_track,
    writing_event_track_path,
    writing_event_track,
    writing_event_entries,
    dependency_install_result,
):
    return {
        "summary": "述影式 videoBucket 源头证据链：识别结束即生成 raw/corrected/writing 三层同桶 txt，写作只读取写作轨层。",
        "project_evidence_path": str(evidence_dir / "project_manifest.json"),
        "scene_count": len(scenes or []),
        "source_clip_count": len(source_clip_manifests),
        "story_bucket_count": len(clip_manifests),
        "video_bucket_list": video_bucket_list_path,
        "final_story_track": str(final_story_track_path) if final_story_track else "",
        "writing_event_track": str(writing_event_track_path) if writing_event_track else "",
        "writing_event_rows": len(writing_event_entries),
        "dependency_install": dependency_install_result,
    }


def build_project_manifest_payload(
    owner,
    *,
    evidence_dir,
    video_path,
    duration,
    scenes,
    subtitles,
    audio_segments,
    audio_info,
    frame_total,
    scene_source,
    acceleration_label,
    selected_model,
    source_clip_manifests,
    clips,
    clip_manifests,
    avg_story_bucket_seconds,
    bucket_remote_video_count,
    local_bucket_video_count,
    story_buckets_manifest_path,
    source_clips_manifest_path,
    clips_dir,
    raw_timeline_path,
    final_story_track_path,
    final_story_track,
    final_story_timeline_path,
    writing_event_track_path,
    writing_event_track,
    writing_event_timeline_path,
    video_bucket_list_path,
    quality_self_test,
):
    audio_calibration = build_audio_calibration_status(audio_info)
    video_fingerprint = {
        "name": Path(str(video_path or "")).name,
        "source_path": str(video_path or ""),
        "source_path_resolved": "",
        "size": 0,
        "mtime_ns": 0,
        "cache_digest": "",
    }
    try:
        source = Path(str(video_path or "")).resolve()
        stat = source.stat()
        video_fingerprint.update(
            {
                "source_path_resolved": str(source).lower(),
                "size": int(stat.st_size),
                "mtime_ns": int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1000000000))),
                "cache_digest": owner.build_video_copywriting_video_cache_digest(video_path)
                if hasattr(owner, "build_video_copywriting_video_cache_digest")
                else "",
            }
        )
    except OSError:
        pass
    return {
        "version": config.VIDEO_COPYWRITING_PROJECT_EVIDENCE_VERSION,
        "quality_engine": config.VIDEO_COPYWRITING_QUALITY_ENGINE_VERSION,
        "quality_signature": owner.get_video_copywriting_quality_engine_signature(video_path, selected_model),
        "evidence_mode": config.VIDEO_COPYWRITING_RECOGNITION_EVIDENCE_MODE,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "selected_model": str(selected_model or ""),
        "video": {
            "name": Path(str(video_path or "")).name,
            "source_path": str(video_path or ""),
            "source_path_resolved": video_fingerprint.get("source_path_resolved", ""),
            "size": int(video_fingerprint.get("size", 0) or 0),
            "mtime_ns": int(video_fingerprint.get("mtime_ns", 0) or 0),
            "cache_digest": str(video_fingerprint.get("cache_digest") or ""),
            "duration": round(float(duration or 0.0), 3),
            "duration_text": owner.format_video_copywriting_time(duration),
        },
        "scene_source": str(scene_source or ""),
        "acceleration": str(acceleration_label or ""),
        "scene_count": len(scenes or []),
        "recognition_unit": "story_bucket",
        "source_clip_count": len(source_clip_manifests) or len(clips or []),
        "story_bucket_count": len(clip_manifests),
        "story_bucket_avg_seconds": round(avg_story_bucket_seconds, 3),
        "subtitle_count": len(subtitles or []),
        "audio_segment_count": len(audio_segments or []),
        "audio_info": audio_info if isinstance(audio_info, dict) else {},
        "asr_calibration": audio_calibration,
        "recognition_warnings": list(audio_calibration.get("warnings") or []),
        "recognition_issues": list(audio_calibration.get("issues") or []),
        "frame_count": int(frame_total or 0),
        "evidence_transport": {
            "remote_bucket_video_count": bucket_remote_video_count,
            "local_bucket_video_count": local_bucket_video_count,
            "mode": "bucket_video" if bucket_remote_video_count > 0 else "local_video_bucket",
        },
        "paths": {
            "video_bucket_list": video_bucket_list_path,
            "story_buckets_manifest": str(story_buckets_manifest_path),
            "source_clips_manifest": str(source_clips_manifest_path),
            "clips_dir": str(clips_dir),
            "raw_video_bucket_timeline": str(raw_timeline_path),
            "final_story_track": str(final_story_track_path) if final_story_track else "",
            "final_story_track_timeline": str(final_story_timeline_path) if final_story_track else "",
            "writing_event_track": str(writing_event_track_path) if writing_event_track else "",
            "writing_event_track_timeline": str(writing_event_timeline_path) if writing_event_track else "",
        },
        "notes": [
            "Writing evidence is generated at source from final_story_track and writing_event_track.",
            "Each same-bucket txt contains raw recognition, corrected evidence and writing-track layers.",
            "The number of story buckets is adaptive to video duration; it is not a fixed 24-bucket rule.",
        ],
        "quality_self_test": quality_self_test,
    }
