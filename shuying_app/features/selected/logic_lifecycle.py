# -*- coding: utf-8 -*-
"""Selected-script lifecycle, validation, and finish handling."""

from __future__ import annotations

import re
import threading
import tkinter as tk
from tkinter import messagebox

from shuying_app.features.opening_strategy_memory import record_opening_strategy
from shuying_app.features.script_workspace.length_target import build_length_target_context

_deps = {}


def configure_selected_logic_lifecycle_dependencies(**deps):
    _deps.update(deps)
    globals().update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"selected logic dependency not configured: {name}")
    return value


class SelectedLogicLifecycleMixin:
    def set_selected_running_state(self, running):
        if hasattr(self, "selected_run_button") and self.selected_run_button.winfo_exists():
            self.selected_run_button.configure(state=tk.DISABLED if running else tk.NORMAL, text="生成中..." if running else "重新生成")
        if hasattr(self, "selected_stop_button") and self.selected_stop_button.winfo_exists():
            self.selected_stop_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        if hasattr(self, "update_selected_supplement_controls"):
            self.update_selected_supplement_controls()
        elif hasattr(self, "selected_opening_style_menu") and self.selected_opening_style_menu.winfo_exists():
            self.selected_opening_style_menu.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.set_wash_activity_progress(running)
        if hasattr(self, "update_wash_output_actions"):
            self.update_wash_output_actions()

    def validate_selected_required_fields(self):
        if self.presenter_name.get().strip():
            return ""
        if hasattr(self, "presenter_entry") and self.presenter_entry.winfo_exists():
            self.presenter_entry.focus_set()
        return "请先填写个人 IP / 署名，生成时会合并到精选开头。"

    def start_selected_generation(self):
        if self.selected_running:
            return
        if not hasattr(self, "editor") or not self.editor.winfo_exists():
            return

        required_message = self.validate_selected_required_fields()
        if required_message:
            messagebox.showinfo("提示", required_message)
            return

        script = self.get_script()
        if not script:
            messagebox.showinfo("提示", "请先导入 TXT 文案，或在左侧粘贴普通解说文案。")
            return

        selected_model, message = self.validate_wash_ai_config()
        if message:
            messagebox.showinfo("提示", message)
            return

        if self.has_exportable_wash_result() and hasattr(self, "record_style_memory_weak_negative"):
            try:
                self.record_style_memory_weak_negative(
                    "精选快速重生成",
                    self.get_wash_output_text(),
                    context={
                        "movie_name": self.get_movie_name(),
                        "presenter_name": self.get_presenter_name(),
                        "mode": "selected",
                        "model": selected_model,
                    },
                    reason="regenerate",
                )
            except Exception as error:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"学习库精选重生成弱反馈记录失败：{error}", level="WARN")

        script = self.normalize_selected_dialogue_format(script)
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", script)
        self.editor.edit_modified(False)
        self.refresh_all()

        presenter_context = self.get_presenter_context()
        supplement_opening_var = getattr(self, "selected_supplement_opening_var", None)
        supplement_ending_var = getattr(self, "selected_supplement_ending_var", None)
        tv_ending_var = getattr(self, "selected_tv_ending_var", None)
        supplement_opening = bool(supplement_opening_var.get()) if supplement_opening_var is not None else False
        supplement_ending = bool(supplement_ending_var.get()) if supplement_ending_var is not None else False
        tv_ending = bool(tv_ending_var.get()) if tv_ending_var is not None else False
        if tv_ending and supplement_ending:
            supplement_ending = False
            supplement_ending_var.set(False)
        opening_style = ""
        if supplement_opening and hasattr(self, "selected_opening_style_var"):
            opening_style = str(self.selected_opening_style_var.get() or "").strip()
            if opening_style == "自动选择":
                opening_style = ""
        context = {
            "movie_name": self.movie_name.get().strip() or "这部作品",
            "reference_link": self.get_reference_link(),
            "supplement_opening": supplement_opening,
            "supplement_ending": supplement_ending,
            "tv_ending": tv_ending,
            "opening_style": opening_style,
            **presenter_context,
        }
        context.update(build_length_target_context(self, "selected", script))
        self.selected_task_id += 1
        task_id = self.selected_task_id
        self.selected_cancel_requested = False
        self.selected_running = True
        self.clear_wash_completion_status()
        self.selected_last_result = ""
        self.selected_generated_body_text = ""
        self.selected_tv_ending_text = ""
        self.selected_source_text = script
        self.wash_last_result = ""
        self.wash_result_ready = False
        self.clear_wash_output("精选成稿：开始生成")
        self.set_selected_running_state(True)
        if supplement_opening:
            self.set_wash_status("开始生成精选文案：正在规划补开头与剧情正文。", "#ffd863")
        else:
            self.set_wash_status("开始生成精选文案：按原稿结构洗稿，不补开头。", "#ffd863")

        threading.Thread(
            target=self._selected_pipeline_worker,
            args=(task_id, script, selected_model, context),
            daemon=True,
        ).start()

    def stop_selected_generation(self):
        if not self.selected_running:
            return
        runtime = getattr(self, "agent_runtime", None)
        if runtime is not None:
            try:
                runtime.cancel_component_task("selected", self.selected_task_id)
            except Exception:
                pass
        self.selected_cancel_requested = True
        self.selected_task_id += 1
        self.selected_running = False
        self.clear_wash_completion_status()
        self.wash_result_ready = False
        self.update_wash_output_actions()
        self.set_selected_running_state(False)
        self.set_wash_status("已停止生成。", self.colors["muted"])
        self.set_wash_result_label("精选成稿：已停止", self.colors["muted"])
        if hasattr(self, "update_selected_generated_stats"):
            self.update_selected_generated_stats(state="error")

    def is_selected_task_cancelled(self, task_id):
        runtime = getattr(self, "agent_runtime", None)
        agent_cancelled = bool(
            runtime is not None
            and runtime.is_component_task_cancelled("selected", task_id)
        )
        return self.selected_cancel_requested or task_id != self.selected_task_id or agent_cancelled

    def publish_selected_partial_output(self, task_id, text, status="精选成稿：实时生成中"):
        if self.is_selected_task_cancelled(task_id):
            return
        self.selected_last_result = str(text or "").strip()
        self.set_wash_output_text(self.selected_last_result, label_text=status, label_color="#ffd863")

    def build_selected_quality_stats(
        self,
        source_text,
        result_text,
        increment_ratio=None,
        dialogue_ratio=None,
        source_dialogue_ratio=None,
    ):
        return self.build_wash_completion_summary(
            result_text,
            source_text=source_text,
            increment_ratio=increment_ratio,
            dialogue_ratio=dialogue_ratio,
            source_dialogue_ratio=source_dialogue_ratio,
            include_dialogue_ratio=True,
        )

    def classify_selected_similarity_status(self, similarity):
        if similarity is None:
            return "unknown"
        try:
            value = float(similarity)
        except (TypeError, ValueError):
            return "unknown"
        limit = self.get_selected_similarity_limit() if hasattr(self, "get_selected_similarity_limit") else WASH_SIMILARITY_LIMIT
        if value < limit:
            return "passed"
        if value < 50:
            return "minor"
        if value < 70:
            return "high"
        return "severe"

    def classify_selected_ending_status(self, reason):
        text = str(reason or "").strip()
        if not text:
            return "passed"
        severe_markers = (
            "成稿为空",
            "没有交代故事结局",
            "出现内部提示词术语",
            "公式化总结句",
        )
        if any(marker in text for marker in severe_markers):
            return "high"
        return "minor"

    def finish_selected_pipeline(self, success, payload, task_id=None):
        if task_id is not None and task_id != self.selected_task_id:
            return
        runtime = getattr(self, "agent_runtime", None)
        if runtime is not None and task_id is not None:
            try:
                runtime.finish_component_task("selected", task_id, success, payload)
            except Exception as error:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"总Agent记录精选结果失败：{str(error)[:180]}", level="WARN")
        self.selected_running = False
        self.selected_cancel_requested = False
        self.set_selected_running_state(False)
        if not success:
            self.clear_wash_completion_status()
            self.wash_result_ready = False
            self.update_wash_output_actions()
            self.set_wash_status(f"生成失败：{str(payload)[:120]}", self.colors["red"])
            self.set_wash_result_label("精选成稿：生成失败", self.colors["red"])
            if hasattr(self, "update_selected_generated_stats"):
                self.update_selected_generated_stats(state="error")
            return

        text = self.normalize_voiceover_numbers(str(payload.get("text", "") if isinstance(payload, dict) else payload).strip())
        if hasattr(self, "normalize_wash_natural_sentence_lines"):
            text = self.normalize_wash_natural_sentence_lines(text)
        if isinstance(payload, dict):
            self.selected_generated_body_text = str(payload.get("body_text") or text).strip()
            self.selected_tv_ending_text = str(payload.get("tv_ending_text") or "").strip()
        source_text = payload.get("source_text", "") if isinstance(payload, dict) else self.selected_source_text
        increment_ratio = payload.get("increment_ratio") if isinstance(payload, dict) else None
        dialogue_ratio = payload.get("dialogue_ratio") if isinstance(payload, dict) else None
        source_dialogue_ratio = payload.get("source_dialogue_ratio") if isinstance(payload, dict) else None
        similarity = payload.get("similarity") if isinstance(payload, dict) else None
        increment_ratio = self.resolve_wash_increment_ratio(text, increment_ratio)
        dialogue_ratio = self.resolve_wash_dialogue_ratio(text, dialogue_ratio)
        source_dialogue_ratio = self.resolve_wash_dialogue_ratio(source_text, source_dialogue_ratio)
        if similarity is None:
            similarity = self.calculate_wash_similarity(source_text, text)
        auto_repair_rounds = int(payload.get("auto_repair_rounds") or 0) if isinstance(payload, dict) else 0
        ending_repaired = bool(payload.get("ending_repair_applied")) if isinstance(payload, dict) else False
        ending_issue = str(payload.get("ending_repair_reason") or "").strip() if isinstance(payload, dict) else ""
        increment_repaired = bool(payload.get("increment_repair_applied")) if isinstance(payload, dict) else False
        increment_issue = str(payload.get("increment_repair_reason") or "").strip() if isinstance(payload, dict) else ""
        length_issue = str(payload.get("length_issue") or "").strip() if isinstance(payload, dict) else ""
        self.selected_last_result = text
        quality_stats = self.build_selected_quality_stats(
            source_text,
            text,
            increment_ratio,
            dialogue_ratio,
            source_dialogue_ratio,
        )
        result_label = f"精选成稿：{quality_stats}" if quality_stats else "精选成稿：处理完成"

        status = self.classify_selected_similarity_status(similarity)
        increment_value = None
        try:
            increment_value = float(increment_ratio)
        except (TypeError, ValueError):
            increment_value = None
        if increment_value is None:
            increment_status = "unknown"
        elif 35 <= increment_value <= 40:
            increment_status = "passed"
        elif 32 <= increment_value <= 43:
            increment_status = "minor"
        else:
            increment_status = "high"
        ending_status = self.classify_selected_ending_status(ending_issue)
        label_color = "#66f2a6"
        completion_color = "#66f2a6"
        exportable = True
        if length_issue:
            label_color = completion_color = "#ffd863"
            completion_text = (
                f"质检提醒：{quality_stats}。{length_issue[:120]}。"
                "文案已正常展示，可导出使用。"
            )
        elif ending_status == "high":
            label_color = completion_color = "#ffd863"
            completion_text = (
                f"质检提醒：{quality_stats}。结尾/完整度需要人工复核：{ending_issue[:120]}。"
                "文案已正常展示，可导出使用。"
            )
        elif status in {"high", "severe"}:
            label_color = completion_color = "#ffd863"
            completion_text = (
                f"质检提醒：{quality_stats}。相似度偏高，文案已正常展示，可导出使用。"
            )
        elif increment_status == "unknown":
            label_color = completion_color = "#ffd863"
            completion_text = (
                f"已生成：{quality_stats}。模型未返回增量占比统计块，正文已正常展示，可导出使用。"
            )
        elif increment_status == "high":
            label_color = completion_color = "#ffd863"
            detail = "增量占比明显偏离 35%-40%"
            if increment_issue:
                detail = f"{detail}，{increment_issue[:80]}"
            completion_text = (
                f"质检提醒：{quality_stats}。{detail}。文案已正常展示，可导出使用。"
            )
        elif ending_status == "minor":
            label_color = completion_color = "#ffd863"
            completion_text = f"轻微偏差：{quality_stats}。结尾结构有小问题：{ending_issue[:120]}。可导出使用，交付前建议人工微调。"
        elif increment_status == "minor":
            label_color = completion_color = "#ffd863"
            completion_text = (
                f"轻微偏差：{quality_stats}。精选作品（签约前）建议增量占比 35%-40%，当前接近目标，可导出使用，也可以点重新生成。"
            )
        elif status == "minor":
            label_color = completion_color = "#ffd863"
            completion_text = (
                f"轻微超标：{quality_stats}。相似度略高，可导出使用，也可以点重新生成。"
            )
        elif status == "unknown":
            label_color = completion_color = "#ffd863"
            completion_text = f"质检提醒：{quality_stats}。相似度未稳定获取，文案已正常展示，可导出使用。"
        else:
            completion_text = f"已达标：{quality_stats}。"

        self.wash_result_ready = True
        self.set_wash_output_text(text, label_text=result_label, label_color=label_color)
        if hasattr(self, "update_selected_generated_stats"):
            self.update_selected_generated_stats(text, state="done")
        summary = quality_stats or self.build_wash_completion_summary(
            text,
            source_text=source_text,
            increment_ratio=increment_ratio,
            dialogue_ratio=dialogue_ratio,
            source_dialogue_ratio=source_dialogue_ratio,
            include_dialogue_ratio=True,
        )
        if not completion_text:
            completion_text = f"处理完成：{summary}"
        self.set_wash_completion_status(completion_text, completion_color)
        self.record_style_memory_ai_generated_text(
            "精选作品",
            text,
            context={"movie_name": self.get_movie_name(), "presenter_name": self.get_presenter_name()},
        )
        if exportable:
            should_record_opening_strategy = bool(payload.get("supplement_opening")) if isinstance(payload, dict) else False
            if should_record_opening_strategy:
                try:
                    record_opening_strategy(
                        "selected",
                        text,
                        movie_name=self.get_movie_name(),
                        presenter_name=self.get_presenter_name(),
                    )
                except Exception as error:
                    if hasattr(self, "append_backend_log"):
                        self.append_backend_log(f"精选开头策略记忆写入失败：{error}", level="WARN")
