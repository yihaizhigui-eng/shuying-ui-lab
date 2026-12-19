# -*- coding: utf-8 -*-
"""Selected-script background pipeline worker."""

from __future__ import annotations

import re
import threading
import tkinter as tk
from tkinter import messagebox

from shuying_app.features.script_workspace.ending_contract import count_ending_chars, get_ending_contract
from shuying_app.features.script_workspace.length_target import resolve_length_target_context
from shuying_app.features.script_workspace.movie_ending import compose_movie_ending, generate_movie_ending
from shuying_app.features.script_workspace.opening_contract import (
    build_reserved_body_context,
    compose_opening_body,
    generate_contract_opening,
    strip_independent_opening_from_delivery,
)
from shuying_app.features.script_workspace.tv_ending import compose_tv_ending, generate_tv_ending

_deps = {}


def configure_selected_logic_worker_dependencies(**deps):
    _deps.update(deps)
    globals().update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"selected logic dependency not configured: {name}")
    return value


class SelectedLogicWorkerMixin:
    def _selected_pipeline_worker(self, task_id, source_text, selected_model, context):
        runtime_getter = getattr(self, "get_agent_runtime_for_task", None)
        runtime = runtime_getter() if callable(runtime_getter) else getattr(self, "agent_runtime", None)
        if runtime is not None:
            agent_context = dict(context or {})
            agent_context["source_text"] = source_text
            fallback_length_context = resolve_length_target_context(
                "selected",
                source_text,
                mode=str(agent_context.get("target_length_mode") or "default"),
                custom_target_chars=agent_context.get("custom_target_chars"),
                supplement_ending=bool(agent_context.get("supplement_ending")),
                tv_ending=bool(agent_context.get("tv_ending")),
                source_chars=int(self.count_wash_text_chars(source_text) or 0),
            )
            for key, value in fallback_length_context.items():
                agent_context.setdefault(key, value)
            agent_context.setdefault("increment_ratio_min", 35.0)
            agent_context.setdefault("increment_ratio_max", 40.0)
            agent_context.setdefault("similarity_limit", self.get_selected_similarity_limit())
            agent_context.setdefault("output_format", "[角色名]台词")
            return runtime.run_component_task(
                "selected",
                task_id,
                instruction="按照当前精选作品设置处理整篇文案",
                model=selected_model,
                context=agent_context,
                executor=lambda: self._selected_pipeline_worker_impl(
                    task_id,
                    source_text,
                    selected_model,
                    agent_context,
                ),
            )
        return self._selected_pipeline_worker_impl(task_id, source_text, selected_model, context)

    def _selected_pipeline_worker_impl(self, task_id, source_text, selected_model, context):
        try:
            api = AggregateAIAPI(AI_SETTINGS_PATH)
            request_settings = api.settings.setdefault("request", {})
            request_settings["timeout"] = max(int(request_settings.get("timeout", 60) or 60), 420)
            try:
                context["rating_context"] = self.get_movie_rating_context(context.get("movie_name", ""), source_text)
            except Exception as rating_error:
                context["rating_context"] = {"available": False, "selected": None, "candidates": []}
                self.append_backend_log(f"平台评分实时检索失败，精选作品将禁止编造具体评分：{redact_ai_secret(str(rating_error))[:120]}", level="WARN")

            context["selected_full_source_chars"] = self.count_wash_text_chars(source_text)
            if hasattr(self, "build_wash_global_guard_context"):
                context["global_guard"] = self.build_wash_global_guard_context(source_text, context)
            supplement_opening = bool((context or {}).get("supplement_opening"))
            supplement_ending = bool((context or {}).get("supplement_ending"))
            tv_ending = bool((context or {}).get("tv_ending"))
            if supplement_opening and str((context or {}).get("opening_style") or "").strip() == "对白开头":
                original_opening, body_source = self.split_selected_original_opening(source_text)
            else:
                original_opening, body_source = "", source_text
            context["selected_original_opening"] = original_opening
            context["selected_original_opening_seconds"] = self.estimate_selected_original_opening_seconds(original_opening)
            context["selected_body_source_chars"] = self.count_wash_text_chars(body_source)
            if self.is_selected_task_cancelled(task_id):
                return
            locked_opening_text = ""
            locked_story_intro_text = ""
            if original_opening:
                self.after(
                    0,
                    lambda task_id=task_id, text=self.format_selected_live_output(original_opening=original_opening): None
                    if self.is_selected_task_cancelled(task_id)
                    else self.publish_selected_partial_output(task_id, text, "精选成稿：保留原声对白开头"),
                )
            if supplement_opening:
                self.after(
                    0,
                    lambda task_id=task_id: None
                    if self.is_selected_task_cancelled(task_id)
                    else self.set_wash_status("正在单独生成并锁定精选开头。", "#ffd863"),
                )
                locked_opening_text = generate_contract_opening(
                    api,
                    AIManager,
                    self.normalize_selected_model_name(selected_model),
                    source_text,
                    "selected",
                    context=context,
                    original_opening=original_opening,
                )
                context["locked_opening_text"] = locked_opening_text
                locked_story_intro_text = self.build_selected_locked_story_intro_text(body_source, context)
                context["locked_story_intro_text"] = locked_story_intro_text
                if self.is_selected_task_cancelled(task_id):
                    return
                self.after(
                    0,
                    lambda task_id=task_id, text=self.format_selected_live_output(
                        original_opening=original_opening,
                        opening=locked_opening_text,
                        intro=locked_story_intro_text,
                    ): None
                    if self.is_selected_task_cancelled(task_id)
                    else self.publish_selected_partial_output(task_id, text, "精选成稿：开头已锁定"),
                )

            reserved_chars = 0
            if supplement_ending:
                reserved_chars += int(get_ending_contract("selected", "movie").target_chars)
            elif tv_ending:
                reserved_chars += int(get_ending_contract("selected", "tv").target_chars)
            body_context = build_reserved_body_context(context, reserved_chars)
            if locked_opening_text:
                body_context["locked_opening_text"] = locked_opening_text
                body_context["locked_story_intro_text"] = locked_story_intro_text
                body_context["supplement_opening"] = True
            if supplement_ending:
                body_context["independent_movie_ending"] = True
                body_context["supplement_ending"] = False

            self.after(
                0,
                lambda task_id=task_id: None
                if self.is_selected_task_cancelled(task_id)
                else self.set_wash_status("正在分析原稿结构，准备生成精选文案。", "#ffd863"),
            )
            context["source_increment_ratio"] = None

            self.after(
                0,
                lambda task_id=task_id: None
                if self.is_selected_task_cancelled(task_id)
                else self.set_wash_status("正在生成精选文案，结果会实时显示。", "#ffd863"),
            )
            body_text = self.run_selected_full_generation(api, task_id, body_source, selected_model, body_context, original_opening)
            if self.is_selected_task_cancelled(task_id):
                return

            body_text = self.normalize_increment_blocks_away_from_dialogue(
                self.normalize_wash_increment_line_breaks(body_text)
            )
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
                lambda task_id=task_id, text=final_text: None
                if self.is_selected_task_cancelled(task_id)
                else self.publish_selected_partial_output(task_id, text, "精选成稿：初稿生成完成"),
            )

            self.after(
                0,
                lambda task_id=task_id: None
                if self.is_selected_task_cancelled(task_id)
                else self.set_wash_status("正在验收成稿质量，并读取模型语义统计。", "#ffd863"),
            )
            repair_rounds = 0
            ending_repaired = False
            increment_repaired = False
            length_repaired = False
            length_repair_context = dict(body_context)
            if locked_opening_text:
                length_repair_context["supplement_opening"] = False
            repaired_text, did_length_repair = self.repair_selected_length_if_needed(
                api,
                task_id,
                body_source,
                body_text,
                selected_model,
                length_repair_context,
            )
            if self.is_selected_task_cancelled(task_id):
                return
            if did_length_repair:
                body_text = repaired_text
                body_text = self.normalize_increment_blocks_away_from_dialogue(
                    self.normalize_wash_increment_line_breaks(body_text)
                )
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
                    lambda task_id=task_id, text=final_text: None
                    if self.is_selected_task_cancelled(task_id)
                    else self.publish_selected_partial_output(task_id, text, "精选成稿：目标字数已自动修正"),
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

            movie_ending_text = ""
            if supplement_ending:
                self.after(
                    0,
                    lambda task_id=task_id: None
                    if self.is_selected_task_cancelled(task_id)
                    else self.set_wash_status("正在单独生成并验收电影专用结尾。", "#ffd863"),
                )
                movie_body_text = strip_independent_opening_from_delivery(
                    final_text,
                    original_opening,
                    locked_opening_text,
                    locked_story_intro_text,
                )
                movie_ending_text = generate_movie_ending(
                    api,
                    AIManager,
                    self.normalize_selected_model_name(selected_model),
                    movie_body_text,
                    "selected",
                    context=context,
                )
                if self.is_selected_task_cancelled(task_id):
                    return
                final_text = compose_opening_body(
                    original_opening,
                    locked_opening_text,
                    compose_movie_ending(movie_body_text, movie_ending_text),
                    intro_text=locked_story_intro_text,
                )
                ending_repaired = True
                self.after(
                    0,
                    lambda task_id=task_id, text=final_text: None
                    if self.is_selected_task_cancelled(task_id)
                    else self.publish_selected_partial_output(task_id, text, "精选成稿：电影结尾已追加"),
                )

            def build_selected_quality_payload():
                metrics = dict(getattr(self, "selected_full_last_metrics", {}) or {})
                word_count = int(self.count_wash_text_chars(final_text) or 0)
                if supplement_ending:
                    ending_body_text, ending_text = self.split_selected_text_for_ending_repair(final_text)
                    comparable_base_text = ending_body_text or final_text
                    ending_char_count = count_ending_chars(ending_text or final_text)
                else:
                    comparable_base_text = final_text
                    ending_char_count = None
                comparable_text = strip_independent_opening_from_delivery(
                    comparable_base_text,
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
                effective_word_count = int(self.count_wash_text_chars(delivery_text_for_length) or 0)
                _source_chars, target_low, target_high = self.get_selected_length_target_range(context, source_text)
                if target_low and effective_word_count < target_low:
                    length_issue = f"当前约 {effective_word_count} 字，低于目标下限 {target_low} 字"
                elif target_high and effective_word_count > target_high:
                    length_issue = f"当前约 {effective_word_count} 字，超过目标上限 {target_high} 字"
                else:
                    length_issue = ""
                if supplement_ending:
                    ending_passed, ending_reason = self.validate_selected_pre_contract_ending(final_text, context)
                else:
                    ending_passed, ending_reason = True, ""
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
                return {
                    "text": final_text,
                    "source_text": source_text,
                    "word_count": word_count,
                    "effective_word_count": effective_word_count,
                    "body_word_count": int(self.count_wash_text_chars(comparable_text) or 0),
                    "word_tolerance": 0,
                    "increment_ratio": increment_ratio,
                    "dialogue_ratio": dialogue_ratio,
                    "source_dialogue_ratio": source_dialogue_ratio,
                    "causal_continuity_score": metrics.get("causal_continuity_score"),
                    "originality_score": metrics.get("originality_score"),
                    "retention_score": metrics.get("retention_score"),
                    "reveal_payoff_score": metrics.get("reveal_payoff_score"),
                    "ai_metrics": metrics,
                    "source_increment_ratio": context.get("source_increment_ratio"),
                    "similarity": self.calculate_wash_similarity(source_text, comparable_text),
                    "auto_repair_rounds": repair_rounds,
                    "repair_rounds": repair_rounds,
                    "ending_repair_applied": ending_repaired,
                    "ending_repair_reason": "" if ending_passed else ending_reason,
                    "ending_type": "movie" if supplement_ending else ("tv" if tv_ending else ""),
                    "ending_char_count": ending_char_count,
                    "ending_pending": bool(tv_ending),
                    "increment_repair_applied": increment_repaired,
                    "increment_repair_reason": "" if increment_ratio is not None else "模型未返回增量占比统计块",
                    "length_repair_applied": length_repaired,
                    "length_issue": length_issue,
                    "supplement_opening": supplement_opening,
                    "supplement_ending": supplement_ending,
                }

            payload = build_selected_quality_payload()
            runtime = getattr(self, "agent_runtime", None)

            def merge_selected_quality_warnings(report, phase):
                issues = [
                    issue
                    for issue in getattr(report, "issues", []) or []
                    if str(getattr(issue, "severity", "") or "") in {"error", "warning"}
                ]
                if not issues:
                    return
                messages = []
                codes = []
                for issue in issues:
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
                    payload["length_issue"] = f"字数提醒：当前约 {current} 字，文案已正常展示，可导出使用。"
                issue_text = "；".join(messages[:5])
                if issue_text:
                    self.append_backend_log(f"精选{phase}质检提醒，已按可交付展示：{issue_text}", level="WARN")

            if payload.get("increment_ratio") is None:
                self.append_backend_log("精选本次模型未返回增量占比统计块，界面将显示未获取。", level="WARN")
            if payload.get("dialogue_ratio") is None:
                self.append_backend_log("精选本次模型未返回对白占比统计块，界面将显示未获取。", level="WARN")
            if self.is_selected_task_cancelled(task_id):
                return
            if supplement_opening and not locked_opening_text:
                final_text = self.ensure_selected_intro_between_opening_and_body(final_text, context)
                payload = build_selected_quality_payload()
            if runtime is not None and not tv_ending:
                final_report = runtime.review_component_result("selected", task_id, payload)
                merge_selected_quality_warnings(final_report, "成稿")
            if supplement_ending:
                ending_passed, ending_reason = self.validate_selected_pre_contract_ending(final_text, context)
                if not ending_passed:
                    payload["ending_repair_reason"] = ending_reason
                    payload["quality_delivery_warning"] = True
                    self.append_backend_log(f"精选电影专用结尾提醒：{ending_reason}", level="WARN")

            delivery_text = final_text.strip()
            if supplement_ending:
                ending_body_text, _ending_text = self.split_selected_text_for_ending_repair(final_text)
                delivery_base_text = (ending_body_text or final_text).strip()
            else:
                delivery_base_text = delivery_text
            body_text = strip_independent_opening_from_delivery(
                delivery_base_text,
                original_opening,
                locked_opening_text,
                locked_story_intro_text,
            )
            tv_ending_text = ""
            tv_ending_failed = False
            if tv_ending:
                self.after(
                    0,
                    lambda task_id=task_id: None
                    if self.is_selected_task_cancelled(task_id)
                    else self.set_wash_status("正在根据当前完整成稿生成电视剧专用结尾。", "#ffd863"),
                )
                try:
                    tv_ending_text = generate_tv_ending(
                        api,
                        AIManager,
                        self.normalize_selected_model_name(selected_model),
                        body_text,
                        "selected",
                        context=context,
                    )
                    if self.is_selected_task_cancelled(task_id):
                        return
                    delivery_text = compose_tv_ending(delivery_base_text, tv_ending_text)
                except Exception as error:
                    if self.is_selected_task_cancelled(task_id):
                        return
                    try:
                        reason = redact_ai_secret(str(error))[:180]
                    except Exception:
                        reason = str(error)[:180]
                    tv_ending_failed = True
                    tv_ending_text = ""
                    delivery_text = final_text.strip()
                    payload["quality_delivery_warning"] = True
                    payload["tv_ending_failed_reason"] = reason
                    payload["ending_repair_reason"] = (
                        str(payload.get("ending_repair_reason") or "").strip()
                        or f"电视剧专用结尾生成失败，已保留正文：{reason}"
                    )
                    if hasattr(self, "append_backend_log"):
                        self.append_backend_log(
                            f"精选电视剧专用结尾生成失败，已保留正文交付：{reason}",
                            level="WARN",
                        )
            payload["body_text"] = body_text
            payload["movie_ending_text"] = movie_ending_text
            payload["tv_ending_text"] = tv_ending_text
            payload["tv_ending"] = tv_ending
            if tv_ending and not tv_ending_failed:
                ending_contract = get_ending_contract("selected", "tv")
                payload["ending_type"] = "tv"
                payload["ending_char_count"] = count_ending_chars(tv_ending_text)
                payload["ending_pending"] = False
                payload["ending_word_target"] = ending_contract.target_chars
                payload["ending_word_min"] = ending_contract.min_chars
                payload["ending_word_max"] = ending_contract.max_chars
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"精选电视剧专用结尾验收通过：{payload['ending_char_count']} 字，"
                        f"要求 {ending_contract.min_chars}-{ending_contract.max_chars} 字。"
                    )
            elif tv_ending:
                ending_contract = get_ending_contract("selected", "tv")
                payload["ending_type"] = "tv"
                payload["ending_char_count"] = None
                payload["ending_pending"] = False
                payload["ending_word_target"] = ending_contract.target_chars
                payload["ending_word_min"] = ending_contract.min_chars
                payload["ending_word_max"] = ending_contract.max_chars
            elif supplement_ending:
                ending_contract = get_ending_contract("selected", "movie")
                payload["ending_pending"] = False
                payload["ending_word_target"] = ending_contract.target_chars
                payload["ending_word_min"] = ending_contract.min_chars
                payload["ending_word_max"] = ending_contract.max_chars
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"精选电影专用结尾验收通过：{payload.get('ending_char_count')} 字，"
                        f"要求 {ending_contract.min_chars}-{ending_contract.max_chars} 字。"
                    )
            else:
                payload["ending_pending"] = False
            delivery_text_for_length = strip_independent_opening_from_delivery(
                delivery_text,
                original_opening,
                locked_opening_text,
                locked_story_intro_text,
            )
            payload["body_word_count"] = int(self.count_wash_text_chars(body_text) or 0)
            payload["text"] = delivery_text
            payload["word_count"] = int(self.count_wash_text_chars(delivery_text) or 0)
            payload["effective_word_count"] = payload["word_count"]
            if runtime is not None:
                final_delivery_report = runtime.review_component_result("selected", task_id, payload)
                merge_selected_quality_warnings(final_delivery_report, "最终交付")
            self.after(
                0,
                lambda task_id=task_id, text=delivery_text: None
                if self.is_selected_task_cancelled(task_id)
                else self.publish_selected_partial_output(task_id, text, "精选成稿：统一质检完成"),
            )
        except Exception as error:
            if not self.is_selected_task_cancelled(task_id):
                self.after(0, lambda message=str(error), task_id=task_id: self.finish_selected_pipeline(False, message, task_id=task_id))
            return

        self.after(0, lambda data=payload, task_id=task_id: self.finish_selected_pipeline(True, data, task_id=task_id))
