# -*- coding: utf-8 -*-
"""Final timeline aggregation and context construction."""

from __future__ import annotations

from .full_recognition_config import redact_ai_secret


class VideoCopywritingFullRecognitionContextMixin:
    def build_video_copywriting_full_recognition_context(self, video_path, selected_model, task_id, evidence, state):
        clips = evidence["clips"]
        subtitles = evidence["subtitles"]
        audio_segments = evidence["audio_segments"]
        audio_info = evidence["audio_info"]
        duration = evidence["duration"]
        scenes = evidence["scenes"]
        scene_source = evidence["scene_source"]
        acceleration_label = evidence["acceleration_label"]
        clip_payloads = state["clip_payloads"]
        source_clip_payloads = state["source_clip_payloads"]
        source_frame_total = state["source_frame_total"]
        frame_total = state["frame_total"]
        clip_results = state["clip_results"]
        recognition_unit_label = state["recognition_unit_label"]
        clip_texts = [clip_results[index] for index in sorted(clip_results)]

        if not clip_texts:
            return ""
        self.append_video_copywriting_backend_progress("聚合上下文", 0.94, f"正在聚合 {len(clip_texts)} 个{recognition_unit_label}结果", task_id=task_id, force=True)
        self.after(0, lambda: self.set_video_copywriting_progress(0.94, "正在聚合全片上下文", hint="整理完整时间轴，准备进入对话写文案", cap=0.985, running=True))
        self.after(0, lambda: self.set_video_copywriting_status("正在聚合全片上下文", "#ffd863"))
        raw_timeline = self.merge_video_copywriting_clip_texts(clip_texts)
        timeline = self.clean_video_copywriting_ai_text(raw_timeline)
        project_evidence_path = ""
        self.video_copywriting_last_writing_shot_timeline_text = ""
        self.video_copywriting_last_writing_event_track_timeline_text = ""
        self.video_copywriting_last_final_story_track_timeline_text = ""
        try:
            project_evidence_path = self.save_video_copywriting_project_evidence(
                video_path,
                task_id,
                duration,
                scenes,
                clips,
                subtitles,
                clip_payloads,
                clip_results,
                timeline,
                raw_timeline,
                scene_source,
                frame_total,
                acceleration_label,
                audio_segments,
                audio_info,
                selected_model,
                source_clip_payloads=source_clip_payloads,
                story_bucket_payloads=clip_payloads,
            )
            self.save_video_copywriting_quality_self_test_cache(
                video_path,
                selected_model,
                getattr(self, "video_copywriting_quality_self_test_result", {}),
            )
        except Exception as evidence_error:
            self.append_backend_log(f"项目级全感知证据包保存失败，继续使用时间轴上下文：{redact_ai_secret(str(evidence_error))[:180]}", level="ERROR")
        full_writing_evidence, full_writing_source = self.build_video_copywriting_full_writing_evidence_from_project(
            project_evidence_path
        )
        if full_writing_evidence:
            context_timeline = full_writing_evidence
            self.append_backend_log(
                f"写作主证据已使用电影解说剧情骨架 + 画面细节轨：{full_writing_source}，不再使用 compact 压缩轨。"
            )
        else:
            self.append_backend_log(
                "视频识别未生成述影式 videoBucketList 同桶 txt，已停止进入写作上下文，避免旧规则证据混入。",
                level="ERROR",
            )
            return ""
        return self.build_video_copywriting_context_text(
            video_path,
            duration,
            scenes,
            clips,
            subtitles,
            context_timeline,
            scene_source,
            frame_total,
            acceleration_label,
            audio_segments,
            audio_info,
            project_evidence_path,
            source_clip_count=len(source_clip_payloads),
            story_bucket_count=len(clip_payloads),
            source_frame_total=source_frame_total,
        )
