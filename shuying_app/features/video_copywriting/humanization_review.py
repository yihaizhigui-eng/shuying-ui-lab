# -*- coding: utf-8 -*-
"""Conditional AI-tone review and anchor-based correction for final scripts."""

from __future__ import annotations

import re

from shuying_app.agent_runtime.agents.humanization_review import (
    HumanizationReview,
    HumanizationReviewAgent,
)
from shuying_app.services.ai_errors import redact_ai_secret
from shuying_app.services.ai_runtime_api import AIManager


class VideoCopywritingHumanizationReviewMixin:
    def get_video_copywriting_humanization_review_agent(self):
        runtime = getattr(self, "agent_runtime", None)
        supervisor = getattr(runtime, "supervisor", None)
        agent = getattr(supervisor, "humanization_agent", None)
        return agent or HumanizationReviewAgent()

    def get_video_copywriting_humanizer_skill_excerpt(self, user_text=""):
        getter = getattr(self, "get_global_writing_skill_items", None)
        if not callable(getter):
            return ""
        try:
            items = getter(mode="video_copywriting")
        except Exception:
            return ""
        for info, raw in items or []:
            name = str(getattr(info, "name", "") or "").strip().lower()
            if name != "humanizer":
                continue
            builder = getattr(self, "build_global_skill_excerpt", None)
            if callable(builder):
                try:
                    return str(builder(info, raw, user_text=user_text) or "").strip()[:3600]
                except Exception:
                    pass
            return str(raw or "").strip()[:3600]
        return ""

    def get_video_copywriting_humanization_voice_reference(self, chat_context=None):
        context = chat_context if isinstance(chat_context, dict) else {}
        parts = []
        style_instruction = str(context.get("style_instruction") or "").strip()
        if style_instruction:
            parts.append(style_instruction[:1400])
        profile_builder = getattr(self, "get_style_memory_humanization_profile_text", None)
        if callable(profile_builder):
            try:
                learned_profile = str(profile_builder(limit=2200) or "").strip()
            except Exception:
                learned_profile = ""
            if learned_profile:
                parts.append("可信真人样本累计档案：\n" + learned_profile)
        memory_builder = getattr(self, "build_video_copywriting_compact_style_memory_instruction", None)
        if callable(memory_builder):
            try:
                memory = str(memory_builder() or "").strip()
            except Exception:
                memory = ""
            if memory and not any("可信真人样本累计档案" in part for part in parts):
                parts.append(memory[:1200])
        return "\n\n".join(parts)[:3600]

    def resolve_video_copywriting_humanization_review_model(self, model_candidates=None, used_model=""):
        candidates = list(model_candidates or [])
        selected = str((candidates or [used_model])[0] or used_model or "").strip()
        runtime_model = selected
        provider_key = ""
        parser = getattr(self, "parse_video_copywriting_model_candidate", None)
        if callable(parser) and selected:
            try:
                runtime_model, provider_key = parser(selected)
            except Exception:
                runtime_model = selected
                provider_key = ""
        return str(runtime_model or used_model or "gpt-5.5").strip(), str(provider_key or "").strip()

    def run_video_copywriting_humanization_review(
        self,
        script,
        *,
        user_text="",
        chat_context=None,
        model_candidates=None,
        used_model="",
    ):
        current = str(script or "").strip()
        agent = self.get_video_copywriting_humanization_review_agent()
        if not current:
            return agent.fallback_review(current, user_instruction=user_text)
        model, provider_key = self.resolve_video_copywriting_humanization_review_model(
            model_candidates=model_candidates,
            used_model=used_model,
        )
        humanizer_skill = self.get_video_copywriting_humanizer_skill_excerpt(user_text=user_text)
        voice_reference = self.get_video_copywriting_humanization_voice_reference(chat_context)
        messages = agent.build_messages(
            current,
            user_instruction=user_text,
            humanizer_skill=humanizer_skill,
            voice_reference=voice_reference,
        )
        try:
            ai = AIManager(self.ai_api)
            response = ai.chat(
                messages,
                provider_key=provider_key,
                model=model,
                temperature=0.0,
                max_tokens=1800,
                request_timeout=120,
                retries=1,
                retry_delays=(1.5,),
                task_kind="video_copywriting_humanization_review",
            )
            review = agent.normalize_review(
                ai.api.extract_text(response),
                current,
                user_instruction=user_text,
                source="ai",
            )
            review.model = model
            review.provider_key = provider_key
            return review
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    "AI味审查 Agent 连接失败，已切换本地规则兜底："
                    + redact_ai_secret(str(error))[:220],
                    level="WARN",
                )
            review = agent.fallback_review(current, user_instruction=user_text)
            review.model = model
            review.provider_key = provider_key
            return review

    def is_video_copywriting_humanization_candidate_safe(self, source, candidate, user_text=""):
        before = str(source or "").replace("\r\n", "\n").strip()
        after = str(candidate or "").replace("\r\n", "\n").strip()
        if not before or not after:
            return False
        before_dialogue = [
            line.strip() for line in before.splitlines()
            if getattr(self, "is_video_copywriting_dialogue_line", lambda _line: False)(line)
        ]
        after_dialogue = [
            line.strip() for line in after.splitlines()
            if getattr(self, "is_video_copywriting_dialogue_line", lambda _line: False)(line)
        ]
        if before_dialogue != after_dialogue:
            return False
        label_pattern = re.compile(r"^\[([^\]\n]{1,40})\]")
        non_dialogue_label = re.compile(
            r"增量|逻辑|动机|伏笔|镜头|导演|人物心理|剧情|影评|观后感|金句|感悟|升华|互动|转折|铺垫|悬念|反转"
        )
        before_labels = [
            match.group(1)
            for line in before.splitlines()
            if (match := label_pattern.match(line.strip())) and non_dialogue_label.search(match.group(1))
        ]
        after_labels = [
            match.group(1)
            for line in after.splitlines()
            if (match := label_pattern.match(line.strip())) and non_dialogue_label.search(match.group(1))
        ]
        if before_labels != after_labels:
            return False
        if re.findall(r"\d+(?:\.\d+)?%?", before) != re.findall(r"\d+(?:\.\d+)?%?", after):
            return False
        if re.search(r"固定收尾|必须放在最后", str(user_text or "")):
            before_lines = [line.strip() for line in before.splitlines() if line.strip()]
            after_lines = [line.strip() for line in after.splitlines() if line.strip()]
            if before_lines and after_lines and before_lines[-1] != after_lines[-1]:
                return False
        ratio = len(after) / max(len(before), 1)
        return 0.82 <= ratio <= 1.18

    @staticmethod
    def format_video_copywriting_humanization_review_log(review: HumanizationReview):
        status = "通过" if review.passed else "需要定点修正"
        categories = "、".join(
            dict.fromkeys(item.category for item in review.findings if item.category)
        )
        detail = f"，问题={categories}" if categories else ""
        return f"AI味审查 Agent：{status}，score={review.score}{detail}"

    def store_video_copywriting_humanization_review(self, review, chat_context=None):
        context = chat_context if isinstance(chat_context, dict) else {}
        payload = review.model_dump(mode="json")
        context["humanization_review"] = payload
        context["video_recognition_script_quality_review"] = {
            "ok": bool(review.passed),
            "level": "pass" if review.passed else "warning",
            "score": int(review.score or 0),
            "commercial_oral_fit": int(review.score or 0),
            "quality_issues": [item.reason for item in review.findings],
            "suggestions": [item.suggestion for item in review.findings],
            "reason": review.summary,
            "model": review.model,
            "provider_key": review.provider_key,
            "source": review.source,
        }
        self.video_copywriting_last_script_quality_review = dict(
            context["video_recognition_script_quality_review"]
        )
        return context

    def run_video_copywriting_humanization_review_pass(
        self,
        task_id,
        script,
        *,
        user_text="",
        chat_context=None,
        model_candidates=None,
        used_model="",
        max_repair_rounds=1,
    ):
        current = str(script or "").strip()
        context = chat_context if isinstance(chat_context, dict) else {}
        if not current:
            return current, used_model, HumanizationReview(passed=False, score=0, summary="正文为空")
        if context.get("skip_video_copywriting_post_generation_ai_review"):
            review = HumanizationReview(
                passed=True,
                score=100,
                summary="隐藏质检已随首稿一次返回，跳过生成后 AI 味二次调用。",
                source="ai",
                model=str(used_model or ""),
            )
            context.setdefault("humanization_review", review.model_dump(mode="json"))
            return current, used_model, review
        agent = self.get_video_copywriting_humanization_review_agent()
        review = self.run_video_copywriting_humanization_review(
            current,
            user_text=user_text,
            chat_context=context,
            model_candidates=model_candidates,
            used_model=used_model,
        )
        self.store_video_copywriting_humanization_review(review, context)
        if hasattr(self, "append_backend_log"):
            self.append_backend_log(self.format_video_copywriting_humanization_review_log(review))
        if review.passed or not review.findings:
            return current, used_model, review

        max_repair_rounds = max(0, min(1, int(max_repair_rounds or 0)))
        for round_index in range(max_repair_rounds):
            if self.is_video_copywriting_chat_cancelled(task_id):
                raise RuntimeError("用户已取消当前文案生成。")
            issues = agent.to_quality_issues(review)
            if not issues:
                break
            context["humanizer_skill_excerpt"] = self.get_video_copywriting_humanizer_skill_excerpt(
                user_text=user_text
            )
            self.after_video_copywriting_chat_task(
                task_id,
                lambda current_round=round_index + 1: (
                    self.set_video_copywriting_pending_stage(
                        f"正在定点去AI味 {current_round}/{max_repair_rounds}",
                        "AI味审查 Agent 只修改已定位的普通解说句，不会重写整篇文案。",
                        preserve_draft=True,
                    ),
                    self.set_video_copywriting_status("正在审查并定点去AI味", "#ffd863"),
                ),
            )
            repair_result, repair_model = self.call_video_copywriting_agent_targeted_repair(
                task_id,
                current,
                issues,
                user_text=user_text,
                chat_context=context,
                model_candidates=model_candidates,
                used_model=used_model,
                max_tokens=4200,
            )
            candidate = str(repair_result.text or "").strip()
            if repair_result.applied <= 0 or not self.is_video_copywriting_humanization_candidate_safe(
                current, candidate, user_text=user_text,
            ):
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        "AI味定点修正没有通过对白、标签、数字和篇幅安全校验，已保留审查前正文。",
                        level="WARN",
                    )
                break
            next_review = self.run_video_copywriting_humanization_review(
                candidate,
                user_text=user_text,
                chat_context=context,
                model_candidates=model_candidates,
                used_model=repair_model or used_model,
            )
            improved = (
                next_review.passed
                or next_review.score > review.score
                or len(next_review.findings) < len(review.findings)
            )
            if not improved:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        "AI味定点修正复审没有提升，已保留审查前正文。",
                        level="WARN",
                    )
                break
            current = candidate
            used_model = repair_model or used_model
            review = next_review
            self.store_video_copywriting_humanization_review(review, context)
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"AI味定点修正完成：应用 {repair_result.applied} 个唯一锚点，复审 score={review.score}。"
                )
        return current, used_model, review
