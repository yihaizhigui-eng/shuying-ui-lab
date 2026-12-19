# -*- coding: utf-8 -*-
"""Video copywriting full-sensing recognition orchestration."""

from __future__ import annotations

from .full_recognition_ai import VideoCopywritingFullRecognitionAIMixin
from .full_recognition_config import (
    _dep,
    configure_video_copywriting_full_recognition_dependencies,
    get_video_copywriting_acceleration_label,
    redact_ai_secret,
)
from .full_recognition_context import VideoCopywritingFullRecognitionContextMixin
from .full_recognition_evidence import VideoCopywritingFullRecognitionEvidenceMixin
from .full_recognition_media import VideoCopywritingFullRecognitionMediaMixin
from .full_recognition_payloads import VideoCopywritingFullRecognitionPayloadMixin


class VideoCopywritingFullRecognitionMixin(
    VideoCopywritingFullRecognitionMediaMixin,
    VideoCopywritingFullRecognitionEvidenceMixin,
    VideoCopywritingFullRecognitionPayloadMixin,
    VideoCopywritingFullRecognitionAIMixin,
    VideoCopywritingFullRecognitionContextMixin,
):
    def run_video_copywriting_full_recognition(self, video_path, selected_model, task_id):
        runtime = self.prepare_video_copywriting_full_recognition_media(video_path, selected_model, task_id)
        provider = runtime["provider"]
        selected_model = runtime["selected_model"]
        duration = runtime["duration"]
        acceleration_label = runtime["acceleration_label"]
        writing_model = selected_model
        recognition_model = self.choose_video_copywriting_story_understanding_model(selected_model, provider)
        if recognition_model and recognition_model != selected_model:
            self.append_backend_log(
                f"AI理解剧情模型按当前配置调整：{selected_model or '自动'} -> {recognition_model}"
            )
            self.append_video_copywriting_backend_progress(
                "AI理解剧情",
                0.065,
                f"剧情理解使用：{recognition_model}；写文案模型保持 {writing_model or '自动'}",
                task_id=task_id,
                force=True,
                task_key="story-understanding-model",
            )
            selected_model = recognition_model
        else:
            self.append_backend_log(f"AI理解剧情模型：{selected_model or '自动'}。")

        evidence = self.prepare_video_copywriting_full_recognition_evidence(
            video_path,
            duration,
            task_id,
            acceleration_label,
            selected_model=selected_model,
        )
        if evidence is None:
            return ""
        evidence["duration"] = duration
        evidence["acceleration_label"] = acceleration_label

        state = self.prepare_video_copywriting_full_recognition_payloads(
            video_path,
            selected_model,
            task_id,
            evidence,
        )
        if state is None:
            return ""
        state["writing_model"] = writing_model
        state["recognition_model"] = selected_model

        if not self.run_video_copywriting_full_recognition_ai_batches(
            video_path,
            selected_model,
            provider,
            task_id,
            state,
        ):
            return ""

        return self.build_video_copywriting_full_recognition_context(
            video_path,
            selected_model,
            task_id,
            evidence,
            state,
        )


__all__ = [
    "VideoCopywritingFullRecognitionMixin",
    "configure_video_copywriting_full_recognition_dependencies",
    "get_video_copywriting_acceleration_label",
    "redact_ai_secret",
]
