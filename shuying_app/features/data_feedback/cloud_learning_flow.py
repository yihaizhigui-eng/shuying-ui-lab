# -*- coding: utf-8 -*-
"""Selection and scheduling flow for data feedback cloud learning."""

from __future__ import annotations

import threading

from shuying_app.features.data_feedback import cloud_learning_deps as deps


class DataFeedbackCloudLearningFlowMixin:
    def is_data_feedback_cloud_worthy(self, entry, account_name=None):
        if not isinstance(entry, dict):
            return False, "invalid"
        if entry.get("script_is_metric_summary"):
            return False, "metric_summary"
        try:
            score = float(entry.get("score") or 0.0)
        except (TypeError, ValueError):
            score = 0.0
        try:
            char_count = int(float(entry.get("char_count") or 0))
        except (TypeError, ValueError):
            char_count = 0
        if char_count < deps.CLOUD_LEARNING_MIN_SCRIPT_CHARS:
            return False, "script_too_short"

        views = self._cloud_learning_float(entry.get("views"))
        completion = self._cloud_learning_float(entry.get("completion_rate"))
        five_second = self._cloud_learning_float(entry.get("five_second_completion_rate"))
        two_second = self._cloud_learning_float(entry.get("two_second_completion_rate"))
        avg_watch = self._cloud_learning_float(entry.get("avg_watch_seconds"))

        has_useful_metric = any(value is not None for value in (views, completion, five_second, two_second, avg_watch))
        if not has_useful_metric:
            return False, "no_performance_metric"

        high_absolute = (
            score >= deps.CLOUD_LEARNING_SCORE_FLOOR
            or (views is not None and views >= 10000 and score >= 45.0)
            or (completion is not None and completion >= 55.0 and score >= 45.0)
            or (five_second is not None and five_second >= 70.0 and score >= 42.0)
            or (two_second is not None and two_second >= 82.0 and score >= 40.0)
        )
        if high_absolute:
            return True, "high_score"

        profile = self.load_data_feedback_profile(account_name) if hasattr(self, "load_data_feedback_profile") else {}
        avg_score = self._cloud_learning_float(profile.get("avg_score")) or 0.0
        avg_views = self._cloud_learning_float(profile.get("avg_views")) or 0.0
        avg_completion = self._cloud_learning_float(profile.get("avg_completion_rate")) or 0.0
        if avg_views > 0 and views is not None and views >= max(avg_views * 1.8, avg_views + 1500) and score >= max(avg_score + 6.0, 35.0):
            return True, "above_account_views"
        if avg_completion > 0 and completion is not None and completion >= min(avg_completion + 12.0, 95.0) and score >= max(avg_score + 6.0, 35.0):
            return True, "above_account_completion"
        return False, "not_high_enough"

    def schedule_data_feedback_cloud_learning(self, entry, account_name=None):
        if not isinstance(entry, dict):
            return False
        account_name = deps.normalize_data_feedback_account_name(account_name or entry.get("account_name") or "")
        accepted, reason = self.is_data_feedback_cloud_worthy(entry, account_name=account_name)
        if not accepted:
            return False
        payload = self.build_anonymous_data_feedback_cloud_payload(entry, account_name, reason=reason)
        if not payload:
            return False
        queued = self.queue_data_feedback_cloud_learning_payload(payload)
        if not queued:
            return False
        self._append_data_feedback_cloud_log("高表现反馈样本已进入匿名云学习队列。")
        worker = threading.Thread(target=self.try_upload_data_feedback_cloud_learning_queue, name="data-feedback-cloud-learning", daemon=True)
        worker.start()
        return True

    def _load_cloud_learning_license_status(self):
        status = deps.load_license_status() if deps.optional_dep("load_license_status") else {}
        return deps.normalize_license_status(status) if deps.optional_dep("normalize_license_status") else (status if isinstance(status, dict) else {})

    def _safe_get_local_device_id(self):
        try:
            return str(deps.get_local_device_id() if deps.optional_dep("get_local_device_id") else "").strip()
        except Exception:
            return ""

    def _append_data_feedback_cloud_log(self, message, level="INFO"):
        logger = getattr(self, "append_backend_log", None)
        if not callable(logger):
            return
        try:
            logger(message, level=level)
        except Exception:
            pass
