# -*- coding: utf-8 -*-
"""Synchronous quality gate for video-copywriting delivery.

The first draft remains visible while this gate checks hard requirements. Any
automatic correction is applied through unique anchors, never by rewriting the
whole script.
"""

from __future__ import annotations

import re

from shuying_app.agent_runtime.agents.quality_review import QualityReviewAgent
from shuying_app.agent_runtime.contracts import (
    AgentComponent,
    AgentRequirements,
    QualityIssue,
)
from shuying_app.agent_runtime.repairs import (
    apply_repair_plan,
    build_targeted_repair_messages,
    parse_repair_plan,
)
from shuying_app.agent_runtime.requirements import build_agent_requirements
from shuying_app.features.ai_metrics import normalize_script_metrics
from shuying_app.features.video_copywriting.project_continuity import format_project_continuity_ledger
from shuying_app.services.ai_runtime_api import AIManager


class VideoCopywritingAgentQualityGateMixin:
    def get_video_copywriting_agent_quality_requirements(self, user_text="", target_info=None, chat_context=None):
        context = dict(chat_context or {}) if isinstance(chat_context, dict) else {}
        raw = context.get("agent_requirements")
        if isinstance(raw, AgentRequirements):
            return raw
        if isinstance(raw, dict):
            try:
                return AgentRequirements.model_validate(raw)
            except Exception:
                pass
        info = target_info if isinstance(target_info, dict) else {}
        if info.get("min") is not None:
            context.setdefault("word_min", info.get("min"))
        if info.get("max") is not None:
            context.setdefault("word_max", info.get("max"))
        if info.get("exact") is not None:
            context.setdefault("word_exact", info.get("exact"))
        return build_agent_requirements(
            AgentComponent.VIDEO_COPYWRITING,
            instruction=str(user_text or ""),
            context=context,
        )

    def get_video_copywriting_verified_dialogue_lines(self, chat_context=None, max_items=180):
        context = chat_context if isinstance(chat_context, dict) else {}
        evidence = context.get("dialogue_evidence") or []
        if not evidence and hasattr(self, "get_video_copywriting_dialogue_evidence"):
            try:
                evidence = self.get_video_copywriting_dialogue_evidence(context, max_items=max_items)
            except Exception:
                evidence = []
        invalid_roles = {"角色名", "说话人", "未确认", "待确认", "未知"}
        result = []
        for item in evidence or []:
            if isinstance(item, dict):
                speaker = str(item.get("speaker") or "").strip()
                dialogue = str(item.get("dialogue") or item.get("text") or "").strip()
                if not speaker or speaker in invalid_roles or not dialogue:
                    continue
                line = f"[{speaker}]{dialogue}"
            else:
                line = str(item or "").strip()
                match = re.match(r"^\[([^\]\n]{1,32})\]\s*(\S[\s\S]*)$", line)
                if not match or match.group(1).strip() in invalid_roles:
                    continue
            if line not in result:
                result.append(line)
            if len(result) >= max_items:
                return result
        return result

    def should_video_copywriting_agent_use_sentence_lines(self, user_text="", target_info=None):
        if re.search(r"每句(?:话)?一行|一句一行|一行一句|自然句一行|一个自然句一行", str(user_text or "")):
            return True
        if hasattr(self, "parse_video_copywriting_requirement_profile"):
            try:
                profile = self.parse_video_copywriting_requirement_profile(user_text, target_count=target_info)
                return bool(isinstance(profile, dict) and profile.get("sentence_per_line"))
            except Exception:
                return False
        return False

    def normalize_video_copywriting_agent_sentence_lines(self, script, user_text="", target_info=None):
        current = str(script or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if not current or not self.should_video_copywriting_agent_use_sentence_lines(user_text, target_info):
            return current
        lines = []
        non_dialogue_label = re.compile(
            r"增量|逻辑|动机|伏笔|镜头|导演|人物心理|剧情|影评|观后感|金句|感悟|升华|互动|转折|铺垫|悬念|反转"
        )
        for raw_line in current.splitlines():
            line = str(raw_line or "").strip()
            if not line:
                continue
            bracket_match = re.match(r"^\[([^\]\n]{1,40})\]\s*(.+)$", line)
            is_dialogue = False
            if hasattr(self, "is_video_copywriting_dialogue_line"):
                try:
                    is_dialogue = bool(self.is_video_copywriting_dialogue_line(line))
                except Exception:
                    is_dialogue = False
            if bracket_match and non_dialogue_label.search(str(bracket_match.group(1) or "")):
                is_dialogue = False
            if is_dialogue:
                lines.append(line)
                continue
            split_line = re.sub(r"([。！？!?]+[”’\"]?)(?=\S)", r"\1\n", line)
            lines.extend(part.strip() for part in split_line.splitlines() if part.strip())
        return "\n".join(lines).strip()

    def extract_video_copywriting_agent_final_outcome_requirements(self, chat_context=None):
        context = chat_context if isinstance(chat_context, dict) else {}
        evidence_text = str(
            context.get("writing_evidence_reference")
            or context.get("video_content_reference")
            or context.get("recognized_text")
            or ""
        )
        marker = "片尾结局硬事实："
        if marker not in evidence_text:
            return []
        outcome_block = evidence_text.split(marker, 1)[1].split("\n\n", 1)[0]
        confirmed_roles = []
        role_match = re.search(r"确认角色(?:名|/稳定身份)?\s*[:：]\s*([^\n\r]+)", evidence_text)
        if role_match:
            for raw_role in re.split(r"[、,，/|；;]\s*", str(role_match.group(1) or "")):
                role = str(raw_role or "").strip()
                if role and len(role) <= 12 and role not in confirmed_roles:
                    confirmed_roles.append(role)
        if not confirmed_roles:
            return []
        outcome_kinds = (
            ("死亡", re.compile(r"(?:确认.{0,16}死亡|已经死亡|死亡|身亡|死去|丧命|离世|牺牲|盖上白布|生命逐渐流逝)")),
            ("被捕", re.compile(r"(?:被捕|落网|抓获|逮捕|伏法)")),
            ("入狱", re.compile(r"(?:入狱|判刑|服刑)")),
            ("逃脱", re.compile(r"(?:成功逃脱|逃脱成功|最终逃走|逃往)")),
            ("获救", re.compile(r"(?:获救|生还|幸存|苏醒|脱离危险)")),
        )
        latest_by_role = {}
        for line_index, raw_line in enumerate(outcome_block.splitlines()):
            line = str(raw_line or "").strip()
            if not line or line.startswith("使用规则"):
                continue
            kind = ""
            pattern = None
            for candidate_kind, candidate_pattern in outcome_kinds:
                if candidate_pattern.search(line):
                    kind = candidate_kind
                    pattern = candidate_pattern
                    break
            if not kind or pattern is None:
                continue
            for role in [role for role in confirmed_roles if role in line]:
                latest_by_role[role] = {
                    "index": line_index,
                    "kind": kind,
                    "pattern": pattern.pattern,
                    "evidence": line,
                }
        grouped = {}
        for role, item in latest_by_role.items():
            key = (item["index"], item["kind"], item["pattern"], item["evidence"])
            grouped.setdefault(key, []).append(role)
        return [
            {"roles": roles, "kind": key[1], "pattern": key[2], "evidence": key[3]}
            for key, roles in sorted(grouped.items(), key=lambda item: item[0][0])
        ]

    def collect_video_copywriting_agent_story_coverage_issues(self, script, chat_context=None):
        requirements = self.extract_video_copywriting_agent_final_outcome_requirements(chat_context)
        if not requirements:
            return []
        current = str(script or "").strip()
        tail_size = max(3600, int(len(current) * 0.45))
        script_tail = current[-tail_size:]
        missing = []
        for requirement in requirements:
            roles = [str(role or "").strip() for role in requirement.get("roles") or [] if str(role or "").strip()]
            try:
                outcome_pattern = re.compile(str(requirement.get("pattern") or ""))
            except re.error:
                continue
            satisfied = False
            for match in outcome_pattern.finditer(script_tail):
                window = script_tail[max(0, match.start() - 220):min(len(script_tail), match.end() + 220)]
                if roles and all(role in window for role in roles):
                    satisfied = True
                    break
            if not satisfied:
                missing.append(requirement)
        if not missing:
            return []
        expected = "；".join(
            f"{'、'.join(item.get('roles') or [])}明确{item.get('kind')}" for item in missing[:4]
        )
        evidence = "；".join(str(item.get("evidence") or "")[:180] for item in missing[:3])
        roles = list(dict.fromkeys(role for item in missing for role in item.get("roles") or []))
        return [
            QualityIssue(
                code="story_coverage",
                message="片尾明确人物结局没有写实",
                severity="error",
                location="终局收束：" + "、".join(roles),
                expected=expected,
                actual="正文使用了模糊代价或收束句，没有点名写出证据中的最终状态。片尾证据：" + evidence,
                repair_action="只在终局对应位置明确补回人物最终状态，不改前文，不新增证据之外的结局。",
            )
        ]

    def build_video_copywriting_agent_repair_evidence_reference(self, evidence_text, issue_codes=None):
        text = str(evidence_text or "").strip()
        if not text:
            return ""
        issue_codes = {str(code or "").strip() for code in (issue_codes or []) if str(code or "").strip()}
        sections = []

        def add_section(heading, limit):
            index = text.find(heading)
            if index < 0:
                return
            section = text[index:].split("\n\n", 1)[0].strip()
            if section and section not in sections:
                sections.append(section[:limit])

        header_lines = [
            line for line in text.splitlines()
            if str(line or "").strip().startswith(("确认角色/稳定身份", "确认角色别名", "角色名统一规则"))
        ]
        if header_lines:
            sections.append("\n".join(header_lines[:6])[:3000])
        add_section("片尾结局硬事实：", 6000)
        add_section("电影解说主线段落表：", 11000)
        if "story_coverage" in issue_codes:
            add_section("剧情事实核验轨：", 4500)
        elif "word_count" in issue_codes or "length" in issue_codes:
            add_section("证据因果诊断：", 3500)
        compact = "\n\n".join(section for section in sections if section).strip()
        if compact:
            return compact[:22000]
        if len(text) <= 16000:
            return text
        return (text[:11000].rstrip() + "\n\n" + text[-5000:].lstrip()).strip()

    def collect_video_copywriting_agent_format_issues(self, script, chat_context=None, user_text="", target_info=None):
        current = str(script or "").replace("\r\n", "\n").strip()
        if not current:
            return [QualityIssue(
                code="format", message="模型没有返回可交付正文", severity="error",
                location="全文", expected="输出完整电影解说正文", actual="正文为空",
                repair_action="重新生成当前任务，不交付空结果。",
            )]
        verified_roles = set()
        for line in self.get_video_copywriting_verified_dialogue_lines(chat_context, max_items=500):
            match = re.match(r"^\[([^\]\n]{1,32})\]", line)
            if match:
                verified_roles.add(match.group(1).strip())
        invalid_roles = {"角色名", "说话人", "未确认", "待确认", "未知"}
        sentence_lines = self.should_video_copywriting_agent_use_sentence_lines(user_text, target_info)
        invalid_samples = []
        for raw_line in current.splitlines():
            line = str(raw_line or "").strip()
            if not line:
                continue
            bracket_match = re.match(r"^\[([^\]\n]{1,40})\](.*)$", line)
            if bracket_match:
                role = str(bracket_match.group(1) or "").strip()
                body = str(bracket_match.group(2) or "").strip()
                if role in invalid_roles or not body or re.match(r"^[：:]", body):
                    invalid_samples.append(line[:140])
                elif re.search(r"[（(](?:低声|小声|轻声|哭腔|怒吼|大喊|叹气|哽咽)[）)]", role + body[:24]):
                    invalid_samples.append(line[:140])
            elif re.match(r"^(?:原片对话|原声对白|原片对白)\s*[：:]", line):
                invalid_samples.append(line[:140])
            else:
                colon_match = re.match(r"^([^：:\s]{1,16})\s*[：:]\s*(\S.+)$", line)
                if colon_match and colon_match.group(1).strip() in verified_roles:
                    invalid_samples.append(line[:140])
                elif sentence_lines and len(re.findall(r"[。！？!?]+[”’\"]?", line)) > 1:
                    invalid_samples.append(line[:140])
            if len(invalid_samples) >= 5:
                break
        if re.search(r"<<<(?:SHUYING|END_SHUYING)|<\/?(?:shuying_final_script|final_script)>|^```", current, flags=re.I | re.M):
            invalid_samples.append("正文含模型内部结构标记")
        if not invalid_samples:
            return []
        return [QualityIssue(
            code="format", message="对白或正文格式不符合可直接交付要求", severity="error",
            location="；".join(invalid_samples[:3]),
            expected="对白统一使用 [角色名]台词；按用户要求一句一行；正文不含内部结构标记",
            actual="检测到错误对白格式、挤行或内部标记",
            repair_action="只修正列出的位置，不改正确剧情、角色名和真实对白原句。",
        )]

    def build_video_copywriting_agent_quality_payload(
        self, script, *, user_text="", target_info=None, chat_context=None, model_metrics=None, repair_rounds=0,
    ):
        current = str(script or "").strip()
        context = chat_context if isinstance(chat_context, dict) else {}
        metrics = normalize_script_metrics(model_metrics or context.get("agent_ai_metrics") or {})
        try:
            word_count = int(self.count_video_copywriting_script_chars_by_generation_rules(
                current, user_text=user_text, target_info=target_info,
            ) or 0)
        except Exception:
            word_count = int(self.count_video_copywriting_script_chars(current) or 0)
        stats = self.get_video_recognition_script_quality_review_stats(
            current, user_text=user_text, target_info=target_info, chat_context=context,
        )
        issues = self.collect_video_copywriting_agent_format_issues(
            current, context, user_text=user_text, target_info=target_info,
        )
        issues.extend(self.collect_video_copywriting_agent_story_coverage_issues(current, context))
        unmatched = stats.get("dialogue_unmatched_count")
        if unmatched:
            samples = [str(item or "").strip() for item in stats.get("dialogue_unmatched_sample") or [] if str(item or "").strip()]
            issues.append(QualityIssue(
                code="dialogue_evidence", message=f"检测到 {int(unmatched)} 条对白不在当前证据池",
                severity="error", location="；".join(samples[:3]) or "原片对白行",
                expected="每一条 [角色名]台词都逐句命中当前电影对白证据",
                actual=f"{int(unmatched)} 条未命中",
                repair_action="证据有同一句正确角色时原样校正角色；否则改成普通旁白或删除，不得新编台词。",
            ))
        similarity = None
        source = str(context.get("source_text") or context.get("current_script") or "").strip()
        if source and hasattr(self, "calculate_wash_similarity"):
            try:
                similarity = float(self.calculate_wash_similarity(source, current))
            except Exception:
                similarity = None
        payload = {
            "text": current,
            "word_count": word_count,
            "effective_word_count": word_count,
            "word_tolerance": 0,
            "increment_ratio": metrics.get("increment_ratio"),
            "dialogue_ratio": metrics.get("dialogue_ratio"),
            "source_dialogue_ratio": metrics.get("source_dialogue_ratio"),
            "ai_metrics": metrics,
            "causal_continuity_score": metrics.get("causal_continuity_score"),
            "originality_score": metrics.get("originality_score"),
            "retention_score": metrics.get("retention_score"),
            "reveal_payoff_score": metrics.get("reveal_payoff_score"),
            "repair_rounds": int(repair_rounds or 0),
            "quality_issues": [item.model_dump(mode="json") for item in issues],
            "dialogue_evidence_matched": stats.get("dialogue_matched_count"),
            "dialogue_evidence_unmatched": stats.get("dialogue_unmatched_count"),
        }
        if similarity is not None:
            payload["similarity"] = similarity
        return payload

    def review_video_copywriting_agent_quality(self, payload, *, user_text="", target_info=None, chat_context=None):
        requirements = self.get_video_copywriting_agent_quality_requirements(
            user_text=user_text, target_info=target_info, chat_context=chat_context,
        )
        runtime = getattr(self, "agent_runtime", None)
        quality_agent = getattr(getattr(runtime, "supervisor", None), "quality_agent", None) or QualityReviewAgent()
        return quality_agent.review(
            AgentComponent.VIDEO_COPYWRITING, True, payload, requirements=requirements,
        )

    def is_video_copywriting_agent_soft_delivery_report(self, report):
        hard_issues = [
            issue
            for issue in getattr(report, "issues", []) or []
            if str(getattr(issue, "severity", "") or "").strip().lower() == "error"
        ]
        if not hard_issues:
            return True
        soft_codes = getattr(QualityReviewAgent, "_SOFT_DELIVERY_CODES", set())
        return all(str(getattr(issue, "code", "") or "").strip() in soft_codes for issue in hard_issues)

    def call_video_copywriting_agent_targeted_repair(
        self, task_id, script, issues, *, user_text="", chat_context=None,
        model_candidates=None, used_model="", max_tokens=5200,
    ):
        context = chat_context if isinstance(chat_context, dict) else {}
        needs_dialogue = any(
            str(getattr(issue, "code", "") or "") in {"original_ratio", "dialogue_evidence"}
            for issue in (issues or [])
        )
        verified_dialogue = self.get_video_copywriting_verified_dialogue_lines(context) if needs_dialogue else []
        evidence_codes = {
            "story_coverage",
            "dialogue_evidence",
            "word_count",
            "length",
            "original_ratio",
            "causal_continuity",
            "originality",
            "retention",
            "reveal_payoff",
        }
        needs_evidence = any(str(getattr(issue, "code", "") or "") in evidence_codes for issue in (issues or []))
        evidence_reference = ""
        if needs_evidence:
            full_evidence_reference = str(
                context.get("writing_evidence_reference")
                or context.get("video_content_reference")
                or context.get("recognized_text")
                or ""
            ).strip()
            issue_codes = {str(getattr(issue, "code", "") or "") for issue in (issues or [])}
            evidence_reference = self.build_video_copywriting_agent_repair_evidence_reference(
                full_evidence_reference, issue_codes=issue_codes,
            )
            continuity_reference = format_project_continuity_ledger(
                context.get("project_continuity_ledger")
            )
            if continuity_reference:
                evidence_reference = "\n\n".join(
                    part for part in (continuity_reference, evidence_reference) if str(part or "").strip()
                )
            if full_evidence_reference and hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"定点修复证据已按问题压缩：{len(full_evidence_reference)} -> {len(evidence_reference)} 字，保留角色表、主线和片尾硬事实。"
                )
        messages = build_targeted_repair_messages(
            AgentComponent.VIDEO_COPYWRITING,
            script,
            issues,
            context=context,
            user_instruction=str(user_text or ""),
            verified_dialogue_lines=verified_dialogue,
            evidence_reference=evidence_reference,
        )
        candidates = list(model_candidates or [])
        selected = candidates[0] if candidates else used_model
        runtime_model = str(selected or used_model or "gpt-5.5").strip()
        provider_key = ""
        if hasattr(self, "parse_video_copywriting_model_candidate"):
            try:
                runtime_model, provider_key = self.parse_video_copywriting_model_candidate(runtime_model)
            except Exception:
                provider_key = ""
        if self.is_video_copywriting_chat_cancelled(task_id):
            raise RuntimeError("用户已取消当前文案生成。")
        ai = AIManager(self.ai_api)
        response = ai.chat(
            messages,
            provider_key=provider_key,
            model=runtime_model,
            temperature=0.1,
            max_tokens=max(3600, min(9000, int(max_tokens or 5200))),
            request_timeout=240,
            retries=1,
            retry_delays=(2.0,),
            task_kind="video_copywriting_targeted_repair",
        )
        plan = parse_repair_plan(ai.api.extract_text(response))
        result = apply_repair_plan(script, plan, verified_dialogue_lines=verified_dialogue)
        result.metrics = normalize_script_metrics(result.metrics)
        return result, runtime_model or used_model

    def run_video_copywriting_agent_quality_gate(
        self, task_id, script, *, user_text="", target_info=None, chat_context=None,
        model_candidates=None, used_model="", max_repair_rounds=2,
    ):
        current = self.normalize_video_copywriting_agent_sentence_lines(
            script, user_text=user_text, target_info=target_info,
        )
        if not current:
            raise RuntimeError("模型没有返回可用正文，请重新生成。")
        context = chat_context if isinstance(chat_context, dict) else {}
        metrics = normalize_script_metrics(context.get("agent_ai_metrics") or {})
        if context.get("skip_video_copywriting_post_generation_ai_review"):
            payload = self.build_video_copywriting_agent_quality_payload(
                current, user_text=user_text, target_info=target_info, chat_context=context,
                model_metrics=metrics, repair_rounds=0,
            )
            inline_payload = context.get("agent_quality_payload")
            if isinstance(inline_payload, dict):
                payload["quality_review"] = inline_payload.get("quality_review")
                payload["source"] = inline_payload.get("source") or "inline_generation_metrics"
            else:
                payload["source"] = "inline_generation_metrics"
            payload["enforce_metric_blocking"] = True
            report = self.review_video_copywriting_agent_quality(
                payload, user_text=user_text, target_info=target_info, chat_context=context,
            )
            repairable = QualityReviewAgent.repairable_issues(report)
            if report.passed:
                payload.pop("enforce_metric_blocking", None)
                report = self.review_video_copywriting_agent_quality(
                    payload, user_text=user_text, target_info=target_info, chat_context=context,
                )
                context["agent_ai_metrics"] = dict(metrics)
                context["agent_quality_payload"] = dict(payload)
                context["agent_quality_report"] = report.model_dump(mode="json")
                self.video_copywriting_active_chat_context = dict(context)
                self.append_backend_log("视频文案隐藏质检已承接，统一质检本地指标通过，本轮不再执行二次修复。")
                return current, used_model, payload, report
            if not repairable and self.is_video_copywriting_agent_soft_delivery_report(report):
                hard_issues = [issue for issue in report.issues if issue.severity == "error"]
                payload.pop("enforce_metric_blocking", None)
                payload["quality_delivery_warning"] = True
                payload["quality_issue_codes"] = [
                    str(getattr(issue, "code", "") or "").strip()
                    for issue in hard_issues
                    if str(getattr(issue, "code", "") or "").strip()
                ]
                payload["quality_issue_messages"] = [
                    str(getattr(issue, "message", "") or "").strip()
                    for issue in hard_issues
                    if str(getattr(issue, "message", "") or "").strip()
                ]
                report = self.review_video_copywriting_agent_quality(
                    payload, user_text=user_text, target_info=target_info, chat_context=context,
                )
                context["agent_ai_metrics"] = dict(metrics)
                context["agent_quality_payload"] = dict(payload)
                context["agent_quality_report"] = report.model_dump(mode="json")
                self.video_copywriting_active_chat_context = dict(context)
                detail = "；".join(payload.get("quality_issue_messages") or []) or "存在机械指标偏差"
                self.append_backend_log(
                    f"视频文案隐藏质检已承接，统一质检记录交付提醒：{detail}",
                    level="WARN",
                )
                return current, used_model, payload, report
            self.append_backend_log(
                "视频文案隐藏质检已返回，但本地统一质检发现需要定点修复的硬项，将继续执行修复。",
                level="WARN",
            )
        repair_rounds = 0
        max_repair_rounds = max(0, int(max_repair_rounds or 0))
        for repair_index in range(max_repair_rounds + 1):
            if self.is_video_copywriting_chat_cancelled(task_id):
                raise RuntimeError("用户已取消当前文案生成。")
            payload = self.build_video_copywriting_agent_quality_payload(
                current, user_text=user_text, target_info=target_info, chat_context=context,
                model_metrics=metrics, repair_rounds=repair_rounds,
            )
            payload["enforce_metric_blocking"] = True
            report = self.review_video_copywriting_agent_quality(
                payload, user_text=user_text, target_info=target_info, chat_context=context,
            )
            if report.passed:
                break
            repairable = QualityReviewAgent.repairable_issues(report)
            if repair_index >= max_repair_rounds or not repairable:
                break
            labels = "、".join(dict.fromkeys(issue.code for issue in repairable))
            self.append_backend_log(
                f"视频文案统一质检未通过：{labels or '硬项'}；正在执行定点修复 {repair_index + 1}/{max_repair_rounds}。",
                level="WARN",
            )
            self.after_video_copywriting_chat_task(
                task_id,
                lambda round_no=repair_index + 1: (
                    self.set_video_copywriting_pending_stage(
                        f"正在定点修复硬项 {round_no}/{max_repair_rounds}",
                        "只修改质检定位到的句子，不会重新生成整篇文案。",
                        preserve_draft=True,
                    ),
                    self.set_video_copywriting_status("正在验收并定点修复", "#ffd863"),
                ),
            )
            requirements = self.get_video_copywriting_agent_quality_requirements(
                user_text=user_text, target_info=target_info, chat_context=context,
            )
            current_count = int(payload.get("effective_word_count") or 0)
            if requirements.word_exact is not None:
                deficit = max(0, int(requirements.word_exact) - current_count)
            elif requirements.word_min is not None:
                deficit = max(0, int(requirements.word_min) - current_count)
            else:
                deficit = 0
            repair_result, repair_model = self.call_video_copywriting_agent_targeted_repair(
                task_id,
                current,
                repairable,
                user_text=user_text,
                chat_context=context,
                model_candidates=model_candidates,
                used_model=used_model,
                max_tokens=max(4200, min(9000, deficit * 2 + 2200)),
            )
            if repair_result.applied <= 0 and not repair_result.metrics:
                self.append_backend_log(
                    "视频文案定点修复没有返回可应用的唯一锚点或语义统计，已停止自动修改。",
                    level="WARN",
                )
                break
            current = self.normalize_video_copywriting_agent_sentence_lines(
                repair_result.text or current, user_text=user_text, target_info=target_info,
            )
            returned_metrics = {
                key: value for key, value in repair_result.metrics.items() if value is not None
            }
            metrics.update(returned_metrics)
            score_field_by_code = {
                "causal_continuity": "causal_continuity_score",
                "originality": "originality_score",
                "retention": "retention_score",
                "reveal_payoff": "reveal_payoff_score",
            }
            missing_rechecks = []
            repaired_codes = {str(issue.code or "").strip() for issue in repairable}
            for issue_code, score_field in score_field_by_code.items():
                if issue_code in repaired_codes and score_field not in returned_metrics:
                    metrics.pop(score_field, None)
                    missing_rechecks.append(score_field)
            if missing_rechecks:
                self.append_backend_log(
                    "定点修复已改变正文，但模型未回传对应新质量分；已丢弃失效旧分，"
                    "避免用修复前分数重复判错：" + "、".join(missing_rechecks),
                    level="WARN",
                )
            context["agent_ai_metrics"] = dict(metrics)
            repair_rounds += 1
            used_model = repair_model or used_model
            self.append_backend_log(
                f"视频文案定点修复 {repair_rounds}/{max_repair_rounds} 完成：应用 {repair_result.applied} 个锚点补丁。"
            )
        payload = self.build_video_copywriting_agent_quality_payload(
            current, user_text=user_text, target_info=target_info, chat_context=context,
            model_metrics=metrics, repair_rounds=repair_rounds,
        )
        payload["enforce_metric_blocking"] = True
        report = self.review_video_copywriting_agent_quality(
            payload, user_text=user_text, target_info=target_info, chat_context=context,
        )
        if not report.passed and self.is_video_copywriting_agent_soft_delivery_report(report):
            hard_issues = [issue for issue in report.issues if issue.severity == "error"]
            payload.pop("enforce_metric_blocking", None)
            payload["quality_delivery_warning"] = True
            payload["quality_issue_codes"] = [
                str(getattr(issue, "code", "") or "").strip()
                for issue in hard_issues
                if str(getattr(issue, "code", "") or "").strip()
            ]
            payload["quality_issue_messages"] = [
                str(getattr(issue, "message", "") or "").strip()
                for issue in hard_issues
                if str(getattr(issue, "message", "") or "").strip()
            ]
            report = self.review_video_copywriting_agent_quality(
                payload, user_text=user_text, target_info=target_info, chat_context=context,
            )
        context["agent_ai_metrics"] = dict(metrics)
        context["agent_quality_payload"] = dict(payload)
        context["agent_quality_report"] = report.model_dump(mode="json")
        self.video_copywriting_active_chat_context = dict(context)
        self.video_copywriting_last_script_quality_review = report.model_dump(mode="json")
        if not report.passed:
            hard_issues = [issue.message for issue in report.issues if issue.severity == "error"]
            raise RuntimeError(
                f"文案生成经过最多 {max_repair_rounds} 轮定点修复仍未达到硬性要求："
                + "；".join(hard_issues[:5])
                + "。请重新生成。"
            )
        if payload.get("quality_delivery_warning"):
            messages = [str(item).strip() for item in payload.get("quality_issue_messages") or [] if str(item).strip()]
            detail = "；".join(messages[:4]) or "存在机械指标偏差"
            self.append_backend_log(
                f"视频文案统一质检有交付提醒，正文已保留并可继续使用：{detail}",
                level="WARN",
            )
        else:
            self.append_backend_log(
                f"视频文案统一质检通过：有效正文 {payload.get('effective_word_count', 0)} 字，定点修复 {repair_rounds} 轮。"
            )
        return current, used_model, payload, report
