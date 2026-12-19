# -*- coding: utf-8 -*-
"""Video copywriting chat prompt construction and completion handling."""

from __future__ import annotations

_deps = {}
VIDEO_COPYWRITING_CHAT_MEMORY_TURNS = 20


def configure_video_copywriting_chat_messages_dependencies(**deps):
    global VIDEO_COPYWRITING_CHAT_MEMORY_TURNS
    _deps.update(deps)
    VIDEO_COPYWRITING_CHAT_MEMORY_TURNS = deps.get(
        "VIDEO_COPYWRITING_CHAT_MEMORY_TURNS",
        VIDEO_COPYWRITING_CHAT_MEMORY_TURNS,
    )


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video copywriting chat workflow dependency not configured: {name}")
    return value


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


class VideoCopywritingChatMessagesMixin:
    def record_video_copywriting_ai_fingerprint(self, text, context=None, used_model="", source="视频文案AI生成稿"):
        value = str(text or "").strip()
        recorder = getattr(self, "record_style_memory_ai_generated_text", None)
        if not callable(recorder) or not value:
            return False
        context = context if isinstance(context, dict) else {}
        try:
            return bool(
                recorder(
                    source,
                    value,
                    context={
                        "movie_name": str(context.get("movie_name") or "").strip(),
                        "model": str(used_model or "").strip(),
                    },
                )
            )
        except Exception as error:
            self.append_backend_log(f"AI 成稿防回流指纹记录失败：{error}", level="WARN")
            return False

    def finish_video_copywriting_chat(self, task_id, success, payload, user_text="", used_model=""):
        if task_id != self.video_copywriting_chat_task_id:
            return
        context = getattr(self, "video_copywriting_active_chat_context", {})
        if not isinstance(context, dict):
            context = {}
        runtime = getattr(self, "agent_runtime", None)
        if runtime is not None:
            try:
                if self.is_video_copywriting_chat_cancelled(task_id):
                    runtime.cancel_component_task("video_copywriting", task_id)
                else:
                    agent_payload = payload
                    quality_payload = context.get("agent_quality_payload")
                    if success and isinstance(quality_payload, dict):
                        agent_payload = dict(quality_payload)
                        agent_payload.setdefault("text", str(payload or "").strip())
                    runtime.finish_component_task("video_copywriting", task_id, success, agent_payload)
            except Exception as error:
                self.append_backend_log(f"总Agent记录视频文案结果失败：{str(error)[:180]}", level="WARN")
        realtime_job = getattr(self, "video_copywriting_realtime_draft_job", None)
        if realtime_job:
            try:
                self.after_cancel(realtime_job)
            except Exception:
                pass
        pending_generated_text = self.get_video_copywriting_pending_reply_text().strip()
        self.video_copywriting_realtime_draft_job = None
        self.video_copywriting_pending_realtime_draft = None
        self.video_copywriting_chat_running = False
        if self.is_video_copywriting_chat_cancelled(task_id):
            self.record_video_copywriting_ai_fingerprint(
                pending_generated_text,
                context=context,
                used_model=used_model,
                source="视频文案AI未完成稿",
            )
            self.clear_video_copywriting_pending_reply()
            if not self.get_video_copywriting_pending_reply_text().strip():
                self.append_video_copywriting_message("assistant", "已终止生成。")
            self.video_copywriting_chat_cancel_requested = False
            self.set_video_copywriting_status("已终止生成", "#ffd863")
            self.refresh_video_copywriting_video_state()
            return
        if success:
            result = str(payload or "").strip()
            self.record_video_copywriting_ai_fingerprint(result, context=context, used_model=used_model)
            if hasattr(self, "log_video_copywriting_scene_bridge_warnings"):
                try:
                    self.log_video_copywriting_scene_bridge_warnings(result, context)
                except Exception as error:
                    self.append_backend_log(f"场景桥接本地检测失败，已跳过：{error}", level="WARN")
            if hasattr(self, "log_video_copywriting_increment_placement_warnings"):
                try:
                    self.log_video_copywriting_increment_placement_warnings(result)
                except Exception as error:
                    self.append_backend_log(f"增量落点本地检测失败，已跳过：{error}", level="WARN")
            self.add_video_copywriting_memory_turn(user_text, result)
            self.video_copywriting_last_script = result
            model_metrics = context.get("agent_ai_metrics") if isinstance(context.get("agent_ai_metrics"), dict) else {}
            model_increment_ratio = model_metrics.get("increment_ratio")
            self.calculate_video_copywriting_increment_ratio_async(
                result,
                estimated_ratio=model_increment_ratio,
            )
            if hasattr(self, "schedule_video_copywriting_edit_budget_map"):
                try:
                    self.schedule_video_copywriting_edit_budget_map(self.video_copywriting_last_script, context)
                except Exception as error:
                    self.append_backend_log(f"剪辑辅助启动失败：{error}", level="WARN")
            if self.video_copywriting_messages and self.video_copywriting_messages[-1].get("role") == "assistant_pending":
                self.video_copywriting_messages[-1] = {"role": "assistant", "content": result}
                self.render_video_copywriting_messages()
            else:
                self.append_video_copywriting_message("assistant", result)
            self.clear_video_copywriting_pending_reply()
            if self.get_video_copywriting_memory_turn_count() >= VIDEO_COPYWRITING_CHAT_MEMORY_TURNS:
                self.set_video_copywriting_status("已达到 20 轮，请新建对话", "#ffd863")
            elif used_model:
                self.set_video_copywriting_status(f"回复完成 · {used_model}", "#66f2a6")
            else:
                self.set_video_copywriting_status("回复完成", "#66f2a6")
        else:
            issue = self.describe_video_copywriting_ai_issue(payload, "接口临时波动，暂未生成可用内容。")
            self.record_video_copywriting_ai_fingerprint(
                pending_generated_text,
                context=context,
                used_model=used_model,
                source="视频文案AI未完成稿",
            )
            self.clear_video_copywriting_pending_reply()
            self.append_backend_log(
                f"述影式文案请求失败，已丢弃未完成草稿，上一版成功文案继续保留：{redact_ai_secret(str(payload))[:240]}",
                level="ERROR",
            )
            self.append_video_copywriting_message("assistant", f"生成失败：{issue}\n\n请重新发送要求后再生成。")
            self.set_video_copywriting_status("生成失败，请重新发送要求后再试", "#ffd863")
        self.refresh_video_copywriting_increment_ratio_label()
        self.update_video_copywriting_export_button_state()
        self.refresh_video_copywriting_video_state()
