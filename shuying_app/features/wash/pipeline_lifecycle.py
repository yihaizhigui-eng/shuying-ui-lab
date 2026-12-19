# -*- coding: utf-8 -*-
"""Wash pipeline validation, task lifecycle, and main worker helpers."""

from __future__ import annotations

import concurrent.futures
import json
import re
import threading
import traceback
import tkinter as tk
from tkinter import messagebox

from shuying_app.features.script_workspace.ending_contract import count_ending_chars, get_ending_contract
from shuying_app.features.script_workspace.length_target import build_length_target_context, resolve_length_target_context
from shuying_app.features.script_workspace.movie_ending import compose_movie_ending, generate_movie_ending
from shuying_app.features.script_workspace.opening_contract import (
    build_reserved_body_context,
    compose_opening_body,
    generate_contract_opening,
    strip_independent_opening_from_delivery,
)
from shuying_app.features.script_workspace.tv_ending import compose_tv_ending, generate_tv_ending
from shuying_app.features.wash import pipeline_lifecycle_config as _config
from shuying_app.features.wash.pipeline_lifecycle_config import (
    AIManager,
    AggregateAIAPI,
    configure_wash_pipeline_lifecycle_dependencies,
    is_retryable_ai_error,
    redact_ai_secret,
)


def _dep(name):
    return _config.dep(name)


def __getattr__(name):
    if name in {"AI_SETTINGS_PATH", "WASH_SIMILARITY_LIMIT", "WASH_SIMILARITY_REPAIR_TARGET", "AITransientError"}:
        return getattr(_config, name)
    raise AttributeError(name)


class WashPipelineLifecycleMixin:
    def get_wash_quality_hard_issues(self, report):
        if report is None:
            return []
        return [issue for issue in getattr(report, "issues", []) if getattr(issue, "severity", "") == "error"]

    def get_wash_quality_delivery_issues(self, report):
        if report is None:
            return []
        delivery_issues = []
        for issue in getattr(report, "issues", []) or []:
            code = str(getattr(issue, "code", "") or "").strip()
            severity = str(getattr(issue, "severity", "") or "").strip()
            if severity == "error" or code == "word_count":
                delivery_issues.append(issue)
        return delivery_issues

    def merge_wash_quality_hard_issues_into_payload(self, payload, hard_issues):
        if not isinstance(payload, dict) or not hard_issues:
            return payload
        messages = []
        codes = []
        for issue in hard_issues:
            code = str(getattr(issue, "code", "") or "").strip()
            message = str(getattr(issue, "message", "") or "").strip()
            if code and code not in codes:
                codes.append(code)
            if message and message not in messages:
                messages.append(message)
        payload["quality_delivery_warning"] = True
        payload["quality_issue_codes"] = codes
        payload["quality_issue_messages"] = messages
        if "word_count" in codes and not str(payload.get("length_issue") or "").strip():
            current = int(payload.get("effective_word_count") or payload.get("word_count") or 0)
            word_issue_text = "；".join(messages)
            word_is_over = bool(re.search(r"(超出|超过|偏多|上限)", word_issue_text)) and not re.search(
                r"(不足|低于|少于|下限)",
                word_issue_text,
            )
            if word_is_over:
                payload["length_issue"] = f"字数略超出目标：当前 {current} 字，文案已正常展示，可导出使用。"
            else:
                payload["length_issue"] = f"字数未完全达标：当前 {current} 字，建议重新生成一次补足。"
        return payload

    def normalize_wash_pipeline_text_for_delivery(self, text, context=None):
        current = self.normalize_increment_blocks_away_from_dialogue(
            self.normalize_wash_increment_line_breaks(text)
        )
        current = self.strip_increment_labels_for_display(current)
        current = self.normalize_voiceover_numbers(current)
        current = self.normalize_movie_rating_claims(current, (context or {}).get("rating_context"))
        if hasattr(self, "normalize_wash_natural_sentence_lines"):
            current = self.normalize_wash_natural_sentence_lines(current)
        return current

    def build_wash_pipeline_length_context(self, source_text, context=None):
        length_context = dict(context or {})
        length_context["wash_full_source_chars"] = self.count_wash_text_chars(source_text)
        return length_context

    def repair_wash_delivery_length_after_independent_ending_if_needed(
        self,
        api,
        task_id,
        source_text,
        body_text,
        ending_text,
        selected_model,
        context,
        compose_ending,
        label,
    ):
        body = str(body_text or "").strip()
        ending = str(ending_text or "").strip()
        delivery = compose_ending(body, ending) if ending else body
        delivery_context = self.build_wash_pipeline_length_context(source_text, context)
        if not ending or not self.get_wash_full_length_issue(delivery, delivery_context):
            return body, delivery, False

        ending_chars = count_ending_chars(ending)
        body_context = build_reserved_body_context(delivery_context, ending_chars)
        body_context["wash_full_source_chars"] = delivery_context["wash_full_source_chars"]
        before_distance = self.get_wash_full_length_distance(delivery, delivery_context)
        if hasattr(self, "append_backend_log"):
            issue = self.get_wash_full_length_issue(delivery, delivery_context)
            self.append_backend_log(
                f"爆款{label}追加后总字数未达标：{issue}，正在只调整非结尾正文预算。",
                level="WARN",
            )

        best_body = body
        best_delivery = delivery
        best_distance = before_distance

        def consider(candidate_body):
            nonlocal best_body, best_delivery, best_distance
            candidate_body = self.normalize_wash_pipeline_text_for_delivery(candidate_body, context)
            candidate_delivery = compose_ending(candidate_body, ending)
            if not self.wash_full_dialogue_blocks_preserved(source_text, candidate_delivery):
                return
            distance = self.get_wash_full_length_distance(candidate_delivery, delivery_context)
            if distance < best_distance:
                best_body = candidate_body
                best_delivery = candidate_delivery
                best_distance = distance

        repaired_body, did_ai_repair = self.repair_wash_full_length_if_needed(
            api,
            task_id,
            source_text,
            body,
            selected_model,
            body_context,
        )
        if did_ai_repair:
            consider(repaired_body)

        local_base = best_body if best_body != body else body
        local_body, did_local_repair = self.repair_wash_full_local_overlength_if_needed(
            source_text,
            local_base,
            body_context,
        )
        if did_local_repair:
            consider(local_body)

        if best_body != body:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"爆款{label}追加后已按总交付目标回压正文，结尾和受保护对白未改动。",
                    level="INFO",
                )
            return best_body, best_delivery, True
        return body, delivery, False

    def validate_wash_ai_config(self):
        self.ai_api_settings = self.ai_api.load()
        provider = self.get_active_ai_provider_settings()
        selected_model = self.dialogue_model_var.get().strip()
        if not provider.get("api_key"):
            return None, "请先在右上角设置里填写 AI API 令牌。"
        if provider.get("api_type") != "litellm" and not provider.get("base_url"):
            return None, "当前 API 平台尚未接入，请先在设置里选择可用平台。"
        runtime_model = self.resolve_ai_runtime_model(selected_model, provider)
        if not runtime_model:
            return None, "当前 API 平台尚未配置可用模型，请换一个平台或联系管理员更新预设。"
        return runtime_model, ""

    def start_wash_generation(self):
        if self.wash_running:
            return
        if not hasattr(self, "editor") or not self.editor.winfo_exists():
            return

        required_message = self.validate_wash_required_fields()
        if required_message:
            messagebox.showinfo("提示", required_message)
            return

        script = self.get_script()
        if not script:
            messagebox.showinfo("提示", "请先导入 TXT 文案，或在左侧粘贴要处理的文案。")
            return
        normalized_script = self.normalize_imported_script_text(script)
        if normalized_script and normalized_script != script:
            script = normalized_script
            self.editor.delete("1.0", tk.END)
            self.editor.insert("1.0", script)

        selected_model, message = self.validate_wash_ai_config()
        if message:
            messagebox.showinfo("提示", message)
            return

        if self.has_exportable_wash_result() and hasattr(self, "record_style_memory_weak_negative"):
            try:
                self.record_style_memory_weak_negative(
                    "爆款快速重生成",
                    self.get_wash_output_text(),
                    context={
                        "movie_name": self.get_movie_name(),
                        "presenter_name": self.get_presenter_name(),
                        "mode": "wash",
                        "model": selected_model,
                    },
                    reason="regenerate",
                )
            except Exception as error:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"学习库重生成弱反馈记录失败：{error}", level="WARN")

        presenter_context = self.get_presenter_context()
        supplement_opening_var = getattr(self, "wash_supplement_opening_var", None)
        supplement_ending_var = getattr(self, "wash_supplement_ending_var", None)
        tv_ending_var = getattr(self, "wash_tv_ending_var", None)
        supplement_opening = bool(supplement_opening_var.get()) if supplement_opening_var is not None else False
        supplement_ending = bool(supplement_ending_var.get()) if supplement_ending_var is not None else False
        tv_ending = bool(tv_ending_var.get()) if tv_ending_var is not None else False
        if tv_ending and supplement_ending:
            supplement_ending = False
            supplement_ending_var.set(False)
        opening_style = ""
        if supplement_opening and hasattr(self, "wash_opening_style_var"):
            opening_style = str(self.wash_opening_style_var.get() or "").strip()
            if opening_style == "自动选择":
                opening_style = ""
        context = {
            "movie_name": self.movie_name.get().strip(),
            "reference_link": self.get_reference_link(),
            "supplement_opening": supplement_opening,
            "supplement_ending": supplement_ending,
            "tv_ending": tv_ending,
            "opening_style": opening_style,
            **presenter_context,
        }
        context.update(build_length_target_context(self, "wash", script))
        self.wash_task_id += 1
        task_id = self.wash_task_id
        self.wash_cancel_requested = False
        self.wash_running = True
        self.clear_wash_completion_status()
        self.wash_last_result = ""
        self.wash_generated_body_text = ""
        self.wash_tv_ending_text = ""
        self.wash_result_ready = False
        self.wash_source_text = script
        self.wash_current_stage_status = ""
        self.clear_wash_output("修改后：开始生成")
        self.set_wash_running_state(True)
        self.set_wash_state_status("start")

        threading.Thread(
            target=self._wash_pipeline_worker,
            args=(task_id, script, selected_model, context),
            daemon=True,
        ).start()

    def validate_wash_required_fields(self):
        missing = []
        if not self.presenter_name.get().strip():
            missing.append("署名")
        if not missing:
            return ""
        target = self.presenter_entry
        if target.winfo_exists():
            target.focus_set()
        return f"请先填写{'、'.join(missing)}，填写后才能开始 AI 生成。"

    def stop_wash_generation(self):
        if not self.wash_running:
            return
        runtime = getattr(self, "agent_runtime", None)
        if runtime is not None:
            try:
                runtime.cancel_component_task("wash", self.wash_task_id)
            except Exception:
                pass
        self.wash_cancel_requested = True
        self.wash_task_id += 1
        self.wash_running = False
        self.clear_wash_completion_status()
        self.wash_result_ready = False
        self.wash_current_stage_status = ""
        self.update_wash_output_actions()
        self.set_wash_running_state(False)
        self.set_wash_status("已停止生成。", self.colors["muted"])
        self.set_wash_result_label("修改后：已停止", self.colors["muted"])
        if hasattr(self, "update_wash_generated_stats"):
            self.update_wash_generated_stats(state="error")

    def is_wash_task_cancelled(self, task_id):
        runtime = getattr(self, "agent_runtime", None)
        agent_cancelled = bool(
            runtime is not None
            and runtime.is_component_task_cancelled("wash", task_id)
        )
        return self.wash_cancel_requested or task_id != self.wash_task_id or agent_cancelled

    def build_wash_global_guard_context(self, source_text, context):
        lines = [self.clean_wash_line_spacing(line) for line in str(source_text or "").splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            return ""
        roles = []
        for line in lines:
            match = re.match(r"^\[([^\]\n]{1,24})\]", line)
            if match:
                role = self.strip_dialogue_marker_word(match.group(1))
                if role and role not in roles and not self.is_unknown_dialogue_role(role):
                    roles.append(role)
        names = []
        name_pattern = re.compile(r"阿[\u4e00-\u9fff]{1,3}|[\u4e00-\u9fff]{1,4}(?:哥|姐|叔|爷|佛|警官|警司)")
        for line in lines[:220]:
            for match in name_pattern.finditer(line):
                name = match.group(0)
                if name not in names:
                    names.append(name)
        protected_facts = []
        fact_pattern = re.compile(r"(儿子|女儿|父亲|母亲|爸爸|妈妈|哥哥|姐姐|弟弟|妹妹|卧底|警察|毒枭|人质|五年|十年|\d+年|\d+天|\d+人)")
        for line in lines:
            if fact_pattern.search(line):
                normalized = self.truncate_inline_text(line, 72)
                if normalized not in protected_facts:
                    protected_facts.append(normalized)
            if len(protected_facts) >= 12:
                break

        def sample_block(items):
            return "\n".join(f"- {self.truncate_inline_text(item, 82)}" for item in items if item)

        first = lines[:6]
        mid_start = max(len(lines) // 2 - 3, 0)
        middle = lines[mid_start : mid_start + 6]
        ending = lines[-6:] if len(lines) > 6 else []
        pieces = [
            "全局剧情护栏（完整成稿必须遵守）：",
            f"- 片名：{context.get('movie_name') or '未确认'}",
            "- 不要编造原文没有的人物、死因、反转、结局、评价或豆瓣评分。",
            "- 保持人物关系、时间线、数字、亲属关系、人称和性别称谓，不要把儿子/女儿、他/她、数字年份互改。",
            self.format_movie_rating_context_for_prompt((context or {}).get("rating_context")),
        ]
        if roles or names:
            combined_names = []
            for item in roles + names:
                if item not in combined_names:
                    combined_names.append(item)
            pieces.append("- 已知人物/称谓：" + "、".join(combined_names[:24]))
        if protected_facts:
            pieces.append("关键事实原文：\n" + sample_block(protected_facts))
        pieces.append("原文开头参考：\n" + sample_block(first))
        if middle:
            pieces.append("原文中段参考：\n" + sample_block(middle))
        if ending:
            pieces.append("原文结尾参考：\n" + sample_block(ending))
        return "\n\n".join(piece for piece in pieces if piece).strip()

    def _wash_pipeline_worker(self, task_id, source_text, selected_model, context):
        runtime_getter = getattr(self, "get_agent_runtime_for_task", None)
        runtime = runtime_getter() if callable(runtime_getter) else getattr(self, "agent_runtime", None)
        if runtime is not None:
            agent_context = dict(context or {})
            agent_context["source_text"] = source_text
            fallback_length_context = resolve_length_target_context(
                "wash",
                source_text,
                mode=str(agent_context.get("target_length_mode") or "default"),
                custom_target_chars=agent_context.get("custom_target_chars"),
                supplement_ending=bool(agent_context.get("supplement_ending")),
                tv_ending=bool(agent_context.get("tv_ending")),
                source_chars=int(self.count_wash_text_chars(source_text) or 0),
            )
            for key, value in fallback_length_context.items():
                agent_context.setdefault(key, value)
            agent_context.setdefault("increment_ratio_min", 20.0)
            agent_context.setdefault("increment_ratio_max", 22.0)
            agent_context.setdefault("similarity_limit", 45.0)
            agent_context.setdefault("output_format", "[角色名]台词")
            return runtime.run_component_task(
                "wash",
                task_id,
                instruction="按照当前爆款洗稿设置处理整篇文案",
                model=selected_model,
                context=agent_context,
                executor=lambda: self._wash_pipeline_worker_impl(
                    task_id,
                    source_text,
                    selected_model,
                    agent_context,
                ),
            )
        return self._wash_pipeline_worker_impl(task_id, source_text, selected_model, context)

    def _wash_pipeline_worker_impl(self, task_id, source_text, selected_model, context):
        try:
            api = AggregateAIAPI(_config.AI_SETTINGS_PATH)
            request_settings = api.settings.setdefault("request", {})
            request_settings["timeout"] = max(int(request_settings.get("timeout", 60) or 60), 420)
            self.schedule_wash_stage_status(task_id, "1/6 识别电影信息")
            context["movie_name"] = self.resolve_wash_movie_name(api, task_id, source_text, selected_model, context)
            try:
                context["rating_context"] = self.get_movie_rating_context(context.get("movie_name", ""), source_text)
            except Exception as rating_error:
                context["rating_context"] = {"available": False, "selected": None, "candidates": []}
                self.append_backend_log(f"平台评分实时检索失败，爆款洗稿将禁止编造具体评分：{redact_ai_secret(str(rating_error))[:120]}", level="WARN")
            if self.is_wash_task_cancelled(task_id):
                return
            self.schedule_wash_stage_status(task_id, "2/6 建立剧情护栏")
            context["wash_full_source_chars"] = self.count_wash_text_chars(source_text)
            context["global_guard"] = self.build_wash_global_guard_context(source_text, context)

            supplement_opening = bool((context or {}).get("supplement_opening"))
            supplement_ending = bool((context or {}).get("supplement_ending"))
            tv_ending = bool((context or {}).get("tv_ending"))
            if supplement_opening and str((context or {}).get("opening_style") or "").strip() == "对白开头":
                original_opening, body_source = self.split_wash_full_original_opening(source_text)
            else:
                original_opening, body_source = "", source_text
            context["wash_original_opening"] = original_opening
            context["wash_original_opening_seconds"] = self.estimate_wash_full_original_opening_seconds(original_opening)
            context["wash_body_source_chars"] = self.count_wash_text_chars(body_source)

            locked_opening_text = ""
            locked_story_intro_text = ""
            if original_opening:
                self.after(
                    0,
                    lambda task_id=task_id, text=original_opening: None
                    if self.is_wash_task_cancelled(task_id)
                    else self.publish_wash_partial_output(task_id, text),
                )
            if supplement_opening:
                self.schedule_wash_stage_status(task_id, "3/6 单独生成并锁定爆款开头")
                locked_opening_text = generate_contract_opening(
                    api,
                    AIManager,
                    selected_model,
                    source_text,
                    "wash",
                    context=context,
                    original_opening=original_opening,
                )
                context["locked_opening_text"] = locked_opening_text
                opening_probe = compose_opening_body(original_opening, locked_opening_text)
                opening_probe, opening_fixed = self.repair_wash_full_opening_leak_if_needed(
                    api,
                    opening_probe,
                    source_text,
                    selected_model=selected_model,
                    context=context,
                )
                if opening_fixed:
                    repaired_opening = self.get_wash_full_supplement_opening_block(opening_probe, context)
                    if repaired_opening:
                        locked_opening_text = repaired_opening
                        context["locked_opening_text"] = locked_opening_text
                        self.append_backend_log(
                            "爆款洗稿补开头已按原稿首场戏重新锁定，避免使用原稿未支撑的主题或外部常识。",
                            level="WARN",
                        )
                locked_story_intro_text = self.build_wash_full_locked_story_intro_text(body_source, context)
                context["locked_story_intro_text"] = locked_story_intro_text
                if self.is_wash_task_cancelled(task_id):
                    return
                self.after(
                    0,
                    lambda task_id=task_id, text=compose_opening_body(
                        original_opening,
                        locked_opening_text,
                        intro_text=locked_story_intro_text,
                    ): None
                    if self.is_wash_task_cancelled(task_id)
                    else self.publish_wash_partial_output(task_id, text),
                )

            ending_reserved_chars = 0
            if supplement_ending:
                ending_reserved_chars += int(get_ending_contract("wash", "movie").target_chars)
            elif tv_ending:
                ending_reserved_chars += int(get_ending_contract("wash", "tv").target_chars)
            reserved_chars = ending_reserved_chars
            body_context = build_reserved_body_context(context, reserved_chars)
            pre_ending_context = build_reserved_body_context(context, ending_reserved_chars)
            if locked_opening_text:
                body_context["locked_opening_text"] = locked_opening_text
                body_context["locked_story_intro_text"] = locked_story_intro_text
                body_context["supplement_opening"] = True
                pre_ending_context["locked_opening_text"] = locked_opening_text
                pre_ending_context["locked_story_intro_text"] = locked_story_intro_text
                pre_ending_context["supplement_opening"] = True
            if supplement_ending:
                body_context["independent_movie_ending"] = True
                body_context["supplement_ending"] = False
                pre_ending_context["independent_movie_ending"] = True
                pre_ending_context["supplement_ending"] = False

            context["source_increment_ratio"] = None
            body_context["source_increment_ratio"] = None
            self.schedule_wash_stage_status(task_id, "4/6 瀑布流生成爆款正文")
            body_text = self.run_wash_full_generation(
                api,
                task_id,
                body_source,
                selected_model,
                body_context,
                original_opening,
            )
            if self.is_wash_task_cancelled(task_id):
                return

            body_text = self.normalize_increment_blocks_away_from_dialogue(
                self.normalize_wash_increment_line_breaks(body_text)
            )
            body_text = self.strip_increment_labels_for_display(body_text)
            body_text = self.normalize_voiceover_numbers(body_text)
            body_text = self.normalize_movie_rating_claims(body_text, context.get("rating_context"))
            if locked_opening_text:
                final_text = compose_opening_body(
                    original_opening,
                    locked_opening_text,
                    body_text,
                    intro_text=locked_story_intro_text,
                )
            elif original_opening and not body_text.lstrip().startswith(original_opening.strip()):
                final_text = f"{original_opening.strip()}\n\n{body_text.strip()}"
            else:
                final_text = body_text
            if not final_text:
                raise RuntimeError("AI 接口有响应，但没有返回文案内容。")
            self.after(
                0,
                lambda text=final_text, task_id=task_id: None
                if self.is_wash_task_cancelled(task_id)
                else self.publish_wash_partial_output(task_id, text),
            )

            self.schedule_wash_stage_status(task_id, "5/6 本地验收正文")
            if self.is_wash_task_cancelled(task_id):
                return
            body_text = self.normalize_increment_blocks_away_from_dialogue(
                self.normalize_wash_increment_line_breaks(body_text)
            )
            body_text = self.strip_increment_labels_for_display(body_text)
            body_text = self.normalize_voiceover_numbers(body_text)
            body_text = self.normalize_movie_rating_claims(body_text, context.get("rating_context"))
            repair_rounds = 0
            ending_repaired = False
            increment_repaired = False
            length_repaired = False
            similarity_repaired = False
            similarity_repair_reason = ""
            length_repair_context = dict(body_context)
            if locked_opening_text:
                length_repair_context["supplement_opening"] = False
            repaired_text, did_length_repair = self.repair_wash_full_length_if_needed(
                api,
                task_id,
                body_source,
                body_text,
                selected_model,
                length_repair_context,
            )
            if self.is_wash_task_cancelled(task_id):
                return
            if did_length_repair:
                body_text = repaired_text
                body_text = self.normalize_increment_blocks_away_from_dialogue(
                    self.normalize_wash_increment_line_breaks(body_text)
                )
                body_text = self.strip_increment_labels_for_display(body_text)
                body_text = self.normalize_voiceover_numbers(body_text)
                body_text = self.normalize_movie_rating_claims(body_text, context.get("rating_context"))
                if locked_opening_text:
                    final_text = compose_opening_body(
                        original_opening,
                        locked_opening_text,
                        body_text,
                        intro_text=locked_story_intro_text,
                    )
                elif original_opening and not body_text.lstrip().startswith(original_opening.strip()):
                    final_text = f"{original_opening.strip()}\n\n{body_text.strip()}"
                else:
                    final_text = body_text
                repair_rounds += 1
                length_repaired = True
                self.after(
                    0,
                    lambda text=final_text, task_id=task_id: None
                    if self.is_wash_task_cancelled(task_id)
                    else self.publish_wash_partial_output(task_id, text),
                )
            elif locked_opening_text:
                final_text = compose_opening_body(
                    original_opening,
                    locked_opening_text,
                    body_text,
                    intro_text=locked_story_intro_text,
                )
            elif original_opening and not body_text.lstrip().startswith(original_opening.strip()):
                final_text = f"{original_opening.strip()}\n\n{body_text.strip()}"
            else:
                final_text = body_text

            pre_ending_length_context = pre_ending_context if (supplement_ending or tv_ending) else context
            local_completion_context = dict(pre_ending_length_context)
            local_completion_context["wash_full_source_chars"] = self.count_wash_text_chars(source_text)
            local_completed_text, did_local_completion = self.repair_wash_full_local_completion_if_needed(
                source_text,
                final_text,
                local_completion_context,
            )
            if did_local_completion:
                final_text = self.normalize_increment_blocks_away_from_dialogue(
                    self.normalize_wash_increment_line_breaks(local_completed_text)
                )
                final_text = self.strip_increment_labels_for_display(final_text)
                final_text = self.normalize_voiceover_numbers(final_text)
                final_text = self.normalize_movie_rating_claims(final_text, context.get("rating_context"))
                repair_rounds += 1
                length_repaired = True
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log("爆款洗稿已先本地补齐最后对白后的尾段/字数缺口，再进入相似度修复。", level="INFO")
                self.after(
                    0,
                    lambda text=final_text, task_id=task_id: None
                    if self.is_wash_task_cancelled(task_id)
                    else self.publish_wash_partial_output(task_id, text),
                )

            similarity_repair_context = dict(pre_ending_length_context)
            similarity_repair_context["wash_full_source_chars"] = self.count_wash_text_chars(source_text)
            similarity_repair_context["wash_body_source_chars"] = self.count_wash_text_chars(body_source)
            repaired_final_text, did_similarity_repair, similarity_repair_reason = self.repair_wash_full_similarity_if_needed(
                api,
                task_id,
                source_text,
                final_text,
                selected_model,
                similarity_repair_context,
            )
            if self.is_wash_task_cancelled(task_id):
                return
            if did_similarity_repair:
                final_text = self.normalize_increment_blocks_away_from_dialogue(
                    self.normalize_wash_increment_line_breaks(repaired_final_text)
                )
                final_text = self.strip_increment_labels_for_display(final_text)
                final_text = self.normalize_voiceover_numbers(final_text)
                final_text = self.normalize_movie_rating_claims(final_text, context.get("rating_context"))
                repair_rounds += 1
                similarity_repaired = True
                self.after(
                    0,
                    lambda text=final_text, task_id=task_id: None
                    if self.is_wash_task_cancelled(task_id)
                    else self.publish_wash_partial_output(task_id, text),
                )

            final_length_context = dict(pre_ending_length_context)
            final_length_context["wash_full_source_chars"] = self.count_wash_text_chars(source_text)
            final_length_body_text = strip_independent_opening_from_delivery(
                final_text,
                original_opening,
                locked_opening_text,
                locked_story_intro_text,
            )
            if self.get_wash_full_length_issue(final_length_body_text, final_length_context):
                final_length_text, did_final_length_repair = self.repair_wash_full_length_if_needed(
                    api,
                    task_id,
                    source_text,
                    final_length_body_text,
                    selected_model,
                    final_length_context,
                )
                if self.is_wash_task_cancelled(task_id):
                    return
                if did_final_length_repair:
                    final_length_body_text = self.normalize_increment_blocks_away_from_dialogue(
                        self.normalize_wash_increment_line_breaks(final_length_text)
                    )
                    final_length_body_text = self.strip_increment_labels_for_display(final_length_body_text)
                    final_length_body_text = self.normalize_voiceover_numbers(final_length_body_text)
                    final_length_body_text = self.normalize_movie_rating_claims(
                        final_length_body_text,
                        context.get("rating_context"),
                    )
                    final_text = compose_opening_body(
                        original_opening,
                        locked_opening_text,
                        final_length_body_text,
                        intro_text=locked_story_intro_text,
                    )
                    repair_rounds += 1
                    length_repaired = True
                    if hasattr(self, "append_backend_log"):
                        self.append_backend_log("爆款洗稿已在相似度修复后再次压回目标字数，未改动受保护对白。", level="INFO")
                    self.after(
                        0,
                        lambda text=final_text, task_id=task_id: None
                        if self.is_wash_task_cancelled(task_id)
                        else self.publish_wash_partial_output(task_id, text),
                    )
                else:
                    local_shrunk_text, did_local_shrink = self.repair_wash_full_local_overlength_if_needed(
                        source_text,
                        final_length_body_text,
                        final_length_context,
                    )
                    if did_local_shrink:
                        final_length_body_text = self.normalize_increment_blocks_away_from_dialogue(
                            self.normalize_wash_increment_line_breaks(local_shrunk_text)
                        )
                        final_length_body_text = self.strip_increment_labels_for_display(final_length_body_text)
                        final_length_body_text = self.normalize_voiceover_numbers(final_length_body_text)
                        final_length_body_text = self.normalize_movie_rating_claims(
                            final_length_body_text,
                            context.get("rating_context"),
                        )
                        final_text = compose_opening_body(
                            original_opening,
                            locked_opening_text,
                            final_length_body_text,
                            intro_text=locked_story_intro_text,
                        )
                        repair_rounds += 1
                        length_repaired = True
                        if hasattr(self, "append_backend_log"):
                            self.append_backend_log("爆款洗稿已本地微压缩非对白解说，压回目标字数且未改动受保护对白。", level="INFO")
                        self.after(
                            0,
                            lambda text=final_text, task_id=task_id: None
                            if self.is_wash_task_cancelled(task_id)
                            else self.publish_wash_partial_output(task_id, text),
                        )

            body_without_independent_ending_text = final_text.strip()
            movie_ending_text = ""
            if supplement_ending:
                self.schedule_wash_stage_status(task_id, "6/6 单独生成并验收电影结尾")
                movie_body_text = strip_independent_opening_from_delivery(
                    body_without_independent_ending_text,
                    original_opening,
                    locked_opening_text,
                    locked_story_intro_text,
                )
                movie_ending_text = generate_movie_ending(
                    api,
                    AIManager,
                    selected_model,
                    movie_body_text,
                    "wash",
                    context=context,
                )
                if self.is_wash_task_cancelled(task_id):
                    return
                movie_delivery_without_opening = compose_movie_ending(movie_body_text, movie_ending_text)
                (
                    movie_body_text,
                    movie_delivery_without_opening,
                    did_delivery_length_repair,
                ) = self.repair_wash_delivery_length_after_independent_ending_if_needed(
                    api,
                    task_id,
                    source_text,
                    movie_body_text,
                    movie_ending_text,
                    selected_model,
                    context,
                    compose_movie_ending,
                    "电影专用结尾",
                )
                body_without_independent_ending_text = compose_opening_body(
                    original_opening,
                    locked_opening_text,
                    movie_body_text,
                    intro_text=locked_story_intro_text,
                )
                final_text = compose_opening_body(
                    original_opening,
                    locked_opening_text,
                    movie_delivery_without_opening,
                    intro_text=locked_story_intro_text,
                )
                if self.is_wash_task_cancelled(task_id):
                    return
                if did_delivery_length_repair:
                    repair_rounds += 1
                    length_repaired = True
                ending_repaired = True
                self.after(
                    0,
                    lambda text=final_text, task_id=task_id: None
                    if self.is_wash_task_cancelled(task_id)
                    else self.publish_wash_partial_output(task_id, text),
                )

            cleaned_final_text = self.repair_wash_full_dialogue_blocks_locally(source_text, final_text)
            cleaned_final_text = self.repair_wash_full_dialogue_repetition_locally(source_text, cleaned_final_text)
            if cleaned_final_text != final_text:
                final_text = cleaned_final_text
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log("爆款洗稿最终出口已本地清理对白前复述，未改动受保护对白。", level="INFO")

            if hasattr(self, "normalize_wash_natural_sentence_lines"):
                final_text = self.normalize_wash_natural_sentence_lines(final_text)

            if supplement_ending:
                body_part, ending_part = self.split_wash_full_text_for_ending_repair(final_text)
                body_without_independent_ending_text = body_part.strip() or body_without_independent_ending_text
                movie_ending_text = ending_part.strip() or movie_ending_text
            else:
                body_without_independent_ending_text = final_text.strip()

            def merge_issue_text(*issues):
                merged = []
                for issue in issues:
                    for part in str(issue or "").split("；"):
                        part = part.strip()
                        if part and part not in merged:
                            merged.append(part)
                return "；".join(merged)

            def build_wash_quality_payload():
                metrics = dict(getattr(self, "wash_full_last_metrics", {}) or {})
                ending_passed, ending_reason = (
                    self.validate_wash_full_ending(final_text, context) if supplement_ending else (True, "")
                )
                if supplement_ending:
                    _ending_body, ending_text = self.split_wash_full_text_for_ending_repair(final_text)
                    ending_char_count = count_ending_chars(ending_text or final_text)
                else:
                    ending_char_count = None
                comparable_source_text = body_without_independent_ending_text if supplement_ending else final_text
                comparable_text = strip_independent_opening_from_delivery(
                    comparable_source_text,
                    original_opening,
                    locked_opening_text,
                    locked_story_intro_text,
                )
                delivery_text_for_length = strip_independent_opening_from_delivery(
                    final_text,
                    original_opening,
                    locked_opening_text,
                    locked_story_intro_text,
                )
                quality_context = final_length_context if (supplement_ending or tv_ending) else context
                delivery_context = context if supplement_ending else quality_context
                increment_ratio = self.resolve_wash_increment_ratio(comparable_text, metrics.get("increment_ratio"))
                dialogue_ratio = self.resolve_wash_dialogue_ratio(comparable_text, metrics.get("dialogue_ratio"))
                source_dialogue_ratio = self.resolve_wash_dialogue_ratio(source_text, metrics.get("source_dialogue_ratio"))
                if increment_ratio is not None and metrics.get("increment_ratio") is None:
                    metrics["increment_ratio"] = increment_ratio
                    metrics["increment_ratio_source"] = "local_estimate"
                if dialogue_ratio is not None and metrics.get("dialogue_ratio") is None:
                    metrics["dialogue_ratio"] = dialogue_ratio
                    metrics["dialogue_ratio_source"] = "local_estimate"
                if source_dialogue_ratio is not None and metrics.get("source_dialogue_ratio") is None:
                    metrics["source_dialogue_ratio"] = source_dialogue_ratio
                    metrics["source_dialogue_ratio_source"] = "local_estimate"
                body_quality_issue = self.get_wash_full_final_quality_issue(source_text, comparable_text, quality_context)
                delivery_length_issue = self.get_wash_full_length_issue(delivery_text_for_length, delivery_context)
                return {
                    "text": final_text,
                    "source_text": source_text,
                    "word_count": int(self.count_wash_text_chars(final_text) or 0),
                    "effective_word_count": int(self.count_wash_text_chars(delivery_text_for_length) or 0),
                    "body_word_count": int(self.count_wash_text_chars(comparable_text) or 0),
                    "target_word_min": int((context or {}).get("word_min") or 0),
                    "target_word_max": int((context or {}).get("word_max") or 0),
                    "body_word_min": int((quality_context or {}).get("word_min") or 0),
                    "body_word_max": int((quality_context or {}).get("word_max") or 0),
                    "word_tolerance": 0,
                    "increment_ratio": increment_ratio,
                    "dialogue_ratio": dialogue_ratio,
                    "source_dialogue_ratio": source_dialogue_ratio,
                    "causal_continuity_score": metrics.get("causal_continuity_score"),
                    "originality_score": metrics.get("originality_score"),
                    "retention_score": metrics.get("retention_score"),
                    "reveal_payoff_score": metrics.get("reveal_payoff_score"),
                    "dialogue_ratio_tolerance": self.get_wash_full_dialogue_ratio_tolerance(context),
                    "dialogue_ratio_scope": "正文不含独立结尾" if (supplement_ending or tv_ending) else "全文",
                    "ai_metrics": metrics,
                    "similarity": self.calculate_wash_similarity(source_text, comparable_text),
                    "auto_repair_rounds": repair_rounds,
                    "repair_rounds": repair_rounds,
                    "ending_repair_applied": ending_repaired,
                    "ending_repair_reason": "" if ending_passed else ending_reason,
                    "ending_type": "movie" if supplement_ending else ("tv" if tv_ending else ""),
                    "ending_char_count": ending_char_count,
                    "ending_pending": bool(tv_ending),
                    "source_increment_ratio": context.get("source_increment_ratio"),
                    "increment_repair_applied": increment_repaired,
                    "increment_repair_reason": "" if increment_ratio is not None else "模型未返回增量占比统计块",
                    "length_repair_applied": length_repaired,
                    "length_issue": delivery_length_issue,
                    "density_issue": self.get_wash_full_density_issue(source_text, comparable_text),
                    "similarity_issue": self.get_wash_full_similarity_issue(source_text, comparable_text),
                    "final_quality_issue": merge_issue_text(body_quality_issue, delivery_length_issue),
                    "similarity_repair_applied": similarity_repaired,
                    "similarity_repair_reason": similarity_repair_reason,
                    "one_shot_mode": repair_rounds == 0,
                    "supplement_opening": supplement_opening,
                    "supplement_ending": supplement_ending,
                }

            payload = build_wash_quality_payload()
            runtime = getattr(self, "agent_runtime", None)

            if runtime is not None and not tv_ending:
                final_report = runtime.review_component_result("wash", task_id, payload)
                delivery_issues = self.get_wash_quality_delivery_issues(final_report)
                if delivery_issues:
                    payload = self.merge_wash_quality_hard_issues_into_payload(payload, delivery_issues)
                    issue_text = "；".join(str(getattr(issue, "message", "") or "") for issue in delivery_issues[:5])
                    self.append_backend_log(
                        f"爆款洗稿统一质检提醒，已按可交付展示：{issue_text}",
                        level="WARN",
                    )
            if supplement_ending:
                ending_passed, ending_reason = self.validate_wash_full_ending(final_text, context)
                if not ending_passed:
                    payload["ending_repair_reason"] = ending_reason
                    payload["quality_delivery_warning"] = True
                    self.append_backend_log(f"爆款电影专用结尾提醒：{ending_reason}", level="WARN")

            length_issue = str(payload.get("length_issue") or "")
            density_issue = str(payload.get("density_issue") or "")
            similarity_issue = str(payload.get("similarity_issue") or "")
            final_quality_issue = str(payload.get("final_quality_issue") or "")
            ending_repair_reason = str(payload.get("ending_repair_reason") or "")
            if length_issue:
                length_is_over = bool(re.search(r"(超出|超过|偏多|上限)", length_issue)) and not re.search(
                    r"(不足|低于|少于|下限)",
                    length_issue,
                )
                if length_is_over:
                    self.append_backend_log(f"爆款洗稿统一质检字数记录：{length_issue}")
                else:
                    self.append_backend_log(f"爆款洗稿统一质检字数提示：{length_issue}", level="WARN")
            if density_issue:
                payload["quality_delivery_warning"] = True
                self.append_backend_log(f"爆款洗稿统一质检叙事密度未达标：{density_issue}", level="WARN")
            if similarity_issue:
                payload["quality_delivery_warning"] = True
                self.append_backend_log(f"爆款洗稿统一质检相似度未达标：{similarity_issue}", level="WARN")
            if final_quality_issue:
                payload["quality_delivery_warning"] = True
            if ending_repair_reason:
                self.append_backend_log(f"爆款洗稿统一质检结尾提示：{ending_repair_reason}", level="WARN")
            if payload.get("increment_ratio") is None:
                self.append_backend_log("爆款洗稿本次模型未返回增量占比统计块，界面将显示未获取。", level="WARN")
            if payload.get("dialogue_ratio") is None:
                self.append_backend_log("爆款洗稿本次模型未返回对白占比统计块，界面将显示未获取。", level="WARN")

            delivery_base_text = body_without_independent_ending_text if supplement_ending else final_text.strip()
            body_text = strip_independent_opening_from_delivery(
                delivery_base_text,
                original_opening,
                locked_opening_text,
                locked_story_intro_text,
            )
            tv_ending_text = ""
            tv_ending_failed_reason = ""
            delivery_text = final_text.strip()
            if tv_ending:
                self.schedule_wash_stage_status(task_id, "正在根据当前完整成稿生成电视剧专用结尾")
                try:
                    tv_ending_text = generate_tv_ending(
                        api,
                        AIManager,
                        selected_model,
                        body_text,
                        "wash",
                        context=context,
                    )
                except Exception as error:
                    if self.is_wash_task_cancelled(task_id):
                        return
                    tv_ending_failed_reason = str(error)[:220]
                    tv_ending = False
                    payload["quality_delivery_warning"] = True
                    payload["tv_ending_failed_reason"] = tv_ending_failed_reason
                    payload["ending_repair_reason"] = f"电视剧专用结尾未追加：{tv_ending_failed_reason}"
                    if hasattr(self, "append_backend_log"):
                        self.append_backend_log(
                            f"爆款正文已生成，电视剧专用结尾未追加，已保留正文：{tv_ending_failed_reason}",
                            level="WARN",
                        )
                if self.is_wash_task_cancelled(task_id):
                    return
                if tv_ending_text:
                    tv_delivery_without_opening = compose_tv_ending(body_text, tv_ending_text)
                    (
                        body_text,
                        tv_delivery_without_opening,
                        did_delivery_length_repair,
                    ) = self.repair_wash_delivery_length_after_independent_ending_if_needed(
                        api,
                        task_id,
                        source_text,
                        body_text,
                        tv_ending_text,
                        selected_model,
                        context,
                        compose_tv_ending,
                        "电视剧专用结尾",
                    )
                    delivery_text = compose_opening_body(
                        original_opening,
                        locked_opening_text,
                        tv_delivery_without_opening,
                        intro_text=locked_story_intro_text,
                    )
                    if self.is_wash_task_cancelled(task_id):
                        return
                    if did_delivery_length_repair:
                        repair_rounds += 1
                        length_repaired = True
                    self.after(
                        0,
                        lambda text=delivery_text, task_id=task_id: None
                        if self.is_wash_task_cancelled(task_id)
                        else self.publish_wash_partial_output(task_id, text),
                    )
            payload["body_text"] = body_text
            payload["movie_ending_text"] = movie_ending_text
            payload["tv_ending_text"] = tv_ending_text
            payload["tv_ending"] = tv_ending
            if tv_ending:
                ending_contract = get_ending_contract("wash", "tv")
                payload["ending_type"] = "tv"
                payload["ending_char_count"] = count_ending_chars(tv_ending_text)
                payload["ending_pending"] = False
                payload["ending_word_target"] = ending_contract.target_chars
                payload["ending_word_min"] = ending_contract.min_chars
                payload["ending_word_max"] = ending_contract.max_chars
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"爆款电视剧专用结尾验收通过：{payload['ending_char_count']} 字，"
                        f"要求 {ending_contract.min_chars}-{ending_contract.max_chars} 字。"
                    )
            elif tv_ending_failed_reason:
                ending_contract = get_ending_contract("wash", "tv")
                payload["ending_type"] = "tv"
                payload["ending_pending"] = False
                payload["ending_word_target"] = ending_contract.target_chars
                payload["ending_word_min"] = ending_contract.min_chars
                payload["ending_word_max"] = ending_contract.max_chars
            elif supplement_ending:
                ending_contract = get_ending_contract("wash", "movie")
                payload["ending_pending"] = False
                payload["ending_word_target"] = ending_contract.target_chars
                payload["ending_word_min"] = ending_contract.min_chars
                payload["ending_word_max"] = ending_contract.max_chars
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"爆款电影专用结尾验收通过：{payload.get('ending_char_count')} 字，"
                        f"要求 {ending_contract.min_chars}-{ending_contract.max_chars} 字。"
                    )
            else:
                payload["ending_pending"] = False
            final_body_context = final_length_context if (supplement_ending or tv_ending) else context
            delivery_context = self.build_wash_pipeline_length_context(source_text, context)
            body_quality_issue = self.get_wash_full_final_quality_issue(source_text, body_text, final_body_context)
            delivery_text_for_length = strip_independent_opening_from_delivery(
                delivery_text,
                original_opening,
                locked_opening_text,
                locked_story_intro_text,
            )
            delivery_length_issue = self.get_wash_full_length_issue(delivery_text_for_length, delivery_context)
            payload["body_word_count"] = int(self.count_wash_text_chars(body_text) or 0)
            payload["text"] = delivery_text
            payload["word_count"] = int(self.count_wash_text_chars(delivery_text) or 0)
            payload["effective_word_count"] = payload["word_count"]
            payload["length_issue"] = delivery_length_issue
            payload["density_issue"] = self.get_wash_full_density_issue(source_text, body_text)
            payload["similarity"] = self.calculate_wash_similarity(source_text, body_text)
            payload["similarity_issue"] = self.get_wash_full_similarity_issue(source_text, body_text)
            payload["dialogue_ratio"] = self.resolve_wash_dialogue_ratio(body_text, None)
            payload["source_dialogue_ratio"] = self.resolve_wash_dialogue_ratio(source_text, None)
            payload["dialogue_ratio_tolerance"] = self.get_wash_full_dialogue_ratio_tolerance(context)
            payload["dialogue_ratio_scope"] = "正文不含独立结尾" if (supplement_ending or tv_ending) else "全文"
            payload["final_quality_issue"] = merge_issue_text(body_quality_issue, delivery_length_issue)
            if runtime is not None:
                final_delivery_report = runtime.review_component_result("wash", task_id, payload)
                delivery_issues = self.get_wash_quality_delivery_issues(final_delivery_report)
                if delivery_issues:
                    payload = self.merge_wash_quality_hard_issues_into_payload(payload, delivery_issues)
                    issue_text = "；".join(str(getattr(issue, "message", "") or "") for issue in delivery_issues[:5])
                    self.append_backend_log(
                        f"爆款最终交付仍有质检提醒，已按可交付预览展示：{issue_text}",
                        level="WARN",
                    )
        except Exception as error:
            if not self.is_wash_task_cancelled(task_id):
                if hasattr(self, "append_backend_log"):
                    try:
                        self.append_backend_log(
                            "爆款洗稿生成异常："
                            f"{redact_ai_secret(str(error))[:180]}\n{traceback.format_exc()}",
                            level="ERROR",
                        )
                    except Exception:
                        pass
                self.after(0, lambda message=str(error), task_id=task_id: self.finish_wash_pipeline(False, message, task_id=task_id))
            return

        self.after(0, lambda data=payload, task_id=task_id: self.finish_wash_pipeline(True, data, task_id=task_id))
