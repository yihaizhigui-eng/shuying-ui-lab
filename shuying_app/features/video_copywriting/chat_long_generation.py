# -*- coding: utf-8 -*-
"""Jiying-style full-context video copywriting generation."""

from __future__ import annotations

import time
import hashlib
import json
import os
import re
from pathlib import Path

from shuying_app.features.ai_metrics import (
    split_script_metrics_block,
    strip_incomplete_script_metrics_block,
)
from shuying_app.services.ai_gateway_task_profiles import get_ai_task_profile
from shuying_app.services.output_length_control import build_output_length_contract

_deps = {}


def configure_video_copywriting_chat_long_generation_dependencies(**deps):
    _deps.update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video copywriting chat workflow dependency not configured: {name}")
    return value


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


class VideoCopywritingChatLongGenerationMixin:
    def should_use_video_copywriting_direct_long_generation(self, model_candidates, chat_context=None, target_count=None):
        return bool(model_candidates)

    def get_video_copywriting_generation_count_profile(self, user_text="", target_info=None):
        profile = {}
        if hasattr(self, "parse_video_copywriting_requirement_profile"):
            try:
                profile = self.parse_video_copywriting_requirement_profile(user_text, target_count=target_info)
            except Exception:
                profile = {}
        if not isinstance(profile, dict):
            profile = {}
        if isinstance(target_info, dict):
            profile["target_info"] = dict(target_info or {})
        return profile

    def count_video_copywriting_script_chars_by_generation_rules(self, text, user_text="", target_info=None):
        profile = self.get_video_copywriting_generation_count_profile(user_text, target_info)
        parts = []
        for raw_line in str(text or "").splitlines():
            line = str(raw_line or "").strip()
            if not line:
                continue
            is_dialogue = False
            if hasattr(self, "is_video_copywriting_dialogue_line"):
                try:
                    is_dialogue = bool(self.is_video_copywriting_dialogue_line(line))
                except Exception:
                    is_dialogue = False
            if not is_dialogue:
                bracket_match = re.match(r"^`?\[([^\]\n]{1,30})\]\s*[^`]+`?$", line)
                if bracket_match:
                    label = str(bracket_match.group(1) or "").strip()
                    non_dialogue_label = bool(
                        re.search(
                            r"(增量|逻辑|动机|镜头|伏笔|导演|人物|剧情|影评|观后感|金句|感悟|升华|互动|转折|铺垫|悬念|反转)",
                            label,
                        )
                    )
                    is_dialogue = not non_dialogue_label
            if profile.get("exclude_dialogue_from_count") and is_dialogue:
                continue
            if profile.get("exclude_increment_labels_from_count"):
                line = re.sub(r"\[[^\]\n]{1,30}\]", "", line)
            parts.append(line)
        value = "\n".join(parts)
        if profile.get("exclude_punctuation_from_count"):
            value = re.sub(r"[^\w\u4e00-\u9fff]", "", value)
        return self.count_video_copywriting_script_chars(value)

    def get_video_copywriting_generation_display_allowance_ratio(self, user_text="", target_info=None):
        profile = self.get_video_copywriting_generation_count_profile(user_text, target_info)
        if hasattr(self, "get_video_copywriting_prompt_display_allowance_ratio"):
            try:
                allowance = self.get_video_copywriting_prompt_display_allowance_ratio(profile)
                return max(0.03, min(0.58, float(allowance)))
            except Exception:
                pass
        allowance = 0.03
        if profile.get("exclude_dialogue_from_count"):
            ratio_text = str(profile.get("dialogue_ratio") or "")
            nums = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", ratio_text)]
            if nums:
                high = min(max(nums) / 100.0, 0.42)
                allowance += (high / max(1.0 - high, 0.58)) * 0.72
            elif profile.get("dialogue_requested"):
                allowance += 0.13
            else:
                allowance += 0.08
        if profile.get("exclude_punctuation_from_count"):
            allowance += 0.07
        if profile.get("exclude_increment_labels_from_count"):
            allowance += 0.015
        if profile.get("exclude_dialogue_from_count") and profile.get("exclude_punctuation_from_count"):
            allowance = max(allowance, 0.22)
        if (
            profile.get("exclude_dialogue_from_count")
            and profile.get("exclude_punctuation_from_count")
            and profile.get("exclude_increment_labels_from_count")
        ):
            allowance = max(allowance, 0.24)
        if profile.get("sentence_per_line"):
            allowance += 0.08
        return max(0.03, min(0.58, allowance))

    def build_video_copywriting_inline_audit_review(self, model_metrics=None, chars=0):
        metrics = dict(model_metrics or {})
        blocking = list(metrics.get("blocking_issues") or [])
        warnings = list(metrics.get("warnings") or [])
        level = str(metrics.get("quality_level") or "pass").strip().lower()
        if level not in {"pass", "warning", "fail"}:
            level = "warning" if blocking or warnings else "pass"
        if blocking:
            level = "fail"
        score = 100
        if level == "warning":
            score = 82
        elif level == "fail":
            score = 55

        def metric_score(name, fallback=score):
            try:
                value = int(round(float(metrics.get(name))))
            except (TypeError, ValueError):
                return int(fallback)
            return max(0, min(100, value))

        causal_score = metric_score("causal_continuity_score")
        originality_score = metric_score("originality_score")
        retention_score = metric_score("retention_score")
        reveal_score = metric_score("reveal_payoff_score")
        if any(
            metrics.get(key) is not None
            for key in (
                "causal_continuity_score",
                "originality_score",
                "retention_score",
                "reveal_payoff_score",
            )
        ):
            score = int(round((causal_score * 0.30) + (originality_score * 0.25) + (retention_score * 0.25) + (reveal_score * 0.20)))
        review = {
            "ok": level != "fail",
            "level": level,
            "score": score,
            "commercial_oral_fit": metric_score("oral_delivery_score", score),
            "learning_library_fit": originality_score,
            "story_flow_fit": causal_score,
            "opening_hook_fit": retention_score,
            "causal_continuity_fit": causal_score,
            "originality_fit": originality_score,
            "retention_fit": retention_score,
            "reveal_payoff_fit": reveal_score,
            "blocking_issues": [str(item).strip()[:180] for item in blocking if str(item).strip()][:5],
            "quality_issues": [str(item).strip()[:180] for item in warnings if str(item).strip()][:8],
            "suggestions": [],
            "strengths": [],
            "reason": str(metrics.get("summary") or "同一次生成内已返回隐藏自检。")[:260],
            "model": str(metrics.get("model") or "").strip()[:80],
            "provider_key": "",
            "source": "inline_generation_metrics",
            "raw": metrics,
        }
        review["metrics"] = {
            "script_chars": int(chars or metrics.get("word_count") or 0),
            "increment_ratio": metrics.get("increment_ratio"),
            "dialogue_ratio": metrics.get("dialogue_ratio"),
            "source_dialogue_ratio": metrics.get("source_dialogue_ratio"),
            "similarity_percent": metrics.get("similarity_percent"),
            "causal_continuity_score": metrics.get("causal_continuity_score"),
            "originality_score": metrics.get("originality_score"),
            "retention_score": metrics.get("retention_score"),
            "reveal_payoff_score": metrics.get("reveal_payoff_score"),
            "word_volume_ratio": metrics.get("word_volume_ratio"),
            "word_count_status": metrics.get("word_count_status"),
            "dialogue_status": metrics.get("dialogue_status"),
            "increment_status": metrics.get("increment_status"),
            "similarity_status": metrics.get("similarity_status"),
            "ending_completed": metrics.get("ending_completed"),
            "has_fake_dialogue": metrics.get("has_fake_dialogue"),
            "has_fact_error": metrics.get("has_fact_error"),
            "meets_user_instruction": metrics.get("meets_user_instruction"),
        }
        return review

    def get_video_copywriting_dialogue_evidence_cached(self, recognized_text, max_items=1000):
        started = time.time()
        dialogue_cache_key = hashlib.blake2b(
            str(recognized_text or "").encode("utf-8", errors="ignore"),
            digest_size=12,
        ).hexdigest()
        dialogue_cache = getattr(self, "video_copywriting_dialogue_evidence_cache", None)
        if not isinstance(dialogue_cache, dict):
            dialogue_cache = {}
            self.video_copywriting_dialogue_evidence_cache = dialogue_cache
        cached_dialogue = dialogue_cache.get(dialogue_cache_key)
        if cached_dialogue is not None:
            self.append_backend_log(
                f"timing: dialogue evidence reused from memory cache, elapsed={time.time() - started:.2f}s."
            )
            return list(cached_dialogue)
        dialogue = self.extract_video_copywriting_dialogue_evidence(
            recognized_text,
            max_items=max_items,
        )
        dialogue_cache.clear()
        dialogue_cache[dialogue_cache_key] = list(dialogue or [])
        self.append_backend_log(
            f"timing: dialogue evidence extracted, elapsed={time.time() - started:.2f}s."
        )
        return dialogue

    def get_video_copywriting_adaptive_full_generation_max_tokens(self, user_text, target_info=None):
        info = target_info if isinstance(target_info, dict) else self.get_video_copywriting_generation_target_info(user_text)
        info = dict(info or {})
        target_min = int(info.get("min", 0) or 0)
        target_max = int(info.get("max", 0) or info.get("target", 0) or 0)
        target_value = int(info.get("target", 0) or target_max or 0)
        if target_max <= 0 and target_value <= 0:
            return 16000
        target_chars = max(target_max, target_value)
        profile = {}
        try:
            profile = self.get_video_copywriting_generation_count_profile(user_text, info)
        except Exception:
            profile = {}
        profile = profile if isinstance(profile, dict) else {}
        display_allowance = self.get_video_copywriting_generation_display_allowance_ratio(user_text, info)
        expected_display_chars = int(target_chars * (1.0 + display_allowance))
        if hasattr(self, "get_video_copywriting_prompt_display_budget"):
            try:
                _display_min, display_target, display_max = self.get_video_copywriting_prompt_display_budget(
                    profile,
                    target_min=target_min,
                    target_value=target_value,
                    target_max=target_max,
                )
                if display_max:
                    expected_display_chars = int(display_target or display_max)
            except Exception:
                pass
        long_exclusion_target = bool(
            target_min >= 6500
            and (
                profile.get("exclude_dialogue_from_count")
                or profile.get("exclude_punctuation_from_count")
                or profile.get("exclude_increment_labels_from_count")
                or profile.get("sentence_per_line")
            )
        )
        if long_exclusion_target:
            expected_display_chars = max(expected_display_chars, int(target_chars * 1.18))
            expected_display_chars = max(expected_display_chars, int(target_chars * 1.50))
            if target_chars <= 10000:
                expected_display_chars = min(expected_display_chars, int(target_chars * 1.68))
            else:
                expected_display_chars = min(expected_display_chars, int(target_chars * 1.45))
        if expected_display_chars <= 4500:
            if long_exclusion_target:
                token_ratio, reserve = 1.45, 1100
            else:
                token_ratio, reserve = 0.95, 260
        elif long_exclusion_target:
            if target_chars <= 12000:
                token_ratio, reserve = 1.68, 1800
            elif target_chars <= 22000:
                token_ratio, reserve = 1.48, 2600
            else:
                token_ratio, reserve = 1.28, 3800
        elif expected_display_chars <= 10000:
            token_ratio, reserve = 1.75, 1800
        elif expected_display_chars <= 18000:
            token_ratio, reserve = 1.55, 2400
        else:
            token_ratio, reserve = 1.35, 3200
        max_cap = 30000 if long_exclusion_target else 36000
        min_floor = 2200 if target_chars <= 3200 and not long_exclusion_target else 3600
        return max(min_floor, min(max_cap, int(expected_display_chars * token_ratio) + reserve))

    def get_video_copywriting_full_generation_temperature(self, model_candidates=None, user_text="", target_info=None):
        candidates = list(model_candidates or [])
        model_text = ""
        if candidates:
            try:
                runtime_model, _provider_key = self.parse_video_copywriting_model_candidate(candidates[0])
                model_text = str(runtime_model or candidates[0] or "").strip().lower()
            except Exception:
                model_text = str(candidates[0] or "").strip().lower()
        info = target_info if isinstance(target_info, dict) else self.get_video_copywriting_generation_target_info(user_text)
        info = dict(info or {})
        try:
            target_min = int(info.get("min", 0) or 0)
        except Exception:
            target_min = 0
        try:
            profile = self.get_video_copywriting_generation_count_profile(user_text, info)
        except Exception:
            profile = {}
        profile = profile if isinstance(profile, dict) else {}
        long_count_exclusion = bool(
            target_min >= 6500
            and (
                profile.get("exclude_dialogue_from_count")
                or profile.get("exclude_punctuation_from_count")
                or profile.get("exclude_increment_labels_from_count")
                or profile.get("sentence_per_line")
            )
        )
        if "gemini" in model_text:
            if re.search(r"gemini[-_ ]?3|3\.", model_text):
                return 0.30 if long_count_exclusion else 0.34
            return 0.30 if long_count_exclusion else 0.34
        if "gpt" in model_text or "openai" in model_text:
            return 0.20 if long_count_exclusion else 0.22
        return 0.26 if long_count_exclusion else 0.30

    def get_video_copywriting_full_generation_sampling_options(
        self,
        messages=None,
        model_candidates=None,
        user_text="",
        target_info=None,
    ):
        candidates = list(model_candidates or [])
        model_text = ""
        if candidates:
            try:
                runtime_model, _provider_key = self.parse_video_copywriting_model_candidate(candidates[0])
                model_text = str(runtime_model or candidates[0] or "").strip().lower()
            except Exception:
                model_text = str(candidates[0] or "").strip().lower()
        if "gemini" not in model_text:
            return {}
        info = target_info if isinstance(target_info, dict) else self.get_video_copywriting_generation_target_info(user_text)
        info = dict(info or {})
        try:
            target_min = int(info.get("min", 0) or 0)
        except Exception:
            target_min = 0
        try:
            profile = self.get_video_copywriting_generation_count_profile(user_text, info)
        except Exception:
            profile = {}
        profile = profile if isinstance(profile, dict) else {}
        long_count_exclusion = bool(
            target_min >= 6500
            and (
                profile.get("exclude_dialogue_from_count")
                or profile.get("exclude_punctuation_from_count")
                or profile.get("exclude_increment_labels_from_count")
                or profile.get("sentence_per_line")
            )
        )
        options = {}
        if re.search(r"gemini[-_ ]?3|3\.", model_text):
            fingerprints = []
            for message in messages or []:
                if not isinstance(message, dict):
                    continue
                content = str(message.get("content") or "")
                fingerprints.append(
                    {
                        "role": str(message.get("role") or ""),
                        "chars": len(content),
                        "sha256": hashlib.sha256(content.encode("utf-8", errors="ignore")).hexdigest(),
                    }
                )
            seed_source = json.dumps(
                {
                    "model": model_text,
                    "user": str(user_text or ""),
                    "target": target_info if isinstance(target_info, dict) else {},
                    "messages": fingerprints,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            seed = int(hashlib.sha256(seed_source.encode("utf-8", errors="ignore")).hexdigest()[:12], 16)
            options["seed"] = max(1, seed % 2147483647)
        return options

    def extract_video_copywriting_structured_script_shell(self, text):
        current = str(text or "").strip()
        if not current:
            return ""
        patterns = (
            r"<shuying_final_script>\s*(.*?)\s*</shuying_final_script>",
            r"<final_script>\s*(.*?)\s*</final_script>",
            r"<<<SHUYING_FINAL_SCRIPT>>>\s*(.*?)\s*<<<END_SHUYING_FINAL_SCRIPT>>>",
        )
        for pattern in patterns:
            match = re.search(pattern, current, flags=re.I | re.S)
            if match:
                extracted = str(match.group(1) or "").strip()
                if extracted:
                    if hasattr(self, "append_backend_log"):
                        try:
                            self.append_backend_log("文案生成：已抽取一次成稿结构化外壳内正文。")
                        except Exception:
                            pass
                    return extracted
        open_match = re.search(r"<shuying_final_script>\s*", current, flags=re.I)
        if open_match:
            extracted = current[open_match.end():].strip()
            if extracted:
                if hasattr(self, "append_backend_log"):
                    try:
                        self.append_backend_log("文案生成：结构化外壳缺少结束标签，已抽取开始标签后的正文用于验收。", level="WARN")
                    except Exception:
                        pass
                return extracted
        return current

    def clean_video_copywriting_model_output_boundary(self, text):
        current = str(text or "").strip()
        if not current:
            return ""
        try:
            current = self.extract_video_copywriting_structured_script_shell(current)
        except Exception:
            pass
        current = re.sub(r"^```(?:txt|text|markdown)?\s*", "", current, flags=re.I).strip()
        current = re.sub(r"\s*```$", "", current).strip()
        current = current.replace("\r\n", "\n").replace("\r", "\n")
        current = re.sub(r"\n{4,}", "\n\n\n", current).strip()
        return current

    def prepare_video_copywriting_full_generation_result_for_validation(
        self,
        result,
        *,
        user_text="",
        target_info=None,
        chat_context=None,
    ):
        result = str(result or "").strip()
        if not result:
            return "", 0, "模型返回为空。"
        try:
            result = self.clean_video_copywriting_model_output_boundary(result)
        except Exception:
            pass
        try:
            chars = int(
                self.count_video_copywriting_script_chars_by_generation_rules(
                    result,
                    user_text=user_text,
                    target_info=target_info,
                )
            )
        except Exception:
            chars = self.count_video_copywriting_script_chars(result)
        incomplete_reason = ""
        all_issues = []
        if hasattr(self, "collect_video_copywriting_mechanical_validation_issues"):
            try:
                mechanical_issues = self.collect_video_copywriting_mechanical_validation_issues(
                    result,
                    user_text=user_text,
                    target_info=target_info,
                    chat_context=chat_context,
                )
            except Exception:
                mechanical_issues = []
            if mechanical_issues:
                all_issues.extend(mechanical_issues)
        if hasattr(self, "collect_video_copywriting_delivery_hard_issues"):
            try:
                delivery_issues = self.collect_video_copywriting_delivery_hard_issues(
                    result,
                    user_text=user_text,
                    target_info=target_info,
                    chat_context=chat_context,
                )
            except Exception:
                delivery_issues = []
            if delivery_issues:
                all_issues.extend(delivery_issues)
        if all_issues:
            unique_issues = []
            for issue in all_issues:
                issue = str(issue or "").strip()
                if issue and issue not in unique_issues:
                    unique_issues.append(issue)
            incomplete_reason = "；".join(unique_issues[:6])
        return result, chars, incomplete_reason

    def finalize_video_copywriting_long_generation_result(self, task_id, text, user_text="", used_model="", target_info=None, chat_context=None):
        current = str(text or "").strip()
        if not current:
            return "", used_model or ""
        if self.is_video_copywriting_chat_cancelled(task_id):
            raise RuntimeError("用户已取消当前文案生成。")
        finalized = self.clean_video_copywriting_model_output_boundary(current)
        self.after_video_copywriting_chat_task(
            task_id,
            lambda: (
                self.set_video_copywriting_pending_stage(
                    "正在整理文案终稿",
                    "只做外壳提取和验收记录，不本地改写、不补字、不插对白。",
                    preserve_draft=True,
                ),
                self.set_video_copywriting_status("文案终稿整理中", "#ffd863"),
            ),
        )
        _ = user_text, target_info, chat_context
        return finalized or current, used_model or ""

    def run_video_copywriting_long_chat_generation(self, task_id, user_text, model_candidates, chat_context=None, target_count=None):
        overall_started = time.time()
        ai = AIManager(self.ai_api)
        chat_context = chat_context if isinstance(chat_context, dict) else {}
        self.video_copywriting_active_chat_context = dict(chat_context)
        self.after_video_copywriting_chat_task(
            task_id,
            lambda: (
                self.set_video_copywriting_pending_stage(
                    "正在读取完整证据",
                    "正在准备完整识别资料，数据包原样进入写作链路。",
                    tail_text="这一步只做读取和复用缓存，不压缩、不删减证据。",
                ),
                self.set_video_copywriting_status("正在读取完整证据", "#ffd863"),
            ),
        )
        evidence_started = time.time()
        recognized_text = self.ensure_video_copywriting_full_writing_evidence_for_chat(
            chat_context.get("recognized_text") or self.video_copywriting_last_result.strip(),
            chat_context,
        )
        evidence_elapsed = time.time() - evidence_started
        chat_context["recognized_text"] = recognized_text
        if recognized_text != self.video_copywriting_last_result.strip():
            self.video_copywriting_last_result = recognized_text
            self.append_backend_log("写作证据已切换为电影解说剧情骨架 + 画面细节轨。")
        if "rating_context" not in chat_context and hasattr(self, "get_movie_rating_context"):
            try:
                chat_context["rating_context"] = self.get_movie_rating_context(
                    chat_context.get("movie_name") or self.get_movie_name(),
                    recognized_text,
                    chat_context.get("video_path") or getattr(self.video_copywriting_video_path, "get", lambda: "")().strip(),
                )
                rating_context = chat_context.get("rating_context") if isinstance(chat_context.get("rating_context"), dict) else {}
                selected_rating = rating_context.get("selected") if isinstance(rating_context.get("selected"), dict) else {}
                selected_source = str((selected_rating or {}).get("source") or "")
                if (
                    re.search(r"豆瓣", str(user_text or ""))
                    and selected_rating
                    and "豆瓣" not in selected_source
                    and hasattr(self, "build_estimated_movie_rating_context")
                ):
                    chat_context["rating_context"] = self.build_estimated_movie_rating_context(
                        chat_context.get("movie_name") or self.get_movie_name(),
                        recognized_text,
                        chat_context.get("video_path") or getattr(self.video_copywriting_video_path, "get", lambda: "")().strip(),
                        candidates=rating_context.get("candidates") if isinstance(rating_context.get("candidates"), list) else None,
                    )
            except Exception as rating_error:
                chat_context["rating_context"] = {"available": False, "selected": None, "candidates": []}
                try:
                    self.append_backend_log(f"生成前评分上下文获取失败，已禁用评分硬补：{redact_ai_secret(str(rating_error))[:120]}", level="WARN")
                except Exception:
                    pass
        video_content_reference = str(
            chat_context.get("video_content_reference")
            or chat_context.get("writing_evidence_reference")
            or recognized_text
            or ""
        ).strip()
        if recognized_text and len(str(recognized_text)) >= len(video_content_reference):
            video_content_reference = str(recognized_text).strip()
        chat_context["video_content_reference"] = video_content_reference
        chat_context["writing_evidence_reference"] = video_content_reference
        if "dialogue_evidence" not in chat_context:
            try:
                dialogue_started = time.time()
                chat_context["dialogue_evidence"] = self.get_video_copywriting_dialogue_evidence_cached(
                    recognized_text,
                    max_items=1000,
                )
                self.append_backend_log(f"文案生成耗时拆分：对白证据提取 {time.time() - dialogue_started:.2f}s。")
            except Exception:
                chat_context["dialogue_evidence"] = []
        target_info = target_count if isinstance(target_count, dict) else self.get_video_copywriting_generation_target_info(user_text)
        target_info = dict(target_info or self.get_video_copywriting_generation_target_info(user_text))
        generation_task_kind = (
            self.get_video_recognition_script_task_kind()
            if hasattr(self, "get_video_recognition_script_task_kind")
            else "video_copywriting_full_generation"
        )
        self.after_video_copywriting_chat_task(
            task_id,
            lambda: (
                self.set_video_copywriting_pending_stage(
                    "正在拼装提示词",
                    "正在合并用户提示词、完整识别资料、对白证据和写作规则。",
                    tail_text="拼装完成后会提交当前选中的模型，并等待首字流式返回。",
                ),
                self.set_video_copywriting_status("正在拼装提示词", "#ffd863"),
            ),
        )
        prompt_started = time.time()
        messages = self.build_video_copywriting_jiying_full_script_messages(user_text, chat_context, target_info)
        if hasattr(self, "apply_video_recognition_script_generation_strategy"):
            try:
                messages = self.apply_video_recognition_script_generation_strategy(
                    messages,
                    model_candidates=model_candidates,
                    user_text=user_text,
                    target_info=target_info,
                )
                if hasattr(self, "append_backend_log"):
                    model_family = (
                        self.get_video_recognition_script_model_family(model_candidates)
                        if hasattr(self, "get_video_recognition_script_model_family")
                        else "generic"
                    )
                    self.append_backend_log(
                        f"视频识别文案生成已走独立路线：task={generation_task_kind}，model_family={model_family}。"
                    )
            except Exception as strategy_error:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"视频识别专用生成策略加载失败，已退回基础整稿请求：{strategy_error}",
                        level="WARN",
                    )
        prompt_dump_path = str(os.environ.get("SHUYING_VIDEO_COPYWRITING_DUMP_PROMPT_PATH", "") or "").strip()
        if prompt_dump_path:
            try:
                dump_target = Path(prompt_dump_path)
                if dump_target.suffix.lower() != ".json":
                    dump_target.mkdir(parents=True, exist_ok=True)
                    dump_target = dump_target / f"video_copywriting_prompt_{int(time.time())}.json"
                else:
                    dump_target.parent.mkdir(parents=True, exist_ok=True)
                dump_target.write_text(
                    json.dumps(
                        {
                            "target_info": target_info,
                            "messages": messages,
                            "prompt_chars": sum(
                                len(str(message.get("content", "") or ""))
                                for message in messages
                                if isinstance(message, dict)
                            ),
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                    encoding="utf-8",
                )
                self.append_backend_log(f"文案生成诊断：已保存本轮模型 prompt 到 {dump_target}")
            except Exception as error:
                self.append_backend_log(f"文案生成诊断 prompt 保存失败：{error}", level="WARN")
        prompt_elapsed = time.time() - prompt_started
        skill_names = [str(name or "").strip() for name in (chat_context.get("auto_applied_skill_names") or []) if str(name or "").strip()]
        if skill_names:
            self.append_backend_log("文案生成自动应用 Skill：" + "、".join(skill_names))
        prompt_chars = sum(len(str(message.get("content", "") or "")) for message in messages if isinstance(message, dict))
        if prompt_chars > 70000:
            self.append_backend_log(
                f"文案生成请求体仍偏大（约 {prompt_chars} 字），当前已禁止分段，将继续使用单次整稿请求。",
                level="WARN",
            )
        base_max_tokens = self.get_video_copywriting_adaptive_full_generation_max_tokens(user_text, target_info)
        max_tokens = base_max_tokens
        if hasattr(self, "get_video_recognition_script_generation_max_tokens"):
            try:
                max_tokens = self.get_video_recognition_script_generation_max_tokens(
                    base_max_tokens,
                    model_candidates=model_candidates,
                    user_text=user_text,
                    target_info=target_info,
                )
            except Exception:
                max_tokens = base_max_tokens
        length_contract = build_output_length_contract(
            target_info=target_info,
            task_kind=generation_task_kind,
            source="video_copywriting",
        )
        profile_timeout = int(get_ai_task_profile(generation_task_kind).get("request_timeout") or 0)
        request_timeout = max(profile_timeout, max(180, min(900, 120 + int(prompt_chars / 900) + int(max_tokens / 60))))
        self.append_backend_log(
            f"文案生成耗时拆分：证据准备 {evidence_elapsed:.2f}s，提示词拼装 {prompt_elapsed:.2f}s，请求体 {prompt_chars} 字；只请求当前模型 {model_candidates[0] if model_candidates else '未选择'}。"
        )
        context_label = "完整识别资料 + 用户提示词"
        if str(chat_context.get("current_script") or "").strip():
            context_label += " + 上一版文案上下文"
        self.append_backend_log(
            f"文案生成：{context_label}，目标 {self.format_video_copywriting_target_word_label(target_info)}，请求体约 {prompt_chars} 字，输出上限 {max_tokens} tokens，超时 {request_timeout}s。"
        )
        self.after_video_copywriting_chat_task(
            task_id,
            lambda: (
                self.set_video_copywriting_pending_stage(
                    "正在按智能解说生成中",
                    f"已提交{context_label}。",
                    tail_text="模型返回第一个字后会实时显示在这里。",
                ),
                self.set_video_copywriting_status("正在按智能解说生成中", "#ffd863"),
            ),
        )
        started = time.time()
        result = ""
        used_model = ""
        last_stream_update = 0.0
        last_stream_chars = 0
        first_stream_at = 0.0
        self.append_backend_log(
            "文案生成由模型按完整剧情与用户字数要求控制，本地不截断正文。"
        )

        def on_stream_delta(_piece, full_text):
            nonlocal last_stream_update, last_stream_chars, first_stream_at
            if self.is_video_copywriting_chat_cancelled(task_id):
                raise RuntimeError("用户已取消当前文案生成。")
            if not first_stream_at:
                first_stream_at = time.time()
                self.append_backend_log(f"文案生成耗时拆分：模型首字耗时 {first_stream_at - started:.2f}s。")
            draft = strip_incomplete_script_metrics_block(str(full_text or ""))
            if not draft:
                return
            draft_chars = self.count_video_copywriting_script_chars(draft)
            draft_rule_chars = self.count_video_copywriting_script_chars_by_generation_rules(
                draft,
                user_text,
                target_info,
            )
            now = time.time()
            if draft_chars < 12:
                return
            if now - last_stream_update < 0.45 and draft_rule_chars - last_stream_chars < 90:
                return
            last_stream_update = now
            last_stream_chars = draft_rule_chars
            self.show_video_copywriting_realtime_draft(
                task_id,
                draft,
                stage_text=f"正在实时生成文案，按本轮口径约 {draft_rule_chars} 字",
                detail_text=f"当前显示约 {draft_chars} 字，正文会持续自动增加。",
            )

        try:
            if hasattr(self, "get_video_recognition_script_generation_temperature"):
                generation_temperature = self.get_video_recognition_script_generation_temperature(
                    model_candidates,
                    user_text=user_text,
                    target_info=target_info,
                )
            else:
                generation_temperature = self.get_video_copywriting_full_generation_temperature(
                    model_candidates,
                    user_text=user_text,
                    target_info=target_info,
                )
            if hasattr(self, "get_video_recognition_script_generation_sampling_options"):
                generation_sampling = self.get_video_recognition_script_generation_sampling_options(
                    messages=messages,
                    model_candidates=model_candidates,
                    user_text=user_text,
                    target_info=target_info,
                )
            else:
                generation_sampling = self.get_video_copywriting_full_generation_sampling_options(
                    messages=messages,
                    model_candidates=model_candidates,
                    user_text=user_text,
                    target_info=target_info,
                )
            if generation_sampling:
                try:
                    sampling_bits = []
                    if generation_sampling.get("top_p") is not None:
                        sampling_bits.append(f"top_p={generation_sampling.get('top_p')}")
                    if generation_sampling.get("seed") is not None:
                        sampling_bits.append(f"seed={generation_sampling.get('seed')}")
                    if sampling_bits:
                        self.append_backend_log("文案生成采样稳定参数：" + "，".join(sampling_bits))
                except Exception:
                    pass
            result, used_model = self.call_video_copywriting_chat_with_candidates(
                ai,
                messages,
                model_candidates,
                task_id,
                stage_label="述影式整稿",
                temperature=generation_temperature,
                top_p=generation_sampling.get("top_p"),
                seed=generation_sampling.get("seed"),
                max_tokens=max_tokens,
                request_timeout=request_timeout,
                retries=0,
                retry_delays=(),
                on_stream_delta=on_stream_delta,
                task_kind=generation_task_kind,
                output_length_contract=length_contract.to_dict() if length_contract else None,
            )
        except Exception as error:
            elapsed = time.time() - started
            self.append_backend_log(
                "述影式完整请求失败："
                f"模型={','.join(str(item) for item in (model_candidates or [])[:3]) or '未选择'}；"
                f"请求体约 {prompt_chars} 字；输出上限 {max_tokens} tokens；耗时 {elapsed:.1f}s；"
                f"错误={redact_ai_secret(str(error))[:500]}",
                level="ERROR",
            )
            self.after_video_copywriting_chat_task(
                task_id,
                lambda error=error: self.finish_video_copywriting_chat(
                    task_id,
                    False,
                    "完整识别资料 + 用户提示词请求失败："
                    + redact_ai_secret(str(error))[:360]
                    + f"\n\n请求规模：请求体约 {prompt_chars} 字，输出上限 {max_tokens} tokens，超时 {request_timeout}s。",
                    user_text,
                    used_model,
                ),
            )
            return
        elapsed = time.time() - started
        result, model_metrics = split_script_metrics_block(str(result or ""))
        model_metrics = dict(model_metrics or {})
        chat_context["agent_ai_metrics"] = model_metrics
        if result and not first_stream_at:
            self.append_backend_log(f"文案生成耗时拆分：非流式完整返回耗时 {elapsed:.2f}s。")
        if not result:
            self.after_video_copywriting_chat_task(
                task_id,
                lambda: self.finish_video_copywriting_chat(task_id, False, "模型返回为空，请重新生成。", user_text, used_model),
            )
            return
        result, chars, validation_summary = self.prepare_video_copywriting_full_generation_result_for_validation(
            result,
            user_text=user_text,
            target_info=target_info,
            chat_context=chat_context,
        )
        if validation_summary:
            self.append_backend_log(
                "文案首稿验收提示：" + validation_summary + "。只记录问题，不修改或重新生成正文。",
                level="WARN",
            )
        self.append_backend_log(
            f"文案生成耗时拆分：生成阶段 {elapsed:.2f}s，总耗时 {time.time() - overall_started:.2f}s，"
            f"按本轮口径正文约 {chars} 字。"
        )
        try:
            result, used_model = self.finalize_video_copywriting_long_generation_result(
                task_id,
                result,
                user_text=user_text,
                used_model=used_model,
                target_info=target_info,
                chat_context=chat_context,
            )
        except Exception as error:
            if self.is_video_copywriting_chat_cancelled(task_id):
                return
            self.append_backend_log(
                f"文案终稿外壳整理失败，保留模型原稿：{redact_ai_secret(str(error))[:240]}",
                level="WARN",
            )
        result, trailing_metrics = split_script_metrics_block(result)
        model_metrics.update(
            {key: value for key, value in trailing_metrics.items() if value is not None}
        )
        chat_context["agent_ai_metrics"] = model_metrics
        chat_context["skip_video_copywriting_post_generation_ai_review"] = True
        inline_review = self.build_video_copywriting_inline_audit_review(model_metrics, chars=chars)
        chat_context["video_recognition_script_quality_review"] = inline_review
        chat_context["agent_quality_payload"] = {
            "text": result,
            "metrics": dict(model_metrics or {}),
            "quality_review": inline_review,
            "source": "inline_generation_metrics",
        }
        self.video_copywriting_last_script_quality_review = dict(inline_review)
        if model_metrics:
            self.append_backend_log(
                "文案隐藏质检已随首稿一次返回："
                f"增量={model_metrics.get('increment_ratio', '--')}%，"
                f"对白={model_metrics.get('dialogue_ratio', '--')}%，"
                f"相似度={model_metrics.get('similarity_percent', '--')}%，"
                f"因果={model_metrics.get('causal_continuity_score', '--')}，"
                f"原创={model_metrics.get('originality_score', '--')}，"
                f"留存={model_metrics.get('retention_score', '--')}，"
                f"兑现={model_metrics.get('reveal_payoff_score', '--')}，"
                f"level={inline_review.get('level', 'pass')}。"
            )
        else:
            self.append_backend_log(
                "本轮模型未返回隐藏质检块，已跳过生成后 AI 味审查/统一质量门禁二次调用；正文照常交付。",
                level="WARN",
            )
        humanization_review = None
        try:
            self.after_video_copywriting_chat_task(
                task_id,
                lambda: (
                    self.set_video_copywriting_pending_stage(
                        "正在审查AI味",
                        "AI味审查 Agent 正在检查模板句、口癖硬插、假深度和机械转场。",
                        preserve_draft=True,
                    ),
                    self.set_video_copywriting_status("正在审查AI味", "#ffd863"),
                ),
            )
            result, used_model, humanization_review = self.run_video_copywriting_humanization_review_pass(
                task_id,
                result,
                user_text=user_text,
                chat_context=chat_context,
                model_candidates=model_candidates,
                used_model=used_model,
                max_repair_rounds=1,
            )
        except Exception as error:
            if self.is_video_copywriting_chat_cancelled(task_id):
                return
            self.append_backend_log(
                "AI味审查或定点修正异常，已保留首稿并继续硬指标验收："
                + redact_ai_secret(str(error))[:260],
                level="WARN",
            )
        try:
            result, used_model, _quality_payload, _quality_report = self.run_video_copywriting_agent_quality_gate(
                task_id,
                result,
                user_text=user_text,
                target_info=target_info,
                chat_context=chat_context,
                model_candidates=model_candidates,
                used_model=used_model,
                max_repair_rounds=2,
            )
            model_metrics = dict(chat_context.get("agent_ai_metrics") or model_metrics)
        except Exception as error:
            if self.is_video_copywriting_chat_cancelled(task_id):
                return
            failure = redact_ai_secret(str(error))[:600]
            self.append_backend_log(f"视频文案统一质检失败：{failure}", level="ERROR")
            self.after_video_copywriting_chat_task(
                task_id,
                lambda failure=failure: self.finish_video_copywriting_chat(
                    task_id, False, failure, user_text, used_model,
                ),
            )
            return
        try:
            chars = self.count_video_copywriting_script_chars_by_generation_rules(
                result,
                user_text=user_text,
                target_info=target_info,
            )
        except Exception:
            chars = self.count_video_copywriting_script_chars(result)
        if (
            hasattr(self, "start_video_recognition_script_quality_review")
            and (humanization_review is None or humanization_review.source != "ai")
        ):
            self.start_video_recognition_script_quality_review(
                task_id,
                result,
                user_text=user_text,
                target_info=target_info,
                chat_context=chat_context,
                model_candidates=model_candidates,
                used_model=used_model,
            )
        self.video_copywriting_active_chat_context = dict(chat_context)
        self.append_backend_log(
            f"述影式长文生成完成：模型 {used_model or '当前模型'}，总耗时 "
            f"{time.time() - overall_started:.1f}s，按本轮口径正文约 {chars} 字；"
            "首稿只执行一次整稿请求；隐藏质检随模型同次返回，不再追加二次 AI 修复或二次排查。"
        )
        self.after_video_copywriting_chat_task(
            task_id,
            lambda result=result, used_model=used_model: (
                self.set_video_copywriting_streaming_reply(result),
                self.finish_video_copywriting_chat(task_id, True, result, user_text, used_model),
            ),
        )
