# -*- coding: utf-8 -*-
"""Shared quality agent that normalizes component results into one report."""

from __future__ import annotations

from typing import Any

from ..contracts import AgentComponent, AgentRequirements, QualityIssue, QualityReport


class QualityReviewAgent:
    display_name = "统一质检 Agent"
    _SOFT_DELIVERY_COMPONENTS = {
        AgentComponent.SELECTED,
        AgentComponent.WASH,
        AgentComponent.VIDEO_COPYWRITING,
    }
    _SOFT_DELIVERY_CODES = {
        "word_count",
        "length",
        "increment_ratio",
        "increment_ratio_missing",
        "original_ratio",
        "original_ratio_missing",
        "similarity",
        "ending",
        "ending_word_count",
        "ending_word_count_missing",
        "density",
        "humanization",
    }

    @staticmethod
    def _number(value: Any) -> float | None:
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _outside(value: float, low: float | None, high: float | None) -> bool:
        return (low is not None and value < low) or (high is not None and value > high)

    @staticmethod
    def _range_text(low: float | None, high: float | None, suffix: str = "") -> str:
        if low is None and high is None:
            return ""
        if low == high:
            return f"{low:g}{suffix}"
        return f"{low if low is not None else '不限'}-{high if high is not None else '不限'}{suffix}"

    @classmethod
    def _soft_delivery_enabled(cls, component: AgentComponent, payload: Any) -> bool:
        if component not in cls._SOFT_DELIVERY_COMPONENTS:
            return False
        if not isinstance(payload, dict):
            return False
        return not bool(payload.get("enforce_metric_blocking"))

    @classmethod
    def _delivery_severity(
        cls,
        component: AgentComponent,
        payload: Any,
        code: str,
        severity: str,
    ) -> str:
        normalized = str(severity or "warning").strip().lower()
        if (
            normalized == "error"
            and cls._soft_delivery_enabled(component, payload)
            and str(code or "").strip() in cls._SOFT_DELIVERY_CODES
        ):
            return "warning"
        return normalized

    def review(
        self,
        component: AgentComponent,
        success: bool,
        payload: Any,
        requirements: AgentRequirements | dict[str, Any] | None = None,
    ) -> QualityReport:
        if isinstance(requirements, dict):
            requirements = AgentRequirements.model_validate(requirements)
        requirements = requirements or AgentRequirements()
        if not success:
            return QualityReport(
                passed=False,
                issues=[
                    QualityIssue(
                        code="component_failed",
                        message=str(payload or "组件任务执行失败")[:500],
                        severity="error",
                        location="组件主流程",
                        expected="成功生成可交付结果",
                        actual="任务失败",
                        repair_action="保留已成功结果；由用户重新发起当前任务，不交付半成品。",
                    )
                ],
            )
        if not isinstance(payload, dict):
            return QualityReport(passed=True)

        issues: list[QualityIssue] = []
        metrics = {
            key: payload.get(key)
            for key in (
                "word_count",
                "effective_word_count",
                "similarity",
                "increment_ratio",
                "dialogue_ratio",
                "source_dialogue_ratio",
                "ending_type",
                "ending_char_count",
                "causal_continuity_score",
                "originality_score",
                "retention_score",
                "reveal_payoff_score",
            )
            if key in payload
        }

        word_count = self._number(payload.get("effective_word_count"))
        if word_count is None:
            word_count = self._number(payload.get("word_count"))
        word_low = float(requirements.word_min) if requirements.word_min is not None else None
        word_high = float(requirements.word_max) if requirements.word_max is not None else None
        if requirements.word_exact is not None:
            tolerance = max(0, int(payload.get("word_tolerance", 0) or 0))
            word_low = float(requirements.word_exact - tolerance)
            word_high = float(requirements.word_exact + tolerance)
        if word_count is not None and self._outside(word_count, word_low, word_high):
            is_word_over = word_high is not None and word_count > word_high
            message = "有效正文字数略超出任务单要求" if is_word_over else "有效正文字数未达到任务单要求"
            repair_action = (
                "文案已完整生成，可展示为黄色提醒；用户需要更贴近字数时再压缩低信息句。"
                if is_word_over
                else "只在对应剧情节点分散补写，不得整篇重写。"
            )
            issues.append(
                QualityIssue(
                    code="word_count",
                    message=message,
                    severity=self._delivery_severity(
                        component,
                        payload,
                        "word_count",
                        "warning" if is_word_over else "error",
                    ),
                    location="全文容量",
                    expected=self._range_text(word_low, word_high, "字"),
                    actual=f"{word_count:g}字",
                    repair_action=repair_action,
                )
            )

        ending_low = (
            float(requirements.ending_word_min)
            if requirements.ending_word_min is not None
            else None
        )
        ending_high = (
            float(requirements.ending_word_max)
            if requirements.ending_word_max is not None
            else None
        )
        ending_count = self._number(payload.get("ending_char_count"))
        ending_pending = bool(payload.get("ending_pending"))
        if requirements.ending_type and ending_count is None and not ending_pending:
            issues.append(
                QualityIssue(
                    code="ending_word_count_missing",
                    message="结尾任务已启用，但组件没有返回独立结尾字数",
                    severity=self._delivery_severity(component, payload, "ending_word_count_missing", "error"),
                    location="独立结尾区域",
                    expected=self._range_text(ending_low, ending_high, "字"),
                    actual="未获取",
                    repair_action="只重新提取或生成结尾区域，不得改动剧情正文。",
                )
            )
        elif ending_count is not None and self._outside(ending_count, ending_low, ending_high):
            issues.append(
                QualityIssue(
                    code="ending_word_count",
                    message="独立结尾字数未达到任务单硬要求",
                    severity=self._delivery_severity(component, payload, "ending_word_count", "error"),
                    location="独立结尾区域",
                    expected=self._range_text(ending_low, ending_high, "字"),
                    actual=f"{ending_count:g}字",
                    repair_action="只重写并替换结尾区域，不得增删或重写剧情正文。",
                )
            )

        increment_ratio = self._number(payload.get("increment_ratio"))
        increment_low = requirements.increment_ratio_min
        increment_high = requirements.increment_ratio_max
        if increment_ratio is not None and self._outside(increment_ratio, increment_low, increment_high):
            issues.append(
                QualityIssue(
                    code="increment_ratio",
                    message="模型返回的语义增量占比未达标",
                    severity=self._delivery_severity(component, payload, "increment_ratio", "error"),
                    location="全文分散增量位置",
                    expected=self._range_text(increment_low, increment_high, "%"),
                    actual=f"{increment_ratio:g}%",
                    repair_action="只调整贴住当前剧情事实的分析句，低则分散补缺口，高则压缩空泛分析。",
                )
            )
        elif increment_ratio is None and (increment_low is not None or increment_high is not None):
            issues.append(
                QualityIssue(
                    code="increment_ratio_missing",
                    message="模型没有返回语义增量占比",
                    severity=self._delivery_severity(component, payload, "increment_ratio_missing", "error"),
                    location="软件内部统计块",
                    expected=self._range_text(increment_low, increment_high, "%"),
                    actual="未获取",
                    repair_action="只补取模型语义统计，不用本地关键词估算，不改正文。",
                )
            )

        dialogue_ratio = self._number(payload.get("dialogue_ratio"))
        source_dialogue_ratio = self._number(payload.get("source_dialogue_ratio"))
        dialogue_low = requirements.original_ratio_min
        dialogue_high = requirements.original_ratio_max
        if dialogue_low is None and dialogue_high is None and source_dialogue_ratio is not None:
            tolerance = float(payload.get("dialogue_ratio_tolerance", 1.5) or 1.5)
            dialogue_low = max(0.0, source_dialogue_ratio - tolerance)
            dialogue_high = source_dialogue_ratio + tolerance
        if dialogue_ratio is not None and self._outside(dialogue_ratio, dialogue_low, dialogue_high):
            issues.append(
                QualityIssue(
                    code="original_ratio",
                    message="模型返回的原片/真实对白占比未达标",
                    severity=self._delivery_severity(component, payload, "original_ratio", "error"),
                    location="原片对白分布",
                    expected=self._range_text(dialogue_low, dialogue_high, "%"),
                    actual=f"{dialogue_ratio:g}%",
                    repair_action="只在原剧情节点取舍已验证对白；不得编台词、改台词或跨场搬运。",
                )
            )
        elif dialogue_ratio is None and (
            dialogue_low is not None
            or dialogue_high is not None
            or component in {AgentComponent.SELECTED, AgentComponent.WASH}
        ):
            issues.append(
                QualityIssue(
                    code="original_ratio_missing",
                    message="模型没有返回原片/真实对白占比",
                    severity=self._delivery_severity(component, payload, "original_ratio_missing", "error"),
                    location="软件内部统计块",
                    expected=(
                        self._range_text(dialogue_low, dialogue_high, "%")
                        or "返回 source_dialogue_ratio 与 dialogue_ratio"
                    ),
                    actual="未获取",
                    repair_action="只补取模型语义统计，不用本地关键词估算，不改正文。",
                )
            )
        elif component in {AgentComponent.SELECTED, AgentComponent.WASH} and source_dialogue_ratio is None:
            issues.append(
                QualityIssue(
                    code="original_ratio_missing",
                    message="模型没有返回原稿真实对白占比",
                    severity=self._delivery_severity(component, payload, "original_ratio_missing", "error"),
                    location="软件内部统计块",
                    expected="同时返回 source_dialogue_ratio 与 dialogue_ratio",
                    actual="source_dialogue_ratio 未获取",
                    repair_action="只补取模型语义统计，不改正文。",
                )
            )

        similarity = self._number(payload.get("similarity"))
        if similarity is not None and requirements.similarity_limit is not None and similarity > requirements.similarity_limit:
            issues.append(
                QualityIssue(
                    code="similarity",
                    message="本地相似度超过任务单上限",
                    severity=self._delivery_severity(component, payload, "similarity", "error"),
                    location="普通解说高相似句",
                    expected=f"不超过 {requirements.similarity_limit:g}%",
                    actual=f"{similarity:g}%",
                    repair_action="只改高相似普通解说句的骨架和切入角度，真实对白保持不变。",
                )
            )

        quality_score_min = self._number(payload.get("quality_score_min"))
        if quality_score_min is None:
            quality_score_min = 75.0
        score_fields = (
            (
                "causal_continuity_score",
                "causal_continuity",
                "因果连续性不足",
                "剧情拍点",
                "补清触发原因、人物选择和直接后果，只修改发生断裂的段落。",
            ),
            (
                "originality_score",
                "originality",
                "普通解说原创重构不足",
                "高相似普通解说句",
                "只重构普通解说的观察角度、主语和因果承接，真实对白与事实不改。",
            ),
            (
                "retention_score",
                "retention",
                "中段观看动力不足",
                "局势停滞段落",
                "只在停滞位置补入新的动作、信息或具体压力，不堆反问和刺激词。",
            ),
            (
                "reveal_payoff_score",
                "reveal_payoff",
                "悬念提出与兑现不足",
                "悬念与答案位置",
                "把答案放回证据实际揭示的位置，补齐未兑现问题并删除提前剧透。",
            ),
        )
        existing_codes = {item.code for item in issues}
        hard_score_threshold = max(55.0, quality_score_min - 10.0)
        for field, code, message, location, repair_action in score_fields:
            score = self._number(payload.get(field))
            if score is None or score >= quality_score_min or code in existing_codes:
                continue
            issues.append(
                QualityIssue(
                    code=code,
                    message=message,
                    severity="error" if score < hard_score_threshold else "warning",
                    location=location,
                    expected=f"不低于 {quality_score_min:g} 分",
                    actual=f"{score:g} 分",
                    repair_action=repair_action,
                )
            )

        issue_fields = (
            ("length_issue", "word_count", "字数检查", "error", "全文容量", "只在对应剧情节点定点增删。"),
            ("density_issue", "density", "叙事密度检查", "warning", "剧情拍点", "压缩空泛分析，补回被概括的重要动作和因果。"),
            ("ending_repair_reason", "ending", "结尾检查", "error", "全文结尾", "只替换或补齐结尾范围，不动前文。"),
            ("increment_repair_reason", "increment", "增量检查", "warning", "语义统计", "只补取统计或定点调整增量，不整篇重写。"),
        )
        existing_codes = {item.code for item in issues}
        for field, code, label, severity, location, repair_action in issue_fields:
            message = str(payload.get(field) or "").strip()
            if message and code not in existing_codes:
                issue_severity = self._delivery_severity(component, payload, code, severity)
                issues.append(
                    QualityIssue(
                        code=code,
                        message=f"{label}：{message[:500]}",
                        severity=issue_severity,
                        location=location,
                        repair_action=repair_action,
                    )
                )
        for raw_issue in payload.get("quality_issues") or []:
            try:
                issue = raw_issue if isinstance(raw_issue, QualityIssue) else QualityIssue.model_validate(raw_issue)
            except Exception:
                continue
            if issue.code not in {item.code for item in issues}:
                severity = self._delivery_severity(component, payload, issue.code, issue.severity)
                if severity != issue.severity:
                    issue = issue.model_copy(update={"severity": severity})
                issues.append(issue)
        return QualityReport(
            passed=not any(item.severity == "error" for item in issues),
            issues=issues,
            metrics=metrics,
            repair_rounds=int(payload.get("repair_rounds", 0) or 0),
        )

    @staticmethod
    def repairable_issues(report: QualityReport) -> list[QualityIssue]:
        repairable_codes = {
            "word_count",
            "length",
            "increment_ratio",
            "increment_ratio_missing",
            "original_ratio",
            "original_ratio_missing",
            "similarity",
            "ending",
            "ending_word_count",
            "ending_word_count_missing",
            "story_coverage",
            "dialogue_evidence",
            "format",
            "humanization",
            "user_requirement",
            "causal_continuity",
            "originality",
            "retention",
            "reveal_payoff",
        }
        return [
            issue
            for issue in report.issues
            if issue.severity == "error" and issue.code in repairable_codes
        ]
