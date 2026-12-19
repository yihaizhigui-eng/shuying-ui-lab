# -*- coding: utf-8 -*-
"""Video copywriting story structure prompt helpers."""

from __future__ import annotations

import math
import os

LOCAL_SENSING_VERSION = ""
VIDEO_COPYWRITING_EVENT_TIMELINE_MAX_NODES_PER_BUCKET = 720
VIDEO_COPYWRITING_EVENT_TIMELINE_TARGET_SECONDS = 4.0
VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT = 72
VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS = 242.0
VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS = 120.0
VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS = 240.0
VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_FIRST_TRANSPORT = True
build_event_timeline_nodes = None
build_story_structure_card = None


def configure_story_bucket_structure_dependencies(**deps):
    global LOCAL_SENSING_VERSION, VIDEO_COPYWRITING_EVENT_TIMELINE_MAX_NODES_PER_BUCKET, VIDEO_COPYWRITING_EVENT_TIMELINE_TARGET_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT, VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS, VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_FIRST_TRANSPORT, build_event_timeline_nodes, build_story_structure_card
    LOCAL_SENSING_VERSION = deps.get("LOCAL_SENSING_VERSION", LOCAL_SENSING_VERSION)
    VIDEO_COPYWRITING_EVENT_TIMELINE_MAX_NODES_PER_BUCKET = deps.get("VIDEO_COPYWRITING_EVENT_TIMELINE_MAX_NODES_PER_BUCKET", VIDEO_COPYWRITING_EVENT_TIMELINE_MAX_NODES_PER_BUCKET)
    VIDEO_COPYWRITING_EVENT_TIMELINE_TARGET_SECONDS = deps.get("VIDEO_COPYWRITING_EVENT_TIMELINE_TARGET_SECONDS", VIDEO_COPYWRITING_EVENT_TIMELINE_TARGET_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT", VIDEO_COPYWRITING_STORY_BUCKET_FRAME_LIMIT)
    VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS", VIDEO_COPYWRITING_STORY_BUCKET_MAX_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS", VIDEO_COPYWRITING_STORY_BUCKET_MIN_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS", VIDEO_COPYWRITING_STORY_BUCKET_TARGET_SECONDS)
    VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_FIRST_TRANSPORT = deps.get("VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_FIRST_TRANSPORT", VIDEO_COPYWRITING_STORY_BUCKET_VIDEO_FIRST_TRANSPORT)
    build_event_timeline_nodes = deps.get("build_event_timeline_nodes", build_event_timeline_nodes)
    build_story_structure_card = deps.get("build_story_structure_card", build_story_structure_card)


class VideoCopywritingStoryBucketStructureMixin:
    def summarize_video_copywriting_story_bucket_source(self, bucket_items):
        summaries = []
        for item in bucket_items or []:
            clip = item.get("clip") or {}
            try:
                start = float(clip.get("start_time", 0.0) or 0.0)
                end = float(clip.get("end_time", start) or start)
            except (TypeError, ValueError):
                start = 0.0
                end = 0.0
            summaries.append(
                {
                    "index": int(item.get("index", 0) or 0),
                    "start": round(start, 3),
                    "end": round(max(end, start), 3),
                    "start_text": self.format_video_copywriting_time(start),
                    "end_text": self.format_video_copywriting_time(max(end, start)),
                    "frame_count": len(item.get("frame_infos") or []),
                    "audio_chars": len(str(item.get("audio_text") or "")),
                    "ocr_chars": len(str(item.get("subtitle_text") or "")),
                }
            )
        return summaries

    def build_video_copywriting_story_structure_card(self, item):
        if build_story_structure_card is None:
            return {
                "version": LOCAL_SENSING_VERSION,
                "available": False,
                "reason": "local structure card builder unavailable",
            }
        try:
            return build_story_structure_card(item or {}, self.format_video_copywriting_time)
        except Exception as error:
            return {
                "version": LOCAL_SENSING_VERSION,
                "available": False,
                "reason": str(error)[:160],
            }

    def build_video_copywriting_event_timeline_nodes(self, item):
        if build_event_timeline_nodes is None:
            return []
        try:
            return build_event_timeline_nodes(
                item or {},
                self.format_video_copywriting_time,
                target_seconds=VIDEO_COPYWRITING_EVENT_TIMELINE_TARGET_SECONDS,
                max_nodes=VIDEO_COPYWRITING_EVENT_TIMELINE_MAX_NODES_PER_BUCKET,
            )
        except Exception as error:
            self.append_backend_log(f"本地事件时间线生成失败：{str(error)[:160]}", level="ERROR")
            return []

    def format_video_copywriting_event_nodes_for_prompt(self, event_nodes, limit=5200):
        nodes = [node for node in list(event_nodes or []) if isinstance(node, dict)]
        if not nodes:
            return ""
        lines = [
            "本地事件时间线（写稿级节点，优先级：画面 + ASR > OCR/COR）：",
            "要求 AI 必须沿这些节点顺序识别，不得跳节点、合并错位或让 OCR 覆盖 ASR。",
        ]
        for node in nodes[:80]:
            frame_refs = []
            for frame in list(node.get("frame_refs") or [])[:3]:
                try:
                    frame_refs.append(f"{self.format_video_copywriting_time(float(frame.get('time', 0.0) or 0.0))}/C{int(frame.get('cluster', 0) or 0)}")
                except (AttributeError, TypeError, ValueError):
                    continue
            dialogue = " / ".join(str(line or "").strip() for line in list(node.get("dialogue_asr") or [])[:3] if str(line or "").strip())
            ocr_low = " / ".join(str(line or "").strip() for line in list(node.get("ocr_check_low") or [])[:2] if str(line or "").strip())
            source_indexes = ",".join(str(index) for index in list(node.get("source_clip_indexes") or [])[:6])
            parts = [
                f"- {node.get('event_id')}: {node.get('start_text')} -> {node.get('end_text')}",
                f"kind={node.get('kind') or 'mixed'}",
            ]
            if source_indexes:
                parts.append(f"source={source_indexes}")
            if frame_refs:
                parts.append(f"frames={'; '.join(frame_refs)}")
            if dialogue:
                parts.append(f"ASR={dialogue}")
            if ocr_low:
                parts.append(f"OCR_low={ocr_low}")
            lines.append(" | ".join(parts))
        text = "\n".join(str(line) for line in lines if str(line).strip())
        if len(text) > limit:
            text = text[:limit].rsplit("\n", 1)[0].strip()
        return text

    def format_video_copywriting_story_structure_card_for_prompt(self, structure_card, limit=2600):
        card = structure_card if isinstance(structure_card, dict) else {}
        if not card:
            return ""
        lines = [
            f"本地结构卡版本：{card.get('version') or LOCAL_SENSING_VERSION}",
            f"结构口径：{card.get('ai_instruction') or '先按本地结构卡理解事件推进，再结合代表帧和 ASR。'}",
            f"OCR策略：{card.get('ocr_policy') or 'OCR/COR 只做低权重对白校对。'}",
        ]
        time_range = card.get("time_range") or {}
        if time_range:
            lines.append(f"结构范围：{time_range.get('start_text')} -> {time_range.get('end_text')}")
        source_clips = list(card.get("source_clips") or [])
        if source_clips:
            lines.append("原始细片段骨架：")
            for source in source_clips[:18]:
                lines.append(
                    f"- {source.get('index')}: {source.get('start_text')} -> {source.get('end_text')} | 帧 {source.get('frame_count')} | ASR字数 {source.get('audio_chars')}"
                )
        visual_events = list(card.get("visual_events") or [])
        if visual_events:
            lines.append("本地视觉事件骨架：")
            for event in visual_events[:26]:
                face_text = f" | 人脸 {event.get('faces')}" if int(event.get("faces", 0) or 0) else ""
                lines.append(
                    f"- {event.get('time_text')} | 语义簇 {event.get('cluster')} | 优先级 {event.get('priority')} | {event.get('reason')}{face_text}"
                )
        dialogue_turns = list(card.get("dialogue_turns") or [])
        if dialogue_turns:
            lines.append("ASR对白轮次骨架：")
            lines.extend(f"- {line}" for line in dialogue_turns[:24])
        text = "\n".join(str(line) for line in lines if str(line).strip())
        if len(text) > limit:
            text = text[:limit].rsplit("\n", 1)[0].strip()
        return text
