# -*- coding: utf-8 -*-
"""AI review for video-recognition script delivery quality.

The reviewer never rewrites, pads, trims, or blocks the generated script. It is
only an AI-side commercial copywriting assessment for the video-recognition
component.
"""

from __future__ import annotations

import json
import re
import threading

from shuying_app.features.video_copywriting.agent_quality_gate import (
    VideoCopywritingAgentQualityGateMixin,
)
from shuying_app.features.video_copywriting.humanization_review import (
    VideoCopywritingHumanizationReviewMixin,
)

_deps = {}


def configure_video_recognition_script_quality_review_dependencies(**deps):
    _deps.update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video recognition script quality review dependency not configured: {name}")
    return value


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


class VideoRecognitionScriptQualityReviewMixin(
    VideoCopywritingHumanizationReviewMixin,
    VideoCopywritingAgentQualityGateMixin,
):
    def get_video_recognition_script_quality_review_stats(self, script, user_text="", target_info=None, chat_context=None):
        current = str(script or "")
        lines = [str(line or "").strip() for line in current.splitlines() if str(line or "").strip()]
        try:
            script_chars = int(
                self.count_video_copywriting_script_chars_by_generation_rules(
                    current,
                    user_text=user_text,
                    target_info=target_info,
                )
                or 0
            )
        except Exception:
            try:
                script_chars = int(self.count_video_copywriting_script_chars(current) or 0)
            except Exception:
                script_chars = len(re.sub(r"\s+", "", current))

        increment_label_count = 0
        for line in lines:
            is_increment = False
            if hasattr(self, "is_increment_label_line"):
                try:
                    is_increment = bool(self.is_increment_label_line(line))
                except Exception:
                    is_increment = False
            if not is_increment:
                is_increment = bool(re.match(r"^\[(?:逻辑分析|动机分析|伏笔解读|镜头语言|导演|个人拆解|电影剧情以外|剧情增量|信息增量|增量)[^\]]*\]", line))
            if is_increment:
                increment_label_count += 1

        non_dialogue_label_re = re.compile(
            r"增量|逻辑|动机|伏笔|镜头|导演|人物心理|剧情|影评|观后感|金句|感悟|升华|互动|转折|铺垫|悬念|反转"
        )
        dialogue_items = []
        dialogue_chars = 0
        for line in lines:
            label_match = re.match(r"^\[([^\]\n]{1,30})\]\s*(.+)$", line)
            label = str(label_match.group(1) or "").strip() if label_match else ""
            if label and non_dialogue_label_re.search(label):
                continue
            is_dialogue = False
            if hasattr(self, "is_video_copywriting_dialogue_line"):
                try:
                    is_dialogue = bool(self.is_video_copywriting_dialogue_line(line))
                except Exception:
                    is_dialogue = False
            if not is_dialogue:
                is_dialogue = bool(label_match)
            if not is_dialogue:
                continue
            body = str(label_match.group(2) or "").strip() if label_match else line
            dialogue_items.append((label, body, line))
            dialogue_chars += len(re.sub(r"\s+", "", body))

        dialogue_matched_count = None
        dialogue_unmatched_count = None
        dialogue_unmatched_sample = []
        context = chat_context if isinstance(chat_context, dict) else {}
        dialogue_evidence = []
        if hasattr(self, "get_video_copywriting_dialogue_evidence"):
            try:
                dialogue_evidence = self.get_video_copywriting_dialogue_evidence(context, max_items=1000)
            except Exception:
                dialogue_evidence = []
        if not dialogue_evidence:
            dialogue_evidence = context.get("dialogue_evidence") or []
        if dialogue_evidence and hasattr(self, "find_video_copywriting_complete_dialogue_evidence_match"):
            dialogue_matched_count = 0
            dialogue_unmatched_count = 0
            for role, body, line in dialogue_items:
                try:
                    evidence_match = self.find_video_copywriting_complete_dialogue_evidence_match(
                        body,
                        dialogue_evidence,
                        role=role,
                    )
                except Exception:
                    evidence_match = None
                if evidence_match:
                    dialogue_matched_count += 1
                else:
                    dialogue_unmatched_count += 1
                    if len(dialogue_unmatched_sample) < 5:
                        dialogue_unmatched_sample.append(line[:120])

        increment_labels_expected = False
        if hasattr(self, "should_preserve_video_copywriting_increment_labels"):
            try:
                increment_labels_expected = bool(self.should_preserve_video_copywriting_increment_labels(user_text))
            except Exception:
                increment_labels_expected = False
        if not increment_labels_expected:
            increment_labels_expected = bool(
                re.search(r"增量.{0,24}(?:标签|标记|位置|保留|显示|展示)|\[(?:逻辑分析|动机分析|伏笔解读|镜头语言|增量)", str(user_text or ""))
            )

        return {
            "script_chars": script_chars,
            "raw_nonspace_chars": len(re.sub(r"\s+", "", current)),
            "line_count": len(lines),
            "dialogue_line_count": len(dialogue_items),
            "dialogue_chars": dialogue_chars,
            "dialogue_ratio_percent": round(dialogue_chars / max(script_chars, 1) * 100.0, 2),
            "dialogue_matched_count": dialogue_matched_count,
            "dialogue_unmatched_count": dialogue_unmatched_count,
            "dialogue_unmatched_sample": dialogue_unmatched_sample,
            "increment_label_count": increment_label_count,
            "increment_labels_expected": increment_labels_expected,
        }

    def parse_video_recognition_script_quality_review_json(self, raw):
        text = str(raw or "").strip()
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return {}
        try:
            data = json.loads(match.group(0))
        except (TypeError, ValueError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def normalize_video_recognition_script_quality_review(self, data):
        data = data if isinstance(data, dict) else {}

        def as_list(value, limit=8):
            result = []
            for item in value or []:
                if isinstance(item, dict):
                    text = str(
                        item.get("detail")
                        or item.get("message")
                        or item.get("reason")
                        or item.get("issue")
                        or item.get("type")
                        or ""
                    ).strip()
                    issue_type = str(item.get("type") or "").strip()
                    if issue_type and text and issue_type not in text:
                        text = f"{issue_type}：{text}"
                else:
                    text = str(item or "").strip()
                if text:
                    result.append(text[:180])
            return result[:limit]

        def as_score(value):
            try:
                return max(0, min(100, int(round(float(value)))))
            except (TypeError, ValueError):
                return 0

        level = str(data.get("level") or "").strip().lower()
        if level not in {"pass", "warning", "fail"}:
            level = "warning"
        review = {
            "ok": level != "fail",
            "level": level,
            "score": as_score(data.get("score")),
            "commercial_oral_fit": as_score(data.get("commercial_oral_fit")),
            "learning_library_fit": as_score(data.get("learning_library_fit")),
            "story_flow_fit": as_score(data.get("story_flow_fit")),
            "opening_hook_fit": as_score(data.get("opening_hook_fit")),
            "causal_continuity_fit": as_score(data.get("causal_continuity_fit")),
            "originality_fit": as_score(data.get("originality_fit")),
            "retention_fit": as_score(data.get("retention_fit")),
            "reveal_payoff_fit": as_score(data.get("reveal_payoff_fit")),
            "blocking_issues": as_list(data.get("blocking_issues"), limit=5),
            "quality_issues": as_list(data.get("quality_issues"), limit=8),
            "suggestions": as_list(data.get("suggestions"), limit=8),
            "strengths": as_list(data.get("strengths"), limit=5),
            "reason": str(data.get("reason") or "").strip()[:260],
            "model": str(data.get("model") or "").strip()[:80],
            "raw": data,
        }
        if review["score"] <= 0:
            scores = [
                review["commercial_oral_fit"],
                review["learning_library_fit"],
                review["story_flow_fit"],
                review["opening_hook_fit"],
                review["causal_continuity_fit"],
                review["originality_fit"],
                review["retention_fit"],
                review["reveal_payoff_fit"],
            ]
            scores = [score for score in scores if score > 0]
            review["score"] = int(sum(scores) / len(scores)) if scores else 0
        if review["blocking_issues"] and level == "pass":
            review["level"] = "warning"
            review["ok"] = True
        return review

    def resolve_video_recognition_script_quality_review_model(self, model_candidates=None, used_model=""):
        candidates = list(model_candidates or [])
        current_model = str(used_model or "").strip()
        current_provider = ""
        if candidates:
            try:
                current_model, current_provider = self.parse_video_copywriting_model_candidate(candidates[0])
            except Exception:
                current_model = current_model or str(candidates[0] or "").strip()
        if current_provider == "shuying_official" and current_model:
            return current_model, "shuying_official"
        try:
            _key, provider = self.ai_api.get_provider("shuying_official")
        except Exception:
            provider = {}
        official_model = str((provider or {}).get("model") or "").strip()
        if not official_model:
            options = (provider or {}).get("model_options") or []
            if isinstance(options, str):
                options = [
                    item.strip()
                    for item in re.split(r"[,，;；\n]+", options)
                    if item.strip()
                ]
            for option in options or []:
                option_text = str(option or "").strip()
                if option_text:
                    official_model = option_text
                    break
        return (official_model or current_model or "gpt-5.5"), "shuying_official"

    def build_video_recognition_script_quality_review_messages(
        self,
        script,
        user_text="",
        target_info=None,
        chat_context=None,
    ):
        context = chat_context if isinstance(chat_context, dict) else {}
        target_info = target_info if isinstance(target_info, dict) else {}
        style_reference = str(context.get("style_instruction") or "").strip()
        if not style_reference and hasattr(self, "build_jiying_commentary_style_instruction"):
            try:
                style_reference = self.build_jiying_commentary_style_instruction(user_text, context)
            except Exception:
                style_reference = ""
        evidence_text = str(
            context.get("writing_evidence_reference")
            or context.get("video_content_reference")
            or context.get("recognized_text")
            or ""
        ).strip()
        try:
            evidence_text = self.limit_video_copywriting_long_reference(evidence_text, 5200)
        except Exception:
            evidence_text = evidence_text[:5200]
        # The project length comes from this task. Do not silently judge only a
        # fixed-size prefix of a longer customer script.
        script_text = str(script or "").strip()
        try:
            style_reference = self.limit_video_copywriting_long_reference(style_reference, 2400)
        except Exception:
            style_reference = style_reference[:2400]
        stats = self.get_video_recognition_script_quality_review_stats(
            script,
            user_text=user_text,
            target_info=target_info,
            chat_context=context,
        )
        prompt = f"""你是述影 API 的商业电影解说成稿评审模型。你只评审，不改写，不补写，不裁剪。

评审目标：
一、判断这篇文案是否像短视频商业电影解说口播，而不是拉片分析、镜头清单、论文影评。
二、判断事实链和因果链是否讲顺：触发原因、人物选择、直接后果、关系/信息变化和下一步压力不能断。
三、判断普通解说是否真正重组观察角度、主语、因果承接、句式和停顿，而不是同义词替换；真实对白和必要剧情事实不因重合扣分。
四、判断开头之后是否持续有观看动力：新动作或新信息推动局势，悬念按证据提出并在后文兑现；堆反问、刺激词、空转场不算留存。
五、判断开头是否抓人、正文是否顺滑、关键反转是否按时揭示、结尾是否兑现前文问题与人物代价。
六、严重事实错、假对白、结局没写完可以列入 blocking_issues；口吻略弱、画面感不足、留存节奏偏弱只列 quality_issues，不要判死。
七、本地结构统计已经按软件规则计算，字数、对白占比、增量标签数量优先采用本地统计，不要自行估算后再判定字数不达标。
八、增量标签是用户检查增量位置的前台标记。只要本地统计里的 increment_labels_expected=true，就不要把 [逻辑分析增量]、[动机分析增量]、[伏笔解读增量]、[镜头语言增量] 等标签本身判为后台词或违规，也不要建议删除标签；只评估标签后面的内容是否自然、是否挤占剧情、是否影响结尾。
九、对白真实性优先采用本地证据匹配统计。若 dialogue_unmatched_count=0，不要把对白列为假对白；若没有本地匹配统计，只能写“建议核对”，不要直接判死。

用户本次要求：
{str(user_text or "").strip()[:2200]}

目标字数解析：
{json.dumps(target_info, ensure_ascii=False)}

本地结构统计：
{json.dumps(stats, ensure_ascii=False)}

学习库/风格参考：
{style_reference or "无"}

完整识别资料摘录：
{evidence_text or "无"}

待评审文案：
{script_text}

只输出 JSON，不要输出解释文字：
{{
  "level": "pass|warning|fail",
  "score": 0,
  "commercial_oral_fit": 0,
  "learning_library_fit": 0,
  "story_flow_fit": 0,
  "opening_hook_fit": 0,
  "causal_continuity_fit": 0,
  "originality_fit": 0,
  "retention_fit": 0,
  "reveal_payoff_fit": 0,
  "blocking_issues": [],
  "quality_issues": [],
  "suggestions": [],
  "strengths": [],
  "reason": "一句话总结"
}}"""
        return [
            {
                "role": "system",
                "content": "你是述影 API 商业电影解说成稿评审模型，只输出 JSON，不改正文。",
            },
            {"role": "user", "content": prompt},
        ]

    def run_video_recognition_script_quality_review(
        self,
        script,
        user_text="",
        target_info=None,
        chat_context=None,
        model_candidates=None,
        used_model="",
    ):
        current = str(script or "").strip()
        if not current:
            return {}
        model, provider_key = self.resolve_video_recognition_script_quality_review_model(
            model_candidates=model_candidates,
            used_model=used_model,
        )
        ai = AIManager(self.ai_api)
        response = ai.chat(
            self.build_video_recognition_script_quality_review_messages(
                current,
                user_text=user_text,
                target_info=target_info,
                chat_context=chat_context,
            ),
            provider_key=provider_key,
            model=model,
            temperature=0.0,
            max_tokens=1100,
            request_timeout=120,
            retries=0,
            retry_delays=(),
            task_kind="video_recognition_script_quality_review",
        )
        raw_text = ai.api.extract_text(response)
        review = self.normalize_video_recognition_script_quality_review(
            self.parse_video_recognition_script_quality_review_json(raw_text)
        )
        review["model"] = review.get("model") or model
        review["provider_key"] = provider_key
        return review

    def format_video_recognition_script_quality_review_log(self, review):
        review = review if isinstance(review, dict) else {}
        score = int(review.get("score") or 0)
        level = str(review.get("level") or "warning").strip()
        parts = [
            f"AI口播质量评审：level={level}",
            f"score={score}",
            f"商业口播={int(review.get('commercial_oral_fit') or 0)}",
            f"学习库贴合={int(review.get('learning_library_fit') or 0)}",
            f"剧情顺滑={int(review.get('story_flow_fit') or 0)}",
            f"开头爆点={int(review.get('opening_hook_fit') or 0)}",
            f"因果连续={int(review.get('causal_continuity_fit') or 0)}",
            f"原创重构={int(review.get('originality_fit') or 0)}",
            f"观看留存={int(review.get('retention_fit') or 0)}",
            f"悬念兑现={int(review.get('reveal_payoff_fit') or 0)}",
        ]
        issues = list(review.get("blocking_issues") or []) + list(review.get("quality_issues") or [])
        if issues:
            parts.append("问题：" + "；".join(str(item) for item in issues[:4]))
        suggestions = list(review.get("suggestions") or [])
        if suggestions:
            parts.append("建议：" + "；".join(str(item) for item in suggestions[:3]))
        return "；".join(parts)

    def start_video_recognition_script_quality_review(
        self,
        task_id,
        script,
        user_text="",
        target_info=None,
        chat_context=None,
        model_candidates=None,
        used_model="",
    ):
        current = str(script or "").strip()
        if not current:
            return

        def worker():
            try:
                if self.is_video_copywriting_chat_cancelled(task_id):
                    return
                review = self.run_video_recognition_script_quality_review(
                    current,
                    user_text=user_text,
                    target_info=target_info,
                    chat_context=chat_context,
                    model_candidates=model_candidates,
                    used_model=used_model,
                )
                self.video_copywriting_last_script_quality_review = review
                if isinstance(chat_context, dict):
                    chat_context["video_recognition_script_quality_review"] = review
                message = self.format_video_recognition_script_quality_review_log(review)
                log_level = "WARN" if review.get("level") == "fail" or review.get("blocking_issues") else "INFO"
                self.append_backend_log(message, level=log_level)
            except Exception as error:
                self.append_backend_log(
                    "AI口播质量评审失败，不影响当前文案交付："
                    + redact_ai_secret(str(error))[:220],
                    level="WARN",
                )

        threading.Thread(
            target=worker,
            name="shuying-video-recognition-script-quality-review",
            daemon=True,
        ).start()
