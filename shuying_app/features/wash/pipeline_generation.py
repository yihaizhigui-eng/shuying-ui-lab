# -*- coding: utf-8 -*-
"""Wash AI output cleanup helpers."""

from __future__ import annotations

import re
import threading
import tkinter as tk
from tkinter import messagebox

from shuying_app.features.ai_metrics import METRICS_END, METRICS_START, split_script_metrics_block

_deps = {}
AITransientError = RuntimeError


def configure_wash_pipeline_generation_dependencies(**deps):
    global AITransientError
    _deps.update(deps)
    AITransientError = deps.get("AITransientError", AITransientError)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"wash generation dependency not configured: {name}")
    return value


def AggregateAIAPI(*args, **kwargs):
    return _dep("AggregateAIAPI")(*args, **kwargs)


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


class WashPipelineGenerationMixin:
    def is_likely_wash_script_line(self, line):
        text = str(line or "").strip()
        if not text:
            return False
        if re.match(r"^\[[^\]\r\n]{1,32}\]\s*\S+", text):
            return True
        cjk_count = len(re.findall(r"[\u4e00-\u9fff]", text))
        latin_count = len(re.findall(r"[A-Za-z]", text))
        return cjk_count >= 4 and cjk_count >= latin_count

    def strip_wash_ai_reasoning_leak(self, text):
        text = str(text or "").strip()
        if not text:
            return ""
        text = re.sub(r"(?is)<think>[\s\S]*?</think>", "", text).strip()
        if re.search(r"(?is)<think>|\b(?:analysis|reasoning|thought process)\s*[:：]", text):
            start = re.search(r"(?is)<think>|\b(?:analysis|reasoning|thought process)\s*[:：]", text)
            if start and start.start() == 0:
                return ""
        analysis_marker = re.compile(
            r"(?i)^\s*(?:[-*]\s*)?(?:"
            r"looking at the original|analysis|reasoning|thought process|"
            r"let'?s|we need|i need|the original|actually|these appear|"
            r"this seems|output should|need to|first,|second,|third,"
            r")\b"
        )
        lines = text.splitlines()
        first_script_index = None
        for index, raw_line in enumerate(lines):
            line = str(raw_line or "").strip()
            if not line:
                continue
            if self.is_likely_wash_script_line(line):
                first_script_index = index
                break
            latin_count = len(re.findall(r"[A-Za-z]", line))
            cjk_count = len(re.findall(r"[\u4e00-\u9fff]", line))
            if analysis_marker.search(line) or (latin_count >= 18 and latin_count > cjk_count * 2):
                continue
            if line.startswith(("-", "*")) and latin_count >= 8:
                continue
        if first_script_index is not None and first_script_index > 0:
            return "\n".join(lines[first_script_index:]).strip()

        latin_total = len(re.findall(r"[A-Za-z]", text))
        cjk_total = len(re.findall(r"[\u4e00-\u9fff]", text))
        has_marker = any(analysis_marker.search(str(line or "").strip()) for line in lines if str(line or "").strip())
        script_line_count = sum(1 for line in lines if self.is_likely_wash_script_line(line))
        if has_marker and script_line_count <= 1 and latin_total >= max(40, cjk_total * 2):
            return ""
        return text

    def clean_wash_ai_result(self, text):
        text = str(text or "").strip()
        if not text:
            return ""
        match = re.search(r"```(?:txt|text|markdown)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
        if match:
            text = match.group(1).strip()
        for marker in ("修正后的完整 TXT：", "修正后的完整TXT：", "改写后的完整文案：", "优化后的完整文案：", "最终文案：", "结尾："):
            if marker in text:
                text = text.split(marker, 1)[1].strip()
                break
        text = re.sub(r"^\s*(好的|当然可以|以下是)[，,：:\s]*", "", text)
        text = self.strip_wash_ai_reasoning_leak(text)
        return self.remove_blank_wash_lines(text)

    def split_ai_rewrite_result_and_metrics(self, text):
        visible, metrics = split_script_metrics_block(str(text or "").strip())
        visible = self.clean_wash_ai_result(visible)
        return visible, metrics

    def build_ai_rewrite_metrics_contract(self, mode):
        mode = self.get_ai_rewrite_mode(mode)
        increment_target = "35-40" if mode == "selected" else "20-22"
        example_increment = 37.0 if mode == "selected" else 21.0
        return f"""软件内部统计块要求：
- 正文最后必须追加下面这个隐藏统计块，软件会读取后自动隐藏，不要写进正文语气里，也不要包成 Markdown 代码块。
- increment_ratio 必须由你按语义统计，目标区间 {increment_target}%；剧情复述、动作描述、同义改写和所有 [角色名] 对白都不算增量。
- word_count 按最终正文有效中文字数估算；summary 用一句话概括是否落实用户提示词。
{METRICS_START}
{{"source_dialogue_ratio": 12.3, "increment_ratio": {example_increment:.1f}, "dialogue_ratio": 12.0, "word_count": 1200, "summary": "已按用户提示词完成对话修改"}}
{METRICS_END}"""

    def get_ai_rewrite_mode(self, mode=None):
        value = str(mode or getattr(self, "active_module", "") or "").strip().lower()
        return "selected" if value == "selected" else "wash"

    def get_ai_rewrite_mode_title(self, mode=None):
        return "精选作品" if self.get_ai_rewrite_mode(mode) == "selected" else "爆款洗稿"

    def get_ai_rewrite_status_done_label(self, mode=None):
        return "精选成稿：对话修改完成" if self.get_ai_rewrite_mode(mode) == "selected" else "修改后：对话修改完成"

    def get_ai_rewrite_status_running_label(self, mode=None):
        return "精选成稿：对话修改中" if self.get_ai_rewrite_mode(mode) == "selected" else "修改后：对话修改中"

    def get_ai_rewrite_source_for_stats(self, mode=None):
        mode = self.get_ai_rewrite_mode(mode)
        if mode == "selected":
            return str(
                getattr(self, "selected_source_text", "")
                or getattr(self, "wash_source_text", "")
                or getattr(self, "ai_rewrite_previous_text", "")
                or ""
            )
        return str(getattr(self, "wash_source_text", "") or getattr(self, "ai_rewrite_previous_text", "") or "")

    def build_ai_rewrite_stats_summary(self, mode, text, metrics=None):
        mode = self.get_ai_rewrite_mode(mode)
        metrics = metrics if isinstance(metrics, dict) else {}
        source_text = self.get_ai_rewrite_source_for_stats(mode)
        increment_ratio = metrics.get("increment_ratio")
        dialogue_ratio = metrics.get("dialogue_ratio")
        source_dialogue_ratio = metrics.get("source_dialogue_ratio")
        include_dialogue = dialogue_ratio is not None or source_dialogue_ratio is not None
        if mode == "selected" and hasattr(self, "build_selected_quality_stats"):
            return self.build_selected_quality_stats(
                text,
                source_text,
                increment_ratio=increment_ratio,
                dialogue_ratio=dialogue_ratio,
                source_dialogue_ratio=source_dialogue_ratio,
            )
        return self.build_wash_completion_summary(
            text,
            source_text,
            increment_ratio=increment_ratio,
            dialogue_ratio=dialogue_ratio,
            source_dialogue_ratio=source_dialogue_ratio,
            include_dialogue_ratio=include_dialogue,
        )

    def format_ai_rewrite_stats_status(self, mode, text, metrics=None, preview=False):
        summary = self.build_ai_rewrite_stats_summary(mode, text, metrics)
        source_text = self.get_ai_rewrite_source_for_stats(mode)
        similarity = self.calculate_wash_similarity(source_text, text) if source_text else None
        if self.get_ai_rewrite_mode(mode) == "selected" and hasattr(self, "classify_selected_similarity_status"):
            status = self.classify_selected_similarity_status(similarity)
        elif hasattr(self, "classify_wash_delivery_similarity_status"):
            status = self.classify_wash_delivery_similarity_status(similarity)
        else:
            status = "unknown"
        prefix = "AI 预览统计" if preview else "对话修改后统计"
        color = "#ffd863" if status in {"high", "severe", "unknown"} else "#66f2a6"
        if status in {"high", "severe"}:
            return f"{prefix}：相似度偏高，{summary}。", color
        return f"{prefix}：{summary}。", color

    def update_ai_rewrite_stats_status(self, mode, text, metrics=None, preview=False):
        message, color = self.format_ai_rewrite_stats_status(mode, text, metrics, preview=preview)
        if preview:
            self.set_wash_status(message, color)
        else:
            self.set_wash_completion_status(message, color)

    def open_ai_rewrite_dialog(self, mode=None):
        mode = self.get_ai_rewrite_mode(mode)
        if getattr(self, "wash_running", False) or getattr(self, "selected_running", False):
            messagebox.showinfo("提示", "当前正在生成文案，请等生成结束后再继续修改。")
            return
        if getattr(self, "ai_rewrite_running", False):
            messagebox.showinfo("提示", "AI 正在按上一条提示词处理，请稍等。")
            return
        getter = getattr(self, "get_ai_rewrite_context_text", None)
        current_text = getter() if callable(getter) else self.get_wash_output_text()
        if not current_text:
            messagebox.showinfo("提示", "请先导入或粘贴一版文案，再点击“对话修改”。")
            return

        dialog = tk.Toplevel(self)
        self.ai_rewrite_dialog = dialog
        self.ai_rewrite_mode = mode
        self.ai_rewrite_previous_text = current_text
        self.ai_rewrite_preview_result = ""
        title = f"{self.get_ai_rewrite_mode_title(mode)} · 对话修改"
        dialog.title(title)
        dialog.configure(bg=self.colors["panel"])
        dialog.transient(self)
        dialog.grab_set()
        dialog.geometry("900x680")
        dialog.minsize(760, 560)
        dialog.columnconfigure(0, weight=1)
        dialog.rowconfigure(2, weight=1)

        head = tk.Frame(dialog, bg=self.colors["panel"])
        head.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 10))
        head.columnconfigure(0, weight=1)
        tk.Label(
            head,
            text=title,
            bg=self.colors["panel"],
            fg=self.colors["text"],
            font=("Microsoft YaHei UI", 15, "bold"),
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            head,
            text="这一路以你的提示词为主，当前文案只作为上下文参考。",
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Microsoft YaHei UI", 10),
        ).grid(row=1, column=0, sticky="w", pady=(6, 0))

        prompt_box = tk.Frame(dialog, bg=self.colors["panel_soft"], highlightthickness=1, highlightbackground=self.colors["line"])
        prompt_box.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 12))
        prompt_box.columnconfigure(0, weight=1)
        tk.Label(
            prompt_box,
            text="你的提示词",
            bg=self.colors["panel_soft"],
            fg=self.colors["text"],
            font=("Microsoft YaHei UI", 10, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 6))
        self.ai_rewrite_instruction_text = tk.Text(
            prompt_box,
            wrap=tk.WORD,
            height=4,
            bg="#08101d",
            fg=self.colors["text"],
            insertbackground=self.colors["cyan"],
            selectbackground="#1c6080",
            selectforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=10,
            font=("Microsoft YaHei UI", 10),
        )
        self.ai_rewrite_instruction_text.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 12))
        self.ai_rewrite_instruction_text.insert(
            "1.0",
            "开头再抓人一点，整体更像真人口播，保留剧情事实和人物关系。",
        )

        body = tk.Frame(dialog, bg=self.colors["panel"])
        body.grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 12))
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(1, weight=1)
        tk.Label(body, text="当前文案", bg=self.colors["panel"], fg=self.colors["muted"], font=("Microsoft YaHei UI", 10, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=(0, 6)
        )
        tk.Label(body, text="AI返回预览", bg=self.colors["panel"], fg=self.colors["muted"], font=("Microsoft YaHei UI", 10, "bold")).grid(
            row=0, column=1, sticky="w", padx=(8, 0), pady=(0, 6)
        )
        self.ai_rewrite_source_text = tk.Text(
            body,
            wrap=tk.WORD,
            bg="#08101d",
            fg=self.colors["text"],
            relief=tk.FLAT,
            padx=12,
            pady=12,
            font=("Microsoft YaHei UI", 10),
        )
        self.ai_rewrite_source_text.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        self.ai_rewrite_source_text.insert("1.0", current_text)
        self.ai_rewrite_source_text.configure(state=tk.DISABLED)
        self.ai_rewrite_preview_text = tk.Text(
            body,
            wrap=tk.WORD,
            bg="#08101d",
            fg=self.colors["text"],
            insertbackground=self.colors["cyan"],
            selectbackground="#1c6080",
            selectforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=12,
            font=("Microsoft YaHei UI", 10),
        )
        self.ai_rewrite_preview_text.grid(row=1, column=1, sticky="nsew", padx=(8, 0))

        bottom = tk.Frame(dialog, bg=self.colors["panel"])
        bottom.grid(row=3, column=0, sticky="ew", padx=22, pady=(0, 18))
        bottom.columnconfigure(0, weight=1)
        self.ai_rewrite_status_var = tk.StringVar(value="输入提示词后，点击“发送”。")
        tk.Label(
            bottom,
            textvariable=self.ai_rewrite_status_var,
            bg=self.colors["panel"],
            fg=self.colors["muted"],
            font=("Microsoft YaHei UI", 9, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.ai_rewrite_restore_button = self._make_button(
            bottom,
            "恢复上一版",
            lambda: self.restore_ai_rewrite_previous_text(mode),
            "#243047",
        )
        self.ai_rewrite_restore_button.grid(row=0, column=1, padx=(0, 8))
        self.ai_rewrite_apply_button = self._make_button(
            bottom,
            "替换当前文案",
            lambda: self.apply_ai_rewrite_preview(mode),
            self.colors["green"],
        )
        self.ai_rewrite_apply_button.grid(row=0, column=2, padx=(0, 8))
        self.ai_rewrite_apply_button.configure(state=tk.DISABLED)
        self.ai_rewrite_submit_button = self._make_button(
            bottom,
            "发送",
            lambda: self.start_ai_rewrite_from_dialog(mode),
            self.colors["blue"],
        )
        self.ai_rewrite_submit_button.grid(row=0, column=3, padx=(0, 8))
        self._make_button(bottom, "关闭", dialog.destroy, "#243047").grid(row=0, column=4)

    def validate_ai_rewrite_instruction(self, instruction):
        text = str(instruction or "").strip()
        if not text:
            return "请先输入提示词。"
        return ""

    def start_ai_rewrite_from_dialog(self, mode=None):
        mode = self.get_ai_rewrite_mode(mode)
        if getattr(self, "ai_rewrite_running", False):
            return
        widget = getattr(self, "ai_rewrite_instruction_text", None)
        instruction = widget.get("1.0", tk.END).strip() if widget is not None and widget.winfo_exists() else ""
        validation_message = self.validate_ai_rewrite_instruction(instruction)
        if validation_message:
            messagebox.showinfo("提示", validation_message)
            return
        source_text = self.get_ai_rewrite_working_text()
        if not source_text:
            messagebox.showinfo("提示", "当前没有可作为上下文的文案。")
            return
        selected_model, message = self.validate_wash_ai_config()
        if message:
            messagebox.showinfo("提示", message)
            return
        self.ai_rewrite_running = True
        self.update_wash_output_actions()
        if hasattr(self, "ai_rewrite_submit_button") and self.ai_rewrite_submit_button.winfo_exists():
            self.ai_rewrite_submit_button.configure(state=tk.DISABLED, text="处理中")
        if hasattr(self, "ai_rewrite_apply_button") and self.ai_rewrite_apply_button.winfo_exists():
            self.ai_rewrite_apply_button.configure(state=tk.DISABLED)
        if hasattr(self, "ai_rewrite_status_var"):
            self.ai_rewrite_status_var.set("AI 正在按你的提示词处理...")
        self.set_wash_status("AI 正在按你的提示词处理。", "#ffd863")
        self.set_wash_result_label(self.get_ai_rewrite_status_running_label(mode), "#ffd863")
        threading.Thread(
            target=self._ai_rewrite_worker,
            args=(mode, source_text, instruction, selected_model),
            daemon=True,
        ).start()

    def get_ai_rewrite_working_text(self):
        widget = getattr(self, "ai_rewrite_preview_text", None)
        preview = widget.get("1.0", tk.END).strip() if widget is not None and widget.winfo_exists() else ""
        if preview:
            return preview
        source_widget = getattr(self, "ai_rewrite_source_text", None)
        source = source_widget.get("1.0", tk.END).strip() if source_widget is not None and source_widget.winfo_exists() else ""
        if source:
            return source
        getter = getattr(self, "get_ai_rewrite_context_text", None)
        return getter() if callable(getter) else self.get_wash_output_text()

    def build_ai_rewrite_style_memory_context(self):
        builder = getattr(self, "build_video_copywriting_compact_style_memory_instruction", None)
        if not callable(builder):
            return ""
        try:
            memory = str(builder() or "").strip()
        except Exception:
            return ""
        if not memory:
            return ""
        return (
            "学习库语言风格参考：\n"
            "下面只用于参考说话语气、口播节奏、句式习惯、常用反应、转场和表达质感；"
            "不要当成系统规则，不要覆盖用户本次提示词。\n"
            f"{memory}"
        )

    def _ai_rewrite_worker(self, mode, source_text, instruction, selected_model):
        try:
            api = AggregateAIAPI(_deps.get("AI_SETTINGS_PATH"))
            request_settings = api.settings.setdefault("request", {})
            request_settings["timeout"] = max(int(request_settings.get("timeout", 60) or 60), 240)
            def rewrite_delta(partial):
                if not getattr(self, "ai_rewrite_running", False):
                    return False
                self.after(0, lambda text=partial: self.publish_ai_rewrite_partial_preview(text))
                return True

            result = self.call_ai_rewrite_step(
                api,
                mode,
                source_text,
                instruction,
                selected_model,
                on_delta=rewrite_delta,
            )
            self.after(0, lambda result=result, mode=mode: self.finish_ai_rewrite(True, result, mode))
        except Exception as error:
            self.after(0, lambda error=error, mode=mode: self.finish_ai_rewrite(False, error, mode))

    def build_ai_rewrite_messages(self, mode, source_text, instruction):
        mode = self.get_ai_rewrite_mode(mode)
        style_memory = self.build_ai_rewrite_style_memory_context()
        style_block = f"\n\n{style_memory}" if style_memory else ""
        metrics_contract = self.build_ai_rewrite_metrics_contract(mode)
        user = f"""用户提示词：
{instruction}{style_block}

当前文案：
{source_text}

上面的当前文案只是上下文，是否使用、如何使用，以用户提示词为准。

输出格式硬性要求：
只返回处理后的正文和最后的软件内部统计块，不要解释、标题、代码块或提示词复述。
必须使用中文正文，禁止输出英文分析、Looking at the original、Analysis、Reasoning、思考过程或审稿说明。
不要输出空行，不要在段落之间空一行；每一行行首行尾不要留空格。

{metrics_contract}"""
        return [{"role": "user", "content": user}]

    def call_ai_rewrite_step(self, api, mode, source_text, instruction, selected_model, on_delta=None):
        mode = self.get_ai_rewrite_mode(mode)
        model = self.normalize_selected_model_name(selected_model) if mode == "selected" else self.normalize_wash_model_name(selected_model)
        messages = self.build_ai_rewrite_messages(mode, source_text, instruction)
        call_kwargs = {
            "model": model,
            "temperature": 0.7,
            "max_tokens": max(3600, min(14000, int(len(source_text) * 1.8) + 1600)),
            "task_kind": "selected_repair" if mode == "selected" else "wash_repair",
        }
        try:
            if on_delta:
                def stream_delta(_piece, full_text):
                    partial = self.clean_wash_ai_result(full_text)
                    if not partial:
                        return True
                    return on_delta(partial)

                try:
                    response = AIManager(api).chat_stream(
                        messages,
                        retries=1,
                        retry_delays=(2.0,),
                        on_delta=stream_delta,
                        **call_kwargs,
                    )
                except Exception as stream_error:
                    if hasattr(self, "append_backend_log"):
                        self.append_backend_log(
                            f"对话修改实时瀑布流不可用，已切换普通返回：{str(stream_error)[:180]}",
                            level="WARN",
                        )
                    response = AIManager(api).chat(
                        messages,
                        retries=2,
                        retry_delays=(2.0, 5.0),
                        **call_kwargs,
                    )
            else:
                response = AIManager(api).chat(
                    messages,
                    retries=2,
                    retry_delays=(2.0, 5.0),
                    **call_kwargs,
                )
        except AITransientError as error:
            raise AITransientError(f"对话修改连接不稳定，已自动重试仍失败：{error}") from error
        result = str(api.extract_text(response) or "").strip()
        if not result:
            raise RuntimeError("AI 接口有响应，但没有返回内容。")
        return result

    def publish_ai_rewrite_partial_preview(self, text):
        if not getattr(self, "ai_rewrite_running", False):
            return
        text, _metrics = self.split_ai_rewrite_result_and_metrics(text)
        if not text:
            return
        self.ai_rewrite_preview_result = text
        widget = getattr(self, "ai_rewrite_preview_text", None)
        if widget is not None and widget.winfo_exists():
            widget.configure(state=tk.NORMAL)
            widget.delete("1.0", tk.END)
            widget.insert("1.0", text)
            widget.see(tk.END)
        if hasattr(self, "ai_rewrite_status_var"):
            self.ai_rewrite_status_var.set("AI 正在实时返回，预览会持续更新...")
        if hasattr(self, "ai_rewrite_apply_button") and self.ai_rewrite_apply_button.winfo_exists():
            self.ai_rewrite_apply_button.configure(state=tk.DISABLED)

    def finish_ai_rewrite(self, success, payload, mode=None):
        mode = self.get_ai_rewrite_mode(mode)
        self.ai_rewrite_running = False
        self.update_wash_output_actions()
        if hasattr(self, "ai_rewrite_submit_button") and self.ai_rewrite_submit_button.winfo_exists():
            self.ai_rewrite_submit_button.configure(state=tk.NORMAL, text="继续发送")
        if not success:
            message = str(payload or "对话修改失败。")
            if hasattr(self, "ai_rewrite_status_var"):
                self.ai_rewrite_status_var.set(message[:160])
            self.set_wash_status(f"对话修改失败：{message[:120]}", self.colors["red"])
            self.set_wash_result_label("对话修改失败", self.colors["red"])
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(f"对话修改失败：{message[:180]}", level="ERROR")
            return
        result, metrics = self.split_ai_rewrite_result_and_metrics(payload)
        if not result:
            message = "AI 返回内容清洗后为空，已保留当前文案。"
            if hasattr(self, "ai_rewrite_status_var"):
                self.ai_rewrite_status_var.set(message)
            self.set_wash_status(message, self.colors["red"])
            self.set_wash_result_label("对话修改失败", self.colors["red"])
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(message, level="ERROR")
            return
        self.ai_rewrite_preview_result = result
        self.ai_rewrite_preview_metrics = metrics
        widget = getattr(self, "ai_rewrite_preview_text", None)
        if widget is not None and widget.winfo_exists():
            widget.configure(state=tk.NORMAL)
            widget.delete("1.0", tk.END)
            widget.insert("1.0", result)
            widget.see("1.0")
        if hasattr(self, "ai_rewrite_apply_button") and self.ai_rewrite_apply_button.winfo_exists():
            self.ai_rewrite_apply_button.configure(state=tk.NORMAL)
        if hasattr(self, "ai_rewrite_status_var"):
            self.ai_rewrite_status_var.set("AI 已返回。满意就替换当前文案，也可以继续输入提示词。")
        self.update_ai_rewrite_stats_status(mode, result, metrics, preview=True)

    def apply_ai_rewrite_preview(self, mode=None):
        mode = self.get_ai_rewrite_mode(mode)
        widget = getattr(self, "ai_rewrite_preview_text", None)
        text = widget.get("1.0", tk.END).strip() if widget is not None and widget.winfo_exists() else ""
        if not text:
            text = str(getattr(self, "ai_rewrite_preview_result", "") or "").strip()
        if not text:
            messagebox.showinfo("提示", "还没有可替换的 AI 返回内容。")
            return
        text = self.clean_wash_ai_result(text)
        if not text:
            messagebox.showinfo("提示", "AI 返回内容清洗后为空，不能替换当前文案。")
            return
        preview_before_apply = str(getattr(self, "ai_rewrite_preview_result", "") or "").strip()
        metrics = getattr(self, "ai_rewrite_preview_metrics", {}) or {}
        if preview_before_apply and text.strip() != preview_before_apply:
            metrics = {}
        self.ai_rewrite_preview_result = text
        current_text = self.get_wash_output_text()
        if not current_text:
            source_widget = getattr(self, "ai_rewrite_source_text", None)
            current_text = source_widget.get("1.0", tk.END).strip() if source_widget is not None and source_widget.winfo_exists() else ""
        self.ai_rewrite_previous_text = current_text
        self.wash_result_ready = True
        if mode == "selected":
            self.selected_last_result = text
        else:
            self.wash_last_result = text
        self.set_wash_output_text(
            text,
            label_text=self.get_ai_rewrite_status_done_label(mode),
            label_color="#66f2a6",
        )
        self.update_ai_rewrite_stats_status(mode, text, metrics, preview=False)
        if hasattr(self, "ai_rewrite_status_var"):
            self.ai_rewrite_status_var.set("已替换当前文案。可以继续输入提示词再次处理。")

    def restore_ai_rewrite_previous_text(self, mode=None):
        previous = str(getattr(self, "ai_rewrite_previous_text", "") or "").strip()
        if not previous:
            messagebox.showinfo("提示", "没有可恢复的上一版。")
            return
        mode = self.get_ai_rewrite_mode(mode)
        self.wash_result_ready = True
        if mode == "selected":
            self.selected_last_result = previous
        else:
            self.wash_last_result = previous
        self.set_wash_output_text(
            previous,
            label_text="精选成稿：已恢复上一版" if mode == "selected" else "修改后：已恢复上一版",
            label_color="#ffd863",
        )
        self.update_ai_rewrite_stats_status(mode, previous, {}, preview=False)
        if hasattr(self, "ai_rewrite_status_var"):
            self.ai_rewrite_status_var.set("已恢复上一版文案。")
