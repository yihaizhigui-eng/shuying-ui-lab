# -*- coding: utf-8 -*-
"""Upload worker for queued anonymous data feedback cloud learning samples."""

from __future__ import annotations

from datetime import datetime

from shuying_app.features.data_feedback import cloud_learning_deps as deps


class DataFeedbackCloudLearningUploadMixin:
    def try_upload_data_feedback_cloud_learning_queue(self):
        if getattr(self, "_data_feedback_cloud_learning_uploading", False):
            return False
        self._data_feedback_cloud_learning_uploading = True
        try:
            queue = self.load_data_feedback_cloud_learning_queue()
            pending = [item for item in queue.get("pending", []) if isinstance(item, dict)]
            if not pending:
                return True
            status = self._load_cloud_learning_license_status()
            token = str(status.get("access_token") or "").strip()
            if not token:
                return False
            batch = pending[:deps.CLOUD_LEARNING_MAX_BATCH]
            request_payload = {
                "version": 1,
                "client": "shuying_desktop",
                "event": "anonymous_high_performance_feedback",
                "sent_at": datetime.now().isoformat(timespec="seconds"),
                "samples": batch,
            }
            deps.call_auth_server("POST", deps.CLOUD_LEARNING_ENDPOINT, request_payload, token=token, timeout=10)
            uploaded = list(queue.get("uploaded_digests") or [])
            uploaded_set = set(uploaded)
            sent_digests = {str(item.get("script_digest") or item.get("sample_id") or "").strip() for item in batch}
            sent_digests.discard("")
            for digest in sent_digests:
                if digest not in uploaded_set:
                    uploaded.append(digest)
                    uploaded_set.add(digest)
            queue["pending"] = [
                item for item in pending if str(item.get("script_digest") or item.get("sample_id") or "").strip() not in sent_digests
            ]
            queue["uploaded_digests"] = uploaded[-300:]
            self.save_data_feedback_cloud_learning_queue(queue)
            self._append_data_feedback_cloud_log(f"匿名云学习同步完成：{len(sent_digests)} 条。")
            return True
        except Exception as error:
            self._append_data_feedback_cloud_log(f"匿名云学习暂未同步，已保留队列等待下次自动补传：{error}", level="WARN")
            return False
        finally:
            self._data_feedback_cloud_learning_uploading = False
