# -*- coding: utf-8 -*-
"""Video copywriting project story beat text and frame helpers."""

from __future__ import annotations

import re

from shuying_app.features.video_copywriting.project_timeline_story_beats_config import (
    configure_video_copywriting_project_timeline_story_beats_dependencies,
)


class VideoCopywritingProjectTimelineStoryBeatsMixin:

    def is_video_copywriting_dialogue_like_story_text(self, text):
        text = self.strip_video_copywriting_story_beat_prefix(text)
        if not text:
            return False
        if text.startswith("["):
            return True
        visual_marks = (
            "镜头",
            "画面",
            "室内",
            "屋内",
            "街边",
            "夜店",
            "车",
            "门口",
            "人物",
            "男性",
            "女性",
            "众人",
            "站",
            "坐",
            "走",
            "冲",
            "追",
            "看",
            "拿",
            "抢",
            "拉",
            "推",
            "转身",
            "靠近",
            "对峙",
            "表情",
            "动作",
        )
        if any(mark in text for mark in visual_marks):
            return False
        slash_count = text.count(" / ")
        if slash_count >= 2:
            return True
        if slash_count >= 1 and len(text) <= 80:
            return True
        return bool(re.search(r"(?:^|[。；，,])(?:我|你|他|她|我们|你们|他们).{0,16}(?:吗|呢|啊|吧|了|的)(?:\s*/|$)", text))


    def build_video_copywriting_project_timeline_entries(self, clip_manifest, recognized_text):
        clip_manifest = clip_manifest or {}
        video_name = str(((clip_manifest.get("video") or {}).get("name")) or "")
        clip_id = int(clip_manifest.get("clip_id", 0) or 0)
        time_range = clip_manifest.get("time_range") or {}
        clip_start = float(time_range.get("start", 0.0) or 0.0)
        clip_end = float(time_range.get("end", clip_start) or clip_start)
        frame_records = list(clip_manifest.get("frames") or [])
        entries = []
        recognized_entries = []
        for raw_line in str(recognized_text or "").splitlines():
            parsed = self.parse_video_copywriting_timeline_line(raw_line)
            if not parsed:
                continue
            start_seconds = self.parse_video_copywriting_srt_time(parsed.get("start"))
            end_seconds = self.parse_video_copywriting_srt_time(parsed.get("end"))
            if end_seconds < start_seconds:
                end_seconds = start_seconds
            recognized_entries.append(
                {
                    "start": start_seconds,
                    "end": end_seconds,
                    "visual": parsed.get("visual", ""),
                    "voice": " / ".join(self.split_video_copywriting_multi_dialogue(parsed.get("voice", ""))),
                    "narrative": parsed.get("narrative", ""),
                    "raw": parsed.get("raw") or raw_line.strip(),
                }
            )
        for node in clip_manifest.get("event_nodes") or []:
            if not isinstance(node, dict):
                continue
            start_seconds = float(node.get("start", clip_start) or clip_start)
            end_seconds = float(node.get("end", start_seconds) or start_seconds)
            if end_seconds < start_seconds:
                end_seconds = start_seconds
            text, org, visual, narrative = self.build_video_copywriting_project_text_from_event_node(node, recognized_entries)
            voice_lines = []
            for recognized in recognized_entries:
                try:
                    rec_start = float(recognized.get("start", 0.0) or 0.0)
                    rec_end = float(recognized.get("end", rec_start) or rec_start)
                except (TypeError, ValueError):
                    continue
                overlap = min(end_seconds, rec_end) - max(start_seconds, rec_start)
                if overlap < 0.05 and not (start_seconds - 0.2 <= rec_start <= end_seconds + 0.2):
                    continue
                for dialogue in self.split_video_copywriting_multi_dialogue(recognized.get("voice", "")):
                    cleaned_voice = self.clean_video_copywriting_writing_dialogue_evidence_line(dialogue)
                    if (
                        cleaned_voice
                        and self.is_video_copywriting_writing_dialogue_line_usable(cleaned_voice)
                        and not any(self.video_copywriting_text_similarity(cleaned_voice, old) >= 0.90 for old in voice_lines)
                    ):
                        voice_lines.append(cleaned_voice)
            for line in list(node.get("dialogue_asr") or [])[:6]:
                cleaned_voice = self.clean_video_copywriting_project_index_text(line, allow_dialogue=True)
                if (
                    cleaned_voice
                    and self.is_video_copywriting_writing_dialogue_line_usable(cleaned_voice)
                    and not any(self.video_copywriting_text_similarity(cleaned_voice, old) >= 0.90 for old in voice_lines)
                ):
                    voice_lines.append(cleaned_voice)
            entries.append(
                {
                    "clip_id": clip_id,
                    "event_id": str(node.get("event_id") or ""),
                    "event_kind": str(node.get("kind") or ""),
                    "start": round(start_seconds, 3),
                    "end": round(end_seconds, 3),
                    "start_text": node.get("start_text") or self.format_video_copywriting_time(start_seconds),
                    "end_text": node.get("end_text") or self.format_video_copywriting_time(end_seconds),
                    "text": text,
                    "shot": str(node.get("kind") or ""),
                    "visual": visual,
                    "voice": " / ".join(voice_lines),
                    "speaker": "",
                    "narrative": narrative,
                    "confidence": "high" if node.get("dialogue_asr") or node.get("frame_refs") else "medium",
                    "org": org,
                    "video": video_name,
                    "video_pic": self.select_video_copywriting_project_entry_frames(frame_records, start_seconds, end_seconds),
                    "evidence_priority": "vision > asr > ocr/cor",
                }
            )
        if entries:
            return self.merge_video_copywriting_project_timeline_entries(entries)
        fallback_text = self.clean_video_copywriting_ai_text(recognized_text)
        if not fallback_text:
            fallback_text = "当前片段未返回稳定 AI 时间轴，保留项目级证据供后续补跑。"
        return [
            {
                "clip_id": clip_id,
                "start": round(clip_start, 3),
                "end": round(max(clip_end, clip_start), 3),
                "start_text": self.format_video_copywriting_time(clip_start),
                "end_text": self.format_video_copywriting_time(max(clip_end, clip_start)),
                "text": fallback_text,
                "shot": "",
                "visual": fallback_text,
                "voice": "",
                "speaker": "",
                "narrative": "",
                "confidence": "low",
                "org": fallback_text,
                "video": video_name,
                "video_pic": self.select_video_copywriting_project_entry_frames(frame_records, clip_start, clip_end),
                "evidence_priority": "vision > asr > ocr/cor",
            }
        ]
