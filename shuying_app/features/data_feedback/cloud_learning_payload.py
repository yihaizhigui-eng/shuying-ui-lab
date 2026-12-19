# -*- coding: utf-8 -*-
"""Anonymous payload building and sanitizing for data feedback cloud learning."""

from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime

from shuying_app.features.data_feedback import cloud_learning_deps as deps


class DataFeedbackCloudLearningPayloadMixin:
    def build_anonymous_data_feedback_cloud_payload(self, entry, account_name=None, reason=""):
        if not isinstance(entry, dict):
            return {}
        script = self.sanitize_data_feedback_cloud_text(entry.get("script") or "")
        if not script:
            return {}
        device_hash = self._cloud_learning_hash(self._safe_get_local_device_id())
        account_hash = self._cloud_learning_hash(f"{device_hash}|{deps.normalize_data_feedback_account_name(account_name or '')}")
        structure = self.build_data_feedback_script_structure(script)
        return {
            "sample_id": str(entry.get("id") or entry.get("script_digest") or "").strip(),
            "script_digest": str(entry.get("script_digest") or self.get_data_feedback_digest(script)).strip(),
            "collected_at": datetime.now().isoformat(timespec="seconds"),
            "reason": str(reason or "").strip(),
            "device_hash": device_hash,
            "account_hash": account_hash,
            "source": str(entry.get("source") or "").strip(),
            "movie_name_hash": self._cloud_learning_hash(entry.get("movie_name") or ""),
            "data_age": str(entry.get("data_age") or "").strip(),
            "data_age_detail": self.sanitize_data_feedback_cloud_text(entry.get("data_age_detail") or "")[:80],
            "score": self._cloud_learning_float(entry.get("score")),
            "metrics": {
                "follower_count": self._cloud_learning_float(entry.get("follower_count")),
                "view_follower_ratio": self._cloud_learning_float(entry.get("view_follower_ratio")),
                "views": self._cloud_learning_float(entry.get("views")),
                "completion_rate": self._cloud_learning_float(entry.get("completion_rate")),
                "five_second_completion_rate": self._cloud_learning_float(entry.get("five_second_completion_rate")),
                "two_second_completion_rate": self._cloud_learning_float(entry.get("two_second_completion_rate")),
                "avg_watch_seconds": self._cloud_learning_float(entry.get("avg_watch_seconds")),
                "likes": self._cloud_learning_float(entry.get("likes")),
                "comments": self._cloud_learning_float(entry.get("comments")),
                "shares": self._cloud_learning_float(entry.get("shares")),
                "favorites": self._cloud_learning_float(entry.get("favorites")),
                "follows": self._cloud_learning_float(entry.get("follows")),
            },
            "script_features": {
                "char_count": self._cloud_learning_float(entry.get("char_count")),
                "line_count": self._cloud_learning_float(entry.get("line_count")),
                "dialogue_line_count": self._cloud_learning_float(entry.get("dialogue_line_count")),
                "increment_line_count": self._cloud_learning_float(entry.get("increment_line_count")),
                "dialogue_ratio": self._cloud_learning_float(entry.get("dialogue_ratio")),
            },
            "script_structure": structure,
        }

    def build_data_feedback_script_structure(self, script):
        lines = [line.strip() for line in str(script or "").splitlines() if line.strip()]
        dialogue_flags = [bool(re.match(r"^\[[^\]]{1,18}\].+", line)) for line in lines]
        sample_lines = self._sample_cloud_learning_lines(lines)
        return {
            "line_count": len(lines),
            "paragraph_count": len([block for block in re.split(r"\n\s*\n+", str(script or "")) if block.strip()]),
            "dialogue_positions": [index for index, flag in enumerate(dialogue_flags[:240]) if flag],
            "line_type_sequence": ["dialogue" if flag else "narration" for flag in dialogue_flags[:180]],
            "opening_samples": sample_lines.get("opening", []),
            "middle_samples": sample_lines.get("middle", []),
            "ending_samples": sample_lines.get("ending", []),
            "avg_line_chars": round(sum(len(line) for line in lines) / max(len(lines), 1), 2),
        }

    def sanitize_data_feedback_cloud_text(self, text):
        text = str(text or "")
        if not text:
            return ""
        replacements = [
            (r"sk-[A-Za-z0-9_\-]{12,}", "[已脱敏令牌]"),
            (r"(?i)(api[_-]?key|secret|token|authorization|bearer)\s*[:=]\s*[^\s，。；;]{6,}", "[已脱敏密钥]"),
            (r"(?i)(password|passwd|pwd|密码)\s*[:=：]\s*[^\s，。；;]{2,}", "[已脱敏密码]"),
            (r"[A-Za-z]:\\[^\n\r\t，。；;]{2,}", "[已脱敏本地路径]"),
            (r"\\\\[^\n\r\t，。；;]{2,}", "[已脱敏本地路径]"),
            (r"https?://[^\s，。；;]+", "[已脱敏链接]"),
            (r"[\w.\-+%]+@[\w.\-]+\.[A-Za-z]{2,}", "[已脱敏邮箱]"),
            (r"(?<!\d)1[3-9]\d{9}(?!\d)", "[已脱敏手机号]"),
            (r"(?i)(access[_-]?key|secret[_-]?key|bucket|tos|oss|cos)\s*[:=：]\s*[^\s，。；;]{3,}", "[已脱敏存储配置]"),
        ]
        for pattern, repl in replacements:
            text = re.sub(pattern, repl, text)
        return text.strip()

    def _sample_cloud_learning_lines(self, lines):
        cleaned = [self.sanitize_data_feedback_cloud_text(line)[:180] for line in lines if line.strip()]
        if not cleaned:
            return {"opening": [], "middle": [], "ending": []}
        midpoint = max(len(cleaned) // 2 - 2, 0)
        return {
            "opening": cleaned[:4],
            "middle": cleaned[midpoint: midpoint + 4],
            "ending": cleaned[-4:],
        }

    def _cloud_learning_float(self, value):
        try:
            if value is None or value == "":
                return None
            return round(float(value), 4)
        except (TypeError, ValueError):
            return None

    def _cloud_learning_hash(self, value):
        value = str(value or "").strip()
        if not value:
            value = f"anonymous-{time.time_ns()}"
        return hashlib.sha256(value.encode("utf-8", errors="ignore")).hexdigest()[:32]
