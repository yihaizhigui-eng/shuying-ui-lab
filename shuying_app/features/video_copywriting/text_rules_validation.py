# -*- coding: utf-8 -*-
"""Read-only validation for generated video-copywriting scripts."""

from __future__ import annotations

import re


VIDEO_COPYWRITING_ORIGINAL_RATIO_STRICT_TOLERANCE = 0.5


def configure_text_rules_validation_dependencies(**deps):
    global VIDEO_COPYWRITING_ORIGINAL_RATIO_STRICT_TOLERANCE
    VIDEO_COPYWRITING_ORIGINAL_RATIO_STRICT_TOLERANCE = deps.get(
        "VIDEO_COPYWRITING_ORIGINAL_RATIO_STRICT_TOLERANCE",
        VIDEO_COPYWRITING_ORIGINAL_RATIO_STRICT_TOLERANCE,
    )


class VideoCopywritingTextRulesValidationMixin:
    def has_video_copywriting_internal_audit_leak(self, text):
        internal_pattern = re.compile(
            r"(写作证据|完整写作证据|剧情骨架|画面细节轨|写作事件轨|对白证据|可用原声段|"
            r"剪辑参考|口播拍点|精讲|略讲|合并讲|电影解说主线段落表|"
            r"证据里的台词|这里证据|当前剧情|无锚点|无法补齐|模型返回|提示词|用户本轮|"
            r"执行合约|质量门|识别字段|后台审计|本地清理)"
        )
        for raw_line in str(text or "").splitlines():
            line = str(raw_line or "").strip()
            if not line or self.is_video_copywriting_dialogue_line(line):
                continue
            if hasattr(self, "match_video_copywriting_internal_bracket_label_line"):
                match = self.match_video_copywriting_internal_bracket_label_line(line)
                if match:
                    label = match.group(1)
                    if not (
                        hasattr(self, "is_video_copywriting_customer_increment_label_name")
                        and self.is_video_copywriting_customer_increment_label_name(label)
                    ):
                        return True
            if internal_pattern.search(re.sub(r"\s+", "", line)):
                return True
        return False

    def get_video_copywriting_original_ratio_bounds(self):
        requirement = getattr(self, "video_copywriting_current_original_ratio_requirement", {})
        if isinstance(requirement, dict) and requirement.get("target") is not None:
            try:
                return (
                    float(requirement.get("target")),
                    float(requirement.get("lower")),
                    float(requirement.get("upper")),
                )
            except Exception:
                pass
        target = self.get_video_copywriting_original_ratio_percent()
        if target is None:
            return None, None, None
        tolerance = VIDEO_COPYWRITING_ORIGINAL_RATIO_STRICT_TOLERANCE
        return (
            float(target),
            max(0.0, float(target) - tolerance),
            min(30.0, float(target) + tolerance),
        )

    def has_video_copywriting_dialogue_performance_marks(self, text):
        performance_pattern = (
            r"哽咽|哭腔|带哭腔|抽泣|哭泣|啜泣|含泪|流泪|低声|小声|轻声|"
            r"压低声音|颤声|颤抖|喘息|冷笑|苦笑|怒吼|大喊|尖叫|叹气|叹息|"
            r"迟疑|犹豫|激动|愤怒|生气|害怕|恐惧|慌张|崩溃|无奈"
        )
        for raw_line in str(text or "").splitlines():
            line = str(raw_line or "").strip()
            if not self.is_video_copywriting_dialogue_line(line):
                continue
            if re.search(rf"^\[[^\]\n]{{1,40}}\]\s*[（(]\s*(?:{performance_pattern})\s*[）)]\s*[:：]?", line):
                return True
            if re.search(rf"^\[[^\]\n（）()]{{1,30}}\s*[（(]\s*(?:{performance_pattern})\s*[）)]\]\s*[:：]?", line):
                return True
            if re.search(
                rf"^\[[^\]\n]{{1,40}}\]\s*(?:{performance_pattern})(?:地)?"
                rf"(?:说|问|喊|吼|叫|回答|回应|开口|哭|笑)?\s*[:：]",
                line,
            ):
                return True
        return False

    def is_video_copywriting_blocking_validation_issue(self, issue):
        text = str(issue or "").strip()
        if not text:
            return False
        hard_patterns = (
            r"AI 接口没有生成可用文案",
            r"模型返回的是过程说明",
            r"漏出后台证据、模型或规则执行话",
            r"滚动字幕/名单类画面噪声|识别缓存|模型幻觉污染",
            r"按本轮口径正文约 .*低于目标下限",
            r"原片对白里仍混有环境声、画面动作或错位 ASR",
            r"原片对白行仍混有.*表演动作标注",
            r"原片对白里仍有泛角色名或不稳定说话人",
            r"原片对白不在可引用证据池",
            r"增量标签不符合用户要求",
        )
        return any(re.search(pattern, text) for pattern in hard_patterns)

    def format_video_copywriting_hard_length_issue(self, body_chars, target_min=0, target_max=0):
        try:
            body_chars = int(body_chars or 0)
            target_min = int(target_min or 0)
            target_max = int(target_max or 0)
        except Exception:
            body_chars = target_min = target_max = 0
        if body_chars <= 0:
            return ""
        tolerance_base = target_max or target_min
        if tolerance_base <= 0:
            return ""
        under_tolerance_ratio = 0.05 if tolerance_base <= 4500 else 0.03
        under_tolerance = max(80, int(tolerance_base * under_tolerance_ratio))
        if target_min and body_chars + under_tolerance < target_min:
            return f"用户提示词未完全落实：按本轮口径正文约 {body_chars} 字，低于目标下限 {target_min}。"
        if target_max and body_chars > target_max:
            over_tolerance_ratio = 0.10 if target_max <= 4500 else 0.08
            over_tolerance_floor = 260 if target_max <= 4500 else 600
            over_tolerance = max(over_tolerance_floor, int(target_max * over_tolerance_ratio))
            if body_chars - over_tolerance > target_max:
                return (
                    f"字数偏多提示：按本轮口径正文约 {body_chars} 字，"
                    f"超过用户目标上限 {target_max} 较多；不会阻断交付。"
                )
        return ""

    def collect_video_copywriting_delivery_hard_issues(
        self,
        text,
        user_text="",
        target_info=None,
        chat_context=None,
    ):
        current = str(text or "").strip()
        if not current:
            return ["AI 接口没有生成可用文案。"]
        info = target_info if isinstance(target_info, dict) else {}
        if not info and hasattr(self, "get_video_copywriting_generation_target_info"):
            try:
                info = self.get_video_copywriting_generation_target_info(user_text)
            except Exception:
                info = {}
        info = info if isinstance(info, dict) else {}
        try:
            body_chars = int(
                self.count_video_copywriting_script_chars_by_generation_rules(
                    current,
                    user_text=user_text,
                    target_info=info,
                )
            )
        except Exception:
            try:
                body_chars = int(self.count_video_copywriting_script_chars(current))
            except Exception:
                body_chars = len(re.sub(r"\s+", "", current))
        try:
            target_min = int(info.get("min", 0) or 0)
            target_max = int(info.get("max", 0) or 0)
        except Exception:
            target_min = target_max = 0
        length_issue = self.format_video_copywriting_hard_length_issue(body_chars, target_min, target_max)
        _ = chat_context
        return [length_issue] if length_issue else []

    def find_video_copywriting_invalid_increment_labels(self, text, user_text=""):
        user_text = str(user_text or "")
        current = str(text or "")
        if not current or not re.search(
            r"(\[增量类型\]|\[[^\]]*增量[^\]]*\]|增量标签|增量标记|标记位置)",
            user_text,
        ):
            return []
        allowed = {
            "逻辑分析增量",
            "动机分析增量",
            "伏笔解读增量",
            "镜头语言增量",
            "电影剧情以外的信息增量",
            "个人拆解分析人物心里增量",
            "导演为什么这么做增量",
        }
        for label in re.findall(r"\[([^\]\n]{1,40}增量[^\]\n]{0,20})\]", user_text):
            label = re.sub(r"\s+", "", str(label or "")).strip()
            if label and not re.search(r"增量(?:判断|占比|统计|说明|审查)", label):
                allowed.add(label)
        invalid = []
        for label in re.findall(r"\[([^\]\n]{1,40}增量[^\]\n]{0,20})\]", current):
            clean = re.sub(r"\s+", "", str(label or "")).strip()
            if not clean or re.search(r"增量(?:判断|占比|统计|说明|审查)", clean):
                continue
            if clean not in allowed and clean not in user_text:
                invalid.append(clean)
        return list(dict.fromkeys(invalid))

    def collect_video_copywriting_mechanical_validation_issues(
        self,
        text,
        user_text="",
        target_info=None,
        chat_context=None,
    ):
        current = str(text or "").strip()
        if not current:
            return ["AI 接口没有生成可用文案。"]
        issues = []
        if self.is_video_copywriting_internal_process_reply(current):
            issues.append("模型返回的是过程说明，不是最终文案。")
        if self.has_video_copywriting_internal_audit_leak(current):
            issues.append("正文仍漏出后台证据、模型或规则执行话，不是客户可直接使用的电影解说。")
        if hasattr(self, "has_video_copywriting_rolling_credit_noise") and self.has_video_copywriting_rolling_credit_noise(current):
            issues.append("正文混入滚动字幕/名单类画面噪声，疑似识别缓存或模型幻觉污染。")
        if self.has_video_copywriting_dialogue_performance_marks(current):
            issues.append("原片对白行仍混有哽咽/哭腔/低声说等表演动作标注，需要移到普通解说里。")
        if self.has_video_copywriting_generic_dialogue_roles(current):
            issues.append("原片对白里仍有泛角色名或不稳定说话人，需要改为可靠角色名或删除。")
        invalid_increment_labels = self.find_video_copywriting_invalid_increment_labels(current, user_text=user_text)
        if invalid_increment_labels:
            issues.append(
                "增量标签不符合用户要求，模型自造了未指定标签："
                + "、".join(invalid_increment_labels[:6])
            )

        evidence = []
        if hasattr(self, "get_video_copywriting_dialogue_evidence"):
            try:
                evidence = self.get_video_copywriting_dialogue_evidence(chat_context, max_items=1000)
            except Exception:
                evidence = []
        unmatched_dialogue = []
        if evidence and hasattr(self, "find_video_copywriting_complete_dialogue_evidence_match"):
            for raw_line in current.splitlines():
                line = str(raw_line or "").strip()
                if not line or not self.is_video_copywriting_dialogue_line(line):
                    continue
                match = re.match(r"^\s*\[([^\]\n]{1,40})\]\s*(.+?)\s*$", line)
                if not match:
                    continue
                role = str(match.group(1) or "").strip()
                body = str(match.group(2) or "").strip()
                if not body:
                    continue
                try:
                    found = self.find_video_copywriting_complete_dialogue_evidence_match(body, evidence, role=role)
                except Exception:
                    found = None
                if not found:
                    unmatched_dialogue.append(line)
                    if len(unmatched_dialogue) >= 5:
                        break
        if unmatched_dialogue:
            issues.append(
                "原片对白不在可引用证据池中，疑似编造或改写台词："
                + "；".join(unmatched_dialogue[:3])
            )
        _ = target_info
        return issues

    def validate_video_copywriting_final_script(
        self,
        text,
        user_text="",
        target_info=None,
        chat_context=None,
        strict=True,
    ):
        current = str(text or "").strip()
        issues = self.collect_video_copywriting_mechanical_validation_issues(
            current,
            user_text=user_text,
            target_info=target_info,
            chat_context=chat_context,
        )
        issues.extend(
            self.collect_video_copywriting_delivery_hard_issues(
                current,
                user_text=user_text,
                target_info=target_info,
                chat_context=chat_context,
            )
        )
        blocking_issues = [issue for issue in issues if self.is_video_copywriting_blocking_validation_issue(issue)]
        _ = strict
        return not blocking_issues, issues
