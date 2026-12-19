# -*- coding: utf-8 -*-
"""Final story and writing-event track save helpers."""

from __future__ import annotations

from pathlib import Path

from shuying_app.features.video_copywriting.project_timeline_save_config import (
    build_final_story_track,
    build_writing_event_track,
    redact_ai_secret,
)


class VideoCopywritingProjectTimelineSaveTracksMixin:
    def build_and_write_video_copywriting_project_tracks(
        self,
        evidence_dir,
        video_path,
        duration,
        project_raw_entries,
        project_event_nodes,
        organized_timeline_text,
    ):
        video_name = Path(str(video_path or "")).name
        try:
            final_story_track = build_final_story_track(
                project_raw_entries,
                raw_entries=project_raw_entries,
                organized_timeline=organized_timeline_text,
                duration_seconds=float(duration or 0.0),
                video_name=video_name,
            ) or {}
            final_story_entries = [
                dict(entry)
                for entry in list(final_story_track.get("entries") or [])
                if isinstance(entry, dict)
            ]
        except Exception as final_track_error:
            final_story_track = {}
            final_story_entries = []
            try:
                self.append_backend_log(
                    f"最终故事轨源头生成失败：{redact_ai_secret(str(final_track_error))[:160]}",
                    level="ERROR",
                )
            except Exception:
                pass
        try:
            writing_event_track = build_writing_event_track(
                final_story_track if final_story_track else {"entries": project_raw_entries},
                project_raw_entries,
                event_timeline_nodes=project_event_nodes,
                duration_seconds=float(duration or 0.0),
                video_name=video_name,
            ) or {}
            writing_event_entries = [
                dict(entry)
                for entry in list(writing_event_track.get("entries") or [])
                if isinstance(entry, dict)
            ]
        except Exception as writing_track_error:
            writing_event_track = {}
            writing_event_entries = []
            try:
                self.append_backend_log(
                    f"写作事件轨源头生成失败：{redact_ai_secret(str(writing_track_error))[:160]}",
                    level="ERROR",
                )
            except Exception:
                pass

        final_story_track_path = evidence_dir / "final_story_track.json"
        final_story_timeline_path = evidence_dir / "final_story_track_timeline.txt"
        writing_event_track_path = evidence_dir / "writing_event_track.json"
        writing_event_timeline_path = evidence_dir / "writing_event_track_timeline.txt"
        final_story_timeline_text = str(final_story_track.get("timeline_text") or "").strip() if final_story_track else ""
        writing_event_timeline_text = str(writing_event_track.get("timeline_text") or "").strip() if writing_event_track else ""
        if final_story_track:
            self.write_video_copywriting_project_json(final_story_track_path, final_story_track)
            final_story_timeline_path.write_text(final_story_timeline_text, encoding="utf-8")
        if writing_event_track:
            self.write_video_copywriting_project_json(writing_event_track_path, writing_event_track)
            writing_event_timeline_path.write_text(writing_event_timeline_text, encoding="utf-8")

        self.video_copywriting_last_final_story_track_entries = final_story_entries
        self.video_copywriting_last_writing_event_track_entries = writing_event_entries
        self.video_copywriting_last_final_story_track_timeline_text = final_story_timeline_text
        self.video_copywriting_last_writing_event_track_timeline_text = writing_event_timeline_text

        return {
            "final_story_track": final_story_track,
            "writing_event_track": writing_event_track,
            "final_story_entries": final_story_entries,
            "writing_event_entries": writing_event_entries,
            "final_story_track_path": final_story_track_path,
            "final_story_timeline_path": final_story_timeline_path,
            "writing_event_track_path": writing_event_track_path,
            "writing_event_timeline_path": writing_event_timeline_path,
        }
