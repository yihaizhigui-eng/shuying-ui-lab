# -*- coding: utf-8 -*-
"""Full writing-evidence movie commentary prompt."""

from __future__ import annotations

import re

from shuying_app.agent_runtime.contracts import AgentComponent
from shuying_app.agent_runtime.prompting import build_agent_quality_protocol_block, build_agent_task_contract_block
from shuying_app.features.ai_metrics import METRICS_END, METRICS_START
from shuying_app.features.video_copywriting.project_continuity import (
    build_project_continuity_ledger,
    format_project_continuity_ledger,
)


class VideoCopywritingGenerationPromptMessagesMixin:
    def parse_video_copywriting_percent_range_numbers(self, ratio_text, default_low=None, default_high=None):
        ratio_text = str(ratio_text or "")
        nums = [float(item) for item in re.findall(r"\d+(?:\.\d+)?", ratio_text)]
        if nums:
            low, high = min(nums), max(nums)
            if high <= 1:
                low *= 100
                high *= 100
            return float(low), float(high)
        if default_low is None or default_high is None:
            return None, None
        return float(default_low), float(default_high)


    def build_video_copywriting_dynamic_budget_plan(self, profile, user_text="", target_count=None):
        profile = profile if isinstance(profile, dict) else {}
        target_info = target_count if isinstance(target_count, dict) else profile.get("target_info")
        target_info = target_info if isinstance(target_info, dict) else {}
        if not target_info and hasattr(self, "parse_video_copywriting_target_word_range"):
            try:
                target_info = self.parse_video_copywriting_target_word_range(user_text)
            except Exception:
                target_info = {}
        target = int(target_info.get("target", 0) or 0)
        minimum = int(target_info.get("min", 0) or 0)
        maximum = int(target_info.get("max", 0) or 0)
        if target <= 0 and (minimum or maximum):
            target = int((minimum + maximum) / 2)
        if target <= 0:
            return {
                "target": 0,
                "min": 0,
                "max": 0,
                "increment_requested": bool(profile.get("increment_requested")),
                "increment_has_ratio": False,
                "increment_low": None,
                "increment_high": None,
                "increment_target": 0.0,
                "increment_min_chars": 0,
                "increment_max_chars": 0,
                "increment_prompt_base_chars": 0,
                "increment_prompt_low_percent": 0.0,
                "increment_prompt_high_percent": 0.0,
                "increment_prompt_min_chars": 0,
                "increment_prompt_max_chars": 0,
                "increment_prompt_target_chars": 0,
                "increment_prompt_block_min": 0,
                "increment_prompt_block_max": 0,
                "dialogue_low": None,
                "dialogue_high": None,
                "dialogue_target": None,
                "scene_target": 0,
                "acts": [],
            }
        if minimum <= 0:
            minimum = max(1, int(target * 0.92))
        if maximum <= 0:
            maximum = int(target * 1.08)

        increment_ratio_text = str(profile.get("increment_ratio") or "").strip()
        increment_low, increment_high = (None, None)
        if increment_ratio_text:
            increment_low, increment_high = self.parse_video_copywriting_percent_range_numbers(
                increment_ratio_text
            )
        has_increment_ratio = increment_low is not None and increment_high is not None
        increment_target = (
            (float(increment_low) + float(increment_high)) / 2.0
            if has_increment_ratio
            else 0.0
        )
        display_min, display_target, display_max = self.get_video_copywriting_prompt_display_budget(
            profile,
            target_min=minimum,
            target_value=target,
            target_max=maximum,
        )
        count_exclusions = (
            profile.get("exclude_dialogue_from_count")
            or profile.get("exclude_punctuation_from_count")
            or profile.get("exclude_increment_labels_from_count")
            or profile.get("sentence_per_line")
        )
        increment_prompt_base_min = minimum
        increment_prompt_base_target = target
        increment_prompt_base_max = maximum
        strict_increment_ratio = bool(has_increment_ratio)
        if has_increment_ratio:
            increment_prompt_low_percent = float(increment_low)
            increment_prompt_high_percent = float(increment_high)
            increment_prompt_min_chars = int(increment_prompt_base_target * increment_prompt_low_percent / 100.0)
            increment_prompt_max_chars = int(increment_prompt_base_max * increment_prompt_high_percent / 100.0)
        else:
            increment_prompt_low_percent = 0.0
            increment_prompt_high_percent = 0.0
            increment_prompt_min_chars = 0
            increment_prompt_max_chars = 0
        if increment_prompt_max_chars < increment_prompt_min_chars:
            increment_prompt_max_chars = increment_prompt_min_chars
        increment_prompt_range_chars = max(increment_prompt_max_chars - increment_prompt_min_chars, 0)
        increment_prompt_target_chars = int(
            increment_prompt_min_chars + increment_prompt_range_chars * 0.52
        )
        if has_increment_ratio:
            if target <= 3200:
                increment_prompt_block_min = max(5, min(6, int(increment_prompt_min_chars / 95) + 1))
                increment_prompt_block_max = max(
                    increment_prompt_block_min,
                    min(6, int(increment_prompt_max_chars / 85) + 1),
                )
            else:
                increment_marker_floor = max(8, int((target or minimum or 0) / 450))
                if strict_increment_ratio and target >= 6500 and float(increment_low) >= 18.0:
                    increment_marker_floor = max(increment_marker_floor, int((target or minimum or 0) / 380))
                increment_prompt_block_min = max(increment_marker_floor, int(increment_prompt_min_chars / 115) + 1)
                increment_prompt_block_max = max(increment_prompt_block_min, min(increment_prompt_block_min + 2, int(increment_prompt_max_chars / 85) + 1))
            if strict_increment_ratio and target >= 6500 and float(increment_low) >= 18.0:
                increment_prompt_block_min = max(
                    increment_marker_floor,
                    int(increment_prompt_min_chars / 92) + 1,
                )
                increment_prompt_block_max = max(
                    increment_prompt_block_min,
                    min(increment_prompt_block_min + 4, int(increment_prompt_max_chars / 72) + 1),
                )
        else:
            increment_prompt_block_min = 0
            increment_prompt_block_max = 0
        dialogue_low, dialogue_high = self.parse_video_copywriting_percent_range_numbers(profile.get("dialogue_ratio"))
        dialogue_target = None
        if dialogue_low is not None and dialogue_high is not None:
            dialogue_target = (dialogue_low + dialogue_high) / 2.0

        act_weights = (0.16, 0.23, 0.22, 0.24, 0.15)
        act_names = ("第一幕建置", "第二幕蓄力", "第三幕升级", "第四幕高潮", "第五幕收束")
        if target >= 6500:
            scene_target = max(86, min(118, int(round(target / 72.0))))
        else:
            scene_target = max(18, min(42, int(round(target / 220.0))))
        act_rows = []
        for index, (name, weight) in enumerate(zip(act_names, act_weights), 1):
            act_chars = max(180, int(target * weight))
            inc_chars = max(80, int(increment_prompt_target_chars * weight)) if has_increment_ratio else 0
            inc_count = max(2, int(round(increment_prompt_block_min * weight))) if has_increment_ratio else 0
            scene_count = max(3, int(round(scene_target * weight)))
            if index == 1:
                focus = "开场处境、第一冲突、人物关系和入主线原因精讲；至少四个可剪因果节点，不要一口气交代完整段前史和后续时间跳转"
            elif index == 2:
                focus = "矛盾铺垫、动机变化和暗线推进正常讲，重复查找/赶路合并讲；只讲当前阶段观众已经知道的信息，每个新压力都要接可见后果"
            elif index == 3:
                focus = "中段新发现、当前反转、立场变化精讲，普通过场略讲；只做后续悬念暗示，不提前揭示结局答案，中段不能压成几句过桥"
            elif index == 4:
                focus = "连环冲突、对峙、选择代价和情绪顶点精讲；不能把第五幕才揭开的真相提前讲穿，高潮前后要让画面和因果同步推进"
            else:
                focus = "按影片实际片尾顺序揭示反转、人物结局、主题回扣和客户指定结尾；结尾八步只在真实终局后执行"
            act_rows.append(
                {
                    "name": name,
                    "chars": act_chars,
                    "scene_count": scene_count,
                    "increment_chars": inc_chars,
                    "increment_count": inc_count,
                    "focus": focus,
                }
            )
        return {
            "target": target,
            "min": minimum,
            "max": maximum,
            "increment_requested": bool(profile.get("increment_requested")),
            "increment_has_ratio": bool(has_increment_ratio),
            "increment_low": float(increment_low) if has_increment_ratio else None,
            "increment_high": float(increment_high) if has_increment_ratio else None,
            "increment_target": increment_target,
            "increment_min_chars": int(target * float(increment_low) / 100.0) if has_increment_ratio else 0,
            "increment_max_chars": int(target * float(increment_high) / 100.0) if has_increment_ratio else 0,
            "increment_prompt_base_chars": increment_prompt_base_target,
            "increment_prompt_low_percent": increment_prompt_low_percent,
            "increment_prompt_high_percent": increment_prompt_high_percent,
            "increment_prompt_min_chars": increment_prompt_min_chars,
            "increment_prompt_max_chars": increment_prompt_max_chars,
            "increment_prompt_target_chars": increment_prompt_target_chars,
            "increment_prompt_block_min": increment_prompt_block_min,
            "increment_prompt_block_max": increment_prompt_block_max,
            "dialogue_low": dialogue_low,
            "dialogue_high": dialogue_high,
            "dialogue_target": dialogue_target,
            "scene_target": scene_target,
            "acts": act_rows,
        }

    def build_video_copywriting_dialogue_budget_values(self, plan, profile):
        plan = plan if isinstance(plan, dict) else {}
        profile = profile if isinstance(profile, dict) else {}
        dialogue_low = plan.get("dialogue_low")
        dialogue_high = plan.get("dialogue_high")
        if dialogue_low is None or dialogue_high is None:
            return {}
        try:
            low_value = float(dialogue_low or 0.0)
            high_value = float(dialogue_high or 0.0)
        except Exception:
            return {}
        if high_value <= 0:
            return {}
        count_base_min = int(plan.get("min", 0) or plan.get("target", 0) or plan.get("max", 0) or 0)
        count_base_max = int(plan.get("max", 0) or plan.get("target", 0) or plan.get("min", 0) or 0)
        if profile.get("exclude_dialogue_from_count"):
            dialogue_min_chars = int(count_base_min * low_value / max(100.0 - low_value, 1.0)) if low_value else 0
            dialogue_max_chars = int(count_base_max * high_value / max(100.0 - high_value, 1.0))
        else:
            dialogue_min_chars = int(count_base_min * low_value / 100.0) if low_value else 0
            dialogue_max_chars = int(count_base_max * high_value / 100.0)
        dialogue_min_chars = max(0, dialogue_min_chars)
        dialogue_max_chars = max(dialogue_min_chars, dialogue_max_chars)
        short_ratio_target = count_base_min < 6500 and high_value <= 15.0
        if short_ratio_target and dialogue_max_chars:
            conservative_max = int(count_base_min * high_value / 100.0)
            if conservative_max >= dialogue_min_chars:
                dialogue_max_chars = min(dialogue_max_chars, conservative_max)
        range_chars = max(dialogue_max_chars - dialogue_min_chars, 0)
        if high_value <= 8.0:
            target_position = 0.48
        elif high_value <= 15.0:
            target_position = 0.40 if low_value >= 9.0 else 0.42
        else:
            target_position = 0.50
        dialogue_target_chars = int(dialogue_min_chars + range_chars * target_position) if dialogue_max_chars else dialogue_min_chars
        dialogue_target_chars = max(dialogue_min_chars, min(dialogue_max_chars, dialogue_target_chars))
        if high_value <= 8.0:
            group_min = max(2, min(4, int(dialogue_target_chars / 260) + 1)) if dialogue_min_chars else 0
            group_max = max(group_min or 2, min(6, int(dialogue_max_chars / 220) + 1)) if dialogue_max_chars else 0
            line_min = max(5, min(18, int(dialogue_target_chars / 70) + 2)) if dialogue_min_chars else 0
            line_max = max(line_min + 2, min(24, int(dialogue_max_chars / 58) + 3)) if dialogue_max_chars else 0
        elif high_value <= 15.0:
            long_dialogue_target = count_base_min >= 6500
            if long_dialogue_target:
                group_min = max(4, min(6, int(dialogue_target_chars / 240) + 1)) if dialogue_min_chars else 0
                group_max = max(group_min or 4, min(8, int(dialogue_max_chars / 220) + 1)) if dialogue_max_chars else 0
                line_min = max(34, min(56, int(dialogue_target_chars / 28) + 4)) if dialogue_min_chars else 0
                line_max = max(line_min + 6, min(72, int(dialogue_max_chars / 24) + 6)) if dialogue_max_chars else 0
            else:
                group_min = max(2, min(3, int(dialogue_target_chars / 190) + 1)) if dialogue_min_chars else 0
                group_max = max(group_min or 2, min(3, int(dialogue_max_chars / 180) + 1)) if dialogue_max_chars else 0
                line_min = max(5, min(8, int(dialogue_target_chars / 60) + 1)) if dialogue_min_chars else 0
                line_max = max(line_min + 1, min(9, int(dialogue_max_chars / 52) + 2)) if dialogue_max_chars else 0
        else:
            group_min = max(2, min(8, int(dialogue_target_chars / 420) + 1)) if dialogue_min_chars else 0
            group_max = max(group_min or 2, min(12, int(dialogue_max_chars / 300) + 1)) if dialogue_max_chars else 0
            line_min = max(6, min(34, int(dialogue_target_chars / 62) + 2)) if dialogue_min_chars else 0
            line_max = max(line_min + 3, min(46, int(dialogue_max_chars / 55) + 4)) if dialogue_max_chars else 0
        return {
            "low": low_value,
            "high": high_value,
            "min_chars": dialogue_min_chars,
            "max_chars": dialogue_max_chars,
            "target_chars": dialogue_target_chars,
            "group_min": group_min,
            "group_max": group_max,
            "line_min": line_min,
            "line_max": line_max,
        }

    def build_video_copywriting_dialogue_prompt_limits(self, profile, user_text="", target_count=None):
        profile = profile if isinstance(profile, dict) else {}
        limits = {
            "groups": 12,
            "chars": 3600,
            "lines_per_group": 5,
            "budget": {},
        }
        dialogue_low, dialogue_high = self.parse_video_copywriting_percent_range_numbers(
            profile.get("dialogue_ratio")
        )
        if dialogue_high is None:
            return limits
        try:
            low_value = float(dialogue_low or 0.0)
            high_value = float(dialogue_high or 0.0)
        except Exception:
            return limits
        if high_value <= 0:
            return limits
        plan = self.build_video_copywriting_dynamic_budget_plan(
            profile,
            user_text=user_text,
            target_count=target_count,
        )
        budget = self.build_video_copywriting_dialogue_budget_values(plan, profile)
        limits["budget"] = budget
        target_chars = int(budget.get("target_chars", 0) or 0)
        max_chars = int(budget.get("max_chars", 0) or 0)
        group_min = int(budget.get("group_min", 0) or 0)
        group_max = int(budget.get("group_max", 0) or 0)
        line_max = int(budget.get("line_max", 0) or 0)
        target_floor = max(
            int(plan.get("min", 0) or 0),
            int(plan.get("target", 0) or 0),
            int(plan.get("max", 0) or 0),
        )
        long_target = target_floor >= 6500

        def ceil_div(value, divisor):
            value = max(0, int(value or 0))
            divisor = max(1, int(divisor or 1))
            return int((value + divisor - 1) / divisor)

        if high_value <= 8.0:
            groups = max(3, min(7, group_max + 2 if group_max else 4))
            lines = max(3, min(6, ceil_div(line_max, max(group_min, 1)) + 2 if line_max else 3))
            chars = max(2200, int(max(target_chars, max_chars) * 4.2), groups * 520)
            chars = min(7600, chars)
        elif high_value <= 15.0:
            if long_target:
                groups = max(
                    (group_max + 3) if group_max else 0,
                    11 if low_value >= 9.0 else 9,
                    ceil_div(line_max, 6) if line_max else 0,
                )
                groups = min(groups, 14 if low_value >= 9.0 else 12)
                lines = max(
                    5,
                    min(7, ceil_div(line_max, max(group_min or groups or 1, 1)) + 2 if line_max else 6),
                )
                chars = max(
                    6800,
                    int(max(target_chars, max_chars) * 4.8),
                    int(line_max * 120),
                    groups * 650,
                )
                chars = min(11000, chars)
            else:
                groups = max(
                    4,
                    (group_max + 1) if group_max else 0,
                    ceil_div(line_max, 4) + 1 if line_max else 0,
                )
                groups = min(5, groups)
                lines = max(
                    3,
                    min(4, ceil_div(line_max, max(group_min or 2, 1)) + 1 if line_max else 4),
                )
                chars = max(2800, int(max(target_chars, max_chars) * 3.2), groups * 460)
                chars = min(4200, chars)
        elif high_value <= 20.0:
            groups = max(14, (group_max + 5) if group_max else 0, ceil_div(line_max, 4) + 3 if line_max else 0)
            groups = min(24, groups)
            lines = max(7, min(10, ceil_div(line_max, max(group_min, 1)) + 3 if line_max else 8))
            chars = max(9200, int(max(target_chars, max_chars) * 5.2), groups * 640)
            chars = min(18000, chars)
        else:
            groups = max(12, (group_max + 4) if group_max else 0)
            groups = min(24, groups)
            lines = max(6, min(10, ceil_div(line_max, max(group_min, 1)) + 2 if line_max else 7))
            chars = max(7600, int(max(target_chars, max_chars) * 4.6), groups * 600)
            chars = min(18000, chars)
        limits.update(
            {
                "groups": int(groups),
                "chars": int(chars),
                "lines_per_group": int(lines),
            }
        )
        return limits

    def get_video_copywriting_prompt_display_allowance_ratio(self, profile):
        profile = profile if isinstance(profile, dict) else {}
        allowance = 0.025
        if profile.get("exclude_dialogue_from_count"):
            dialogue_low, dialogue_high = self.parse_video_copywriting_percent_range_numbers(profile.get("dialogue_ratio"))
            if dialogue_high is not None:
                high = min(max(float(dialogue_high) / 100.0, 0.0), 0.42)
                allowance += (high / max(1.0 - high, 0.58)) * 0.45
            elif profile.get("dialogue_requested"):
                allowance += 0.09
            else:
                allowance += 0.055
        if profile.get("exclude_punctuation_from_count"):
            allowance += 0.045
        if profile.get("exclude_increment_labels_from_count"):
            allowance += 0.01
        if profile.get("exclude_dialogue_from_count") and profile.get("exclude_punctuation_from_count"):
            allowance = max(allowance, 0.14)
        if (
            profile.get("exclude_dialogue_from_count")
            and profile.get("exclude_punctuation_from_count")
            and profile.get("exclude_increment_labels_from_count")
        ):
            allowance = max(allowance, 0.16)
        if profile.get("sentence_per_line"):
            allowance += 0.025
        target_info = profile.get("target_info") if isinstance(profile.get("target_info"), dict) else {}
        long_target = max(
            int(target_info.get("min", 0) or 0),
            int(target_info.get("target", 0) or 0),
            int(target_info.get("max", 0) or 0),
        ) >= 6500
        if long_target and (
            profile.get("exclude_dialogue_from_count")
            or profile.get("exclude_punctuation_from_count")
            or profile.get("exclude_increment_labels_from_count")
        ):
            allowance = max(allowance, 0.22)
        if long_target and profile.get("sentence_per_line"):
            allowance = max(allowance, 0.235)
        if long_target and profile.get("increment_requested") and profile.get("dialogue_requested"):
            allowance = max(allowance, 0.25)
        return max(0.03, min(0.38, allowance))

    def estimate_video_copywriting_prompt_visible_multiplier(self, profile, target_chars=0, bias="target"):
        profile = profile if isinstance(profile, dict) else {}
        try:
            target_chars = int(target_chars or 0)
        except Exception:
            target_chars = 0
        multiplier = 1.0
        bias = str(bias or "target")
        has_exclusions = bool(
            profile.get("exclude_dialogue_from_count")
            or profile.get("exclude_punctuation_from_count")
            or profile.get("exclude_increment_labels_from_count")
            or profile.get("sentence_per_line")
        )
        if not has_exclusions:
            return multiplier

        dialogue_fraction = 0.0
        if profile.get("exclude_dialogue_from_count"):
            dialogue_low, dialogue_high = self.parse_video_copywriting_percent_range_numbers(profile.get("dialogue_ratio"))
            if dialogue_low is not None and dialogue_high is not None:
                low_fraction = min(max(float(dialogue_low) / 100.0, 0.0), 0.48)
                high_fraction = min(max(float(dialogue_high) / 100.0, 0.0), 0.48)
                if high_fraction < low_fraction:
                    low_fraction, high_fraction = high_fraction, low_fraction
                center_fraction = (low_fraction + high_fraction) / 2.0
                if bias == "min":
                    dialogue_fraction = low_fraction
                elif bias == "max":
                    dialogue_fraction = high_fraction
                else:
                    dialogue_fraction = max(center_fraction, high_fraction * 0.82)
            elif profile.get("dialogue_requested"):
                try:
                    _ratio, lower_bound, upper_bound = self.get_video_copywriting_original_ratio_bounds()
                    dialogue_fraction = min(max(float(upper_bound) / 100.0, 0.0), 0.48)
                except Exception:
                    dialogue_fraction = 0.12
            if dialogue_fraction > 0:
                dialogue_extra = dialogue_fraction / max(1.0 - dialogue_fraction, 0.52)
                multiplier += dialogue_extra
                multiplier += max(0.006, min(0.026, dialogue_extra * 0.10))

        if profile.get("exclude_punctuation_from_count"):
            punctuation_extra = 0.052
            if profile.get("sentence_per_line") and target_chars >= 6500:
                punctuation_extra += 0.012
            elif target_chars >= 6500:
                punctuation_extra += 0.006
            multiplier += punctuation_extra

        if profile.get("exclude_increment_labels_from_count"):
            label_extra = 0.01
            increment_low, increment_high = self.parse_video_copywriting_percent_range_numbers(profile.get("increment_ratio"))
            if increment_high is not None:
                label_extra += min(max(float(increment_high) / 100.0, 0.0), 0.35) * 0.018
            if profile.get("increment_labels_required"):
                label_extra += 0.006
            multiplier += label_extra

        if profile.get("sentence_per_line"):
            multiplier += 0.006

        if bias == "min":
            multiplier += 0.014
        elif bias == "max":
            multiplier += 0.048
        else:
            multiplier += 0.026
        return max(1.03, min(1.38, multiplier))

    def get_video_copywriting_prompt_display_budget(self, profile, target_min=0, target_value=0, target_max=0):
        profile = profile if isinstance(profile, dict) else {}
        base_min = int(target_min or target_value or target_max or 0)
        base_target = int(target_value or target_min or target_max or 0)
        base_max = int(target_max or target_value or target_min or 0)
        if base_min <= 0 and base_target <= 0:
            return 0, 0, 0
        display_allowance = self.get_video_copywriting_prompt_display_allowance_ratio(profile)
        display_min = int(round((base_min or base_target) * (1.0 + display_allowance)))
        display_target = int(round((base_target or base_min) * (1.0 + display_allowance)))
        display_max = int(round((base_max or base_target or base_min) * (1.0 + display_allowance)))
        excluded_flags = [
            bool(profile.get("exclude_dialogue_from_count")),
            bool(profile.get("exclude_punctuation_from_count")),
            bool(profile.get("exclude_increment_labels_from_count")),
        ]
        if any(excluded_flags):
            strict_min_ratio = 1.16
            strict_target_ratio = 1.15
            strict_max_ratio = strict_min_ratio
            long_count_exclusion_target = (base_min or base_target or 0) >= 6500
            long_sentence_line_target = (
                long_count_exclusion_target
                and bool(profile.get("sentence_per_line"))
            )
            if long_count_exclusion_target and excluded_flags[0] and excluded_flags[1] and excluded_flags[2]:
                dialogue_extra = 0.075
                try:
                    _dialogue_low, dialogue_high = self.parse_video_copywriting_percent_range_numbers(
                        profile.get("dialogue_ratio")
                    )
                    if dialogue_high is not None:
                        high_fraction = min(max(float(dialogue_high) / 100.0, 0.0), 0.42)
                        dialogue_extra = max(0.045, high_fraction / max(1.0 - high_fraction, 0.58) * 0.56)
                except Exception:
                    dialogue_extra = 0.075
                punctuation_extra = 0.054 if excluded_flags[1] else 0.0
                label_extra = 0.014 if excluded_flags[2] else 0.0
                line_extra = 0.008 if long_sentence_line_target else 0.0
                strict_min_ratio = 1.0 + dialogue_extra + punctuation_extra + label_extra + line_extra
                strict_target_ratio = strict_min_ratio + (0.024 if long_sentence_line_target else 0.018)
                strict_max_ratio = strict_target_ratio + (0.05 if long_sentence_line_target else 0.04)
                if long_sentence_line_target:
                    strict_min_ratio += 0.018
                    strict_target_ratio += 0.018
                    strict_max_ratio += 0.018
                # Long scripts that exclude dialogue, punctuation and labels
                # need a visible construction budget well above the effective
                # character target. Real full-movie regressions place this
                # combination around 1.6x once sentence-per-line layout is
                # included, so keep the first pass inside that measured band.
                strict_min_ratio = max(strict_min_ratio, 1.50)
                strict_target_ratio = max(strict_target_ratio, 1.57)
                strict_max_ratio = max(strict_max_ratio, 1.65)
            elif excluded_flags[0] and excluded_flags[1]:
                if long_sentence_line_target:
                    strict_min_ratio = 1.18
                    strict_target_ratio = 1.24
                    strict_max_ratio = 1.32
                else:
                    strict_min_ratio = 1.16 if long_count_exclusion_target else 1.14
                    strict_target_ratio = 1.22 if long_count_exclusion_target else 1.18
                    strict_max_ratio = 1.30 if long_count_exclusion_target else 1.24
            elif long_sentence_line_target:
                strict_min_ratio = 1.14
                strict_target_ratio = 1.20
                strict_max_ratio = 1.28
            strict_min_ratio = max(
                strict_min_ratio,
                self.estimate_video_copywriting_prompt_visible_multiplier(
                    profile,
                    target_chars=base_min or base_target,
                    bias="min",
                ),
            )
            strict_target_ratio = max(
                strict_target_ratio,
                self.estimate_video_copywriting_prompt_visible_multiplier(
                    profile,
                    target_chars=base_target or base_min,
                    bias="target",
                ),
            )
            strict_max_ratio = max(
                strict_max_ratio,
                self.estimate_video_copywriting_prompt_visible_multiplier(
                    profile,
                    target_chars=base_max or base_target or base_min,
                    bias="max",
                ),
            )
            display_min = max(display_min, int(round((base_min or base_target) * strict_min_ratio)))
            display_target = max(display_target, int(round((base_target or base_min) * strict_target_ratio)))
            display_max = max(display_max, int(round((base_max or base_target or base_min) * strict_max_ratio)))
        return display_min, max(display_min, display_target), max(display_min, display_max)


    def iter_video_copywriting_requirement_clauses(self, text, keyword):
        text = str(text or "")
        keyword = str(keyword or "")
        if not text or not keyword:
            return []
        clauses = []
        keyword_pattern = re.compile(re.escape(keyword))
        for sentence in re.split(r"[\r\n。！？!?；;]", text):
            sentence = str(sentence or "").strip()
            if not sentence or keyword not in sentence:
                continue
            for match in keyword_pattern.finditer(sentence):
                after = sentence[match.start() :]
                before = sentence[: match.end()]
                clauses.append(after[:90])
                clauses.append(before[-70:])
            clauses.append(sentence[:140])
        return [item for item in clauses if item]

    def extract_video_copywriting_percent_range(self, text, keyword):
        text = str(text or "")
        keyword = str(keyword or "")
        if not text or not keyword:
            return ""
        number = r"\d+(?:\.\d+)?|[零一二两三四五六七八九十百千万]+"
        single_pattern = re.compile(rf"(?:百分之\s*)?(?P<num>{number})\s*(?P<mark>%|％)?")
        patterns = [
            re.compile(
                rf"(?:百分之\s*)?(?P<left>{number})\s*(?P<left_mark>%|％)?\s*"
                rf"(?:-|~|—|到|至)\s*"
                rf"(?:百分之\s*)?(?P<right>{number})\s*(?P<right_mark>%|％)?"
            ),
            re.compile(
                rf"百分之\s*(?P<left>{number})\s*(?:-|~|—|到|至)\s*(?P<right>{number})"
            ),
        ]
        for clause in self.iter_video_copywriting_requirement_clauses(text, keyword):
            if self.is_video_copywriting_structural_percent_clause(clause, keyword):
                continue
            ratio_context = bool(re.search(r"(占比|比例|百分比|%|％|百分之)", clause))
            for pattern in patterns:
                for match in pattern.finditer(clause):
                    span_end = match.end()
                    tail = clause[span_end : span_end + 3]
                    has_percent_mark = bool(
                        match.groupdict().get("left_mark")
                        or match.groupdict().get("right_mark")
                        or "百分之" in match.group(0)
                        or re.search(r"[%％]", tail)
                    )
                    if not has_percent_mark and not ratio_context:
                        continue
                    if re.search(r"(字|字符|分钟|秒|句|行)", tail):
                        continue
                    left = self.parse_video_copywriting_count_number(match.group("left"))
                    right = self.parse_video_copywriting_count_number(match.group("right"))
                    if not left or not right:
                        continue
                    low, high = sorted((left, right))
                    if low <= 0 or high > 100:
                        continue
                    return f"{low}%-{high}%"
            for match in single_pattern.finditer(clause):
                span_end = match.end()
                tail = clause[span_end : span_end + 12]
                has_percent_mark = bool(
                    match.group("mark")
                    or "百分之" in match.group(0)
                    or re.search(r"[%％]", tail[:4])
                    or re.search(r"(占比|比例|百分比)", clause)
                )
                if not has_percent_mark or re.search(r"(字|字符|分钟|秒|句|行)", tail[:4]):
                    continue
                value = self.parse_video_copywriting_count_number(match.group("num"))
                if not value or value <= 0 or value > 100:
                    continue
                extended = None
                extended_tail = clause[span_end : span_end + 48]
                extended_match = re.search(
                    rf"(?:[（(，,、\s]|[^。\n\r]{{0,8}})*"
                    rf"(?:对峙|冲突|密集|最多|最高|上限|可达|可以到|不超过|不高于|以内)"
                    rf"[^。\n\r]{{0,18}}?"
                    rf"(?:百分之\s*)?(?P<num>{number})\s*(?P<mark>%|％)?",
                    extended_tail,
                )
                if extended_match and (
                    extended_match.group("mark")
                    or "百分之" in extended_match.group(0)
                    or re.search(r"(占比|比例|百分比|%|％|百分之)", clause)
                ):
                    try:
                        extended = self.parse_video_copywriting_count_number(extended_match.group("num"))
                    except Exception:
                        extended = None
                if extended and extended > value and extended <= 100:
                    return f"{float(value):g}%-{float(extended):g}%"
                return f"{float(value):g}%"
        return ""

    def is_video_copywriting_structural_percent_clause(self, clause, keyword=""):
        clause = str(clause or "")
        keyword = str(keyword or "")
        if not clause:
            return False
        if keyword not in ("对白", "台词"):
            return False
        if not re.search(r"(第一幕|第二幕|第三幕|第四幕|第五幕|五幕|幕分配|建置|蓄力|升级|高潮|收束)", clause):
            return False
        return not re.search(r"(原声|原片|对白|台词).{0,8}(占比|比例|百分比)|(?:占比|比例|百分比).{0,8}(原声|原片|对白|台词)", clause)

    def extract_video_copywriting_user_core_theme(self, text):
        text = str(text or "").strip()
        if not text:
            return ""
        patterns = (
            r"(?:核心命题|核心主题|核心观点|主旨|主题|全篇命题|全篇观点)\s*(?:是|为|：|:)\s*([^\n\r。！？!?]{6,120})",
            r"(?:围绕|扣住|聚焦)\s*([^\n\r。！？!?]{6,80})\s*(?:展开|来讲|去讲|写|分析)",
            r"(?:要讲出|要表达|想表达)\s*([^\n\r。！？!?]{6,90})",
        )
        for pattern in patterns:
            match = re.search(pattern, text)
            if not match:
                continue
            theme = re.sub(r"\s+", " ", match.group(1)).strip(" ；;，,。")
            if not theme:
                continue
            if re.search(r"\[[^\]\n]*(?:某|主题|电影名|片名|角色名)[^\]\n]*\]", theme):
                continue
            if "……" in theme or "..." in theme:
                continue
            if len(theme) > 120:
                theme = theme[:120].rstrip(" ，,；;")
            return theme
        return ""

    def parse_video_copywriting_requirement_profile(self, text, target_count=None):
        text = str(text or "")
        compact = re.sub(r"\s+", "", text)
        target_info = target_count if isinstance(target_count, dict) else {}
        if not target_info and hasattr(self, "parse_video_copywriting_target_word_range"):
            try:
                target_info = self.parse_video_copywriting_target_word_range(text)
            except Exception:
                target_info = {}

        def has(pattern):
            return bool(re.search(pattern, compact))

        def negates(term_pattern):
            gap = r"[^，,。；;、\n\r]{0,8}"
            short_gap = r"[^，,。；;、\n\r]{0,4}"
            return bool(
                re.search(rf"(?:不要|不用|无需|不需要|别|禁止|不能|不许|不要加|不用加){gap}(?:{term_pattern})", compact)
                or re.search(rf"(?:{term_pattern}){short_gap}(?:不要|不用|无需|不需要|禁止|不能|不许)", compact)
            )

        def percent_for(*keywords):
            for keyword in keywords:
                value = self.extract_video_copywriting_percent_range(text, keyword)
                if value:
                    return value
            return ""

        plain_positive_terms = r"大白话|口语化|像朋友|真人感"
        plain_opposite_terms = r"不装文青|不要文绉绉|不文绉绉|无AI腔"
        plain_spoken_style = (
            (has(plain_positive_terms) and not negates(plain_positive_terms))
            or has(plain_opposite_terms)
        )
        poetic_terms = r"唯美|诗意|文艺|温柔"
        poetic_style = has(poetic_terms) and not negates(poetic_terms)
        core_theme = self.extract_video_copywriting_user_core_theme(text)
        spoiler_allow_terms = r"(剧透|提前揭晓|提前揭露|先说结局|先讲结局|开头揭晓|开头说出真相|直接说真相|先把真相说出来|揭晓真相)"
        spoiler_requested = bool(
            has(r"(允许|可以|直接|先|开头).{0,8}(剧透|提前揭晓|提前揭露|说结局|讲结局|说出真相|揭晓真相|把真相说出来)")
            or (has(spoiler_allow_terms) and not negates(spoiler_allow_terms))
        )
        count_exclusion_gap = r"[^，,。；;、\n\r]{0,12}"
        dialogue_count_terms = r"角色名|(?<!后)台词|对白|原声"

        profile = {
            "target_info": dict(target_info or {}),
            "core_theme": core_theme,
            "core_theme_source": "user" if core_theme else "",
            "exclude_dialogue_from_count": has(
                rf"(不包含|不含|不计算|不算){count_exclusion_gap}({dialogue_count_terms})"
            )
            or has(
                rf"({dialogue_count_terms}){count_exclusion_gap}(不包含|不含|不计算|不算)"
            ),
            "exclude_punctuation_from_count": has(r"(不包含|不含|不计算|不算).{0,8}(标点|符号)")
            or has(r"(标点|符号).{0,8}(不包含|不含|不计算|不算)"),
            "exclude_increment_labels_from_count": has(r"(不包含|不含|不计算|不算).{0,12}(增量标注|增量标签|情绪标注)")
            or has(r"(增量标注|增量标签|情绪标注).{0,12}(不包含|不含|不计算|不算)"),
            "strict_story_order": has(r"(严格)?按照.*?(剧情顺序|时间顺序)|剧情顺序|时间线"),
            "complete_plot": has(r"剧情完整|每段剧情都要有|不能.*?一笔带过|不可以.*?一笔带过|主线.*?完整"),
            "wojuezhe_required": "我觉着" in compact,
            "wojuede_required": "我觉得" in compact,
            "plain_spoken_style": plain_spoken_style,
            "poetic_style": poetic_style,
            "conflict_opening": has(r"极端冲突|炸裂|直接引爆|反常识|暴力反差"),
            "original_dialogue_opening": has(r"(原片|原声|台词|对白).{0,10}开头|开头.{0,10}(原片|原声|台词|对白)"),
            "time_place_opening": has(r"(时间|地点|雨夜|某年|某天|开篇|开场|故事.*?退回|故事.*?从).{0,20}(开头|说起|开始|入戏)"),
            "spoiler_requested": spoiler_requested,
            "highlight_dialogue_opening": has(
                r"(爆款|高光|名场面|亮点|金句|钩子|抓人).{0,12}(对白|台词|原声).{0,12}(开头|开场|入戏)"
                r"|(?:开头|开场).{0,12}(爆款|高光|名场面|亮点|金句|钩子|抓人).{0,12}(对白|台词|原声)"
                r"|(?:抖音|短视频).{0,12}(?:热门|爆款).{0,24}(?:原片|原声|对白|台词).{0,12}(?:开头|开场|入戏)"
                r"|(?:热门|爆款).{0,20}(?:这个电影|电影)?.{0,12}(?:原片|原声|对白|台词).{0,12}(?:开头|开场|入戏)"
                r"|(?:原片|原声|对白|台词).{0,12}(?:开头|开场).{0,20}(?:爆款|热门|高光|亮点|抓人)"
            ),
            "increment_requested": has(r"增量|信息增量|剧情增量|逻辑分析|动机分析|伏笔解读|镜头语言"),
            "increment_ratio": percent_for("增量", "信息增量", "剧情增量"),
            "increment_labels_required": (
                self.should_preserve_video_copywriting_increment_labels(text)
                if hasattr(self, "should_preserve_video_copywriting_increment_labels")
                else False
            )
            or bool(
                has(
                    r"(输出时|最终|成稿|口播稿|导出|交付|必须|需要|要).{0,24}"
                    r"(\[增量类型\]|\[[^\]]*增量[^\]]*\]|增量标签|增量标记|标记位置)"
                )
            )
            or bool(
                has(r"(\[增量类型\]|\[[^\]]*增量[^\]]*\]).{0,24}(标记|输出|保留|显示)")
            ),
            "dialogue_requested": has(r"原声|对白|台词|\[角色名\]"),
            "dialogue_ratio": percent_for("原声", "对白", "台词", "原片"),
            "dialogue_format_fixed": has(r"\[角色名\].{0,8}(台词|加他说的话)|格式.{0,12}\[角色名\]"),
            "dialogue_block_required": has(r"(一段对白|连续对白|成组|不能.*?一句话|不能.*?一句对白)"),
            "five_act": has(r"五幕|第一幕|第二幕|第三幕|第四幕|第五幕"),
            "rhythm_break": has(r"每.{0,8}(10|十).{0,4}(15|十五).{0,4}(句|行).{0,12}(转折|断点)|节奏断点"),
            "mid_hook": has(r"40%|百分之四十|中段钩子|反转暗示"),
            "ending_eight_steps": has(r"八步法|严格结尾八步|结尾八步"),
            "fixed_ending": "",
            "douban_required": has(r"豆瓣评分|豆瓣"),
            "hot_review_required": has(r"热评"),
            "digit_hanzi": has(r"数字汉化|禁止.*?阿拉伯数字|年份和数量.*?汉字|正文.*?阿拉伯数字"),
            "sentence_per_line": has(r"每句(?:话)?一行|一句一行|一行一句|自然句一行|一个自然句一行"),
            "paragraph_per_line": has(r"一段一行|段落一行|自然段一行"),
            "clean_marks": has(r"清理标记|清除标题|只保留对白|不要标题|不要分隔线|不要cite"),
            "web_lookup_required": has(r"结合网络|网络查找|联网查找|网上查找|查找.*?完整剧情|豆瓣热评|真实热评|当前.*?热门|最新.*?热门"),
        }
        def usable_fixed_phrase(value):
            value = str(value or "").strip()
            return bool(
                value
                and "……" not in value
                and "..." not in value
                and not re.search(r"\[[^\]\n]*(?:某|主题|电影名|片名|角色名)[^\]\n]*\]", value)
                and not re.search(r"(?:某某主题|某部电影|某某电影|XXX|xxx|xx)", value)
            )

        fixed_match = re.search(r"(固定收尾|结尾(?:加上|以)|固定结尾)[：:（(“\"]?\s*([^。\n\r]{6,120})", text)
        if fixed_match:
            fixed_ending = fixed_match.group(2).strip(" “”\"）)")
            if usable_fixed_phrase(fixed_ending):
                profile["fixed_ending"] = fixed_ending
        quote_matches = re.findall(r"[“\"]([^”\"\n]{8,140})[”\"]", text)
        for quoted in quote_matches:
            if usable_fixed_phrase(quoted) and re.search(r"(下期|见面|我是|故事到这里|感谢你|咱们)", quoted):
                profile["fixed_ending"] = quoted.strip()
        return profile

    def build_video_copywriting_commentary_storytelling_contract(self):
        return (
            "【学习库式电影解说写法参考】\n"
            "一、成稿目标不是拉片，也不是识别资料摘要，而是影视解说口播。每个剧情节点都先转换成“人物处境 -> 行动选择 -> 直接后果 -> 新压力/新悬念”，再写正文。\n"
            "一点一、音画同步是底层骨架。正文除高光对白钩子外，必须按当前电影相邻时间轴证据推进；每两到四句至少要贴住一个当前画面动作、地点变化、真实对白或可见后果，不能长篇离开画面讲背景总论。\n"
            "二、看到证据里的低信息视觉词时必须在心里翻译，不能照抄。成稿旁白禁止把“画面一转、画面切至、镜头给到、身穿、穿着、表情、神色、眼神、男性、女性、角色、办公室内、会议室里、站起身、转头看向、低头翻看”当成常规句式；只有它直接改变剧情、暴露关键证据或是原片台词时才短写一笔。\n"
            "三、完整剧情的含义是主线阶段完整：谁遇到麻烦，谁做选择，线索怎么变，关系怎么压，反转何时揭开，结局如何收束。它不等于每个房间、衣服、走位、沉默、文件动作都要写。\n"
            "四、转场必须带具体信息。禁止用空转场凑字，比如“局面又换了一层、这一步看着只是过场、把关键资料摆出来、事情开始复杂起来”反复套用。\n"
            "五、默认少剧透。前文只能讲当前时间点观众已经知道的事实、角色误判和可见风险；后文才揭开的真相、身份、幕后、死亡反转、最终命运，必须等影片实际走到那里再讲。用户明确要求先说结局或剧透时才放开。\n"
            "五点一、每篇都要有贯穿全篇的核心命题。客户提示词给了主题就优先服从客户主题；客户没给时，从当前电影证据里内部提炼一个非剧透命题。命题用于统一剧情、人物、增量和结尾，不输出成标题，也不能把终局答案当命题提前抖出。\n"
            "六、学习库式密度不是短摘要。删掉低信息镜头后，要补上这场戏为什么发生、人物为什么这么选、这一步把谁推到被动、下一段麻烦从哪里来；每个精讲节点至少有处境、行动、后果三层，不能只写“某人去某地发现线索”。\n"
            "六点一、叙事不能只是线性报流水。可以用同一时间线下的线索交叉、阶段钩子和反转预期拉住观众，但所有暗示都只能停在当前剧情能承受的位置，不能提前公布谁策划、谁是幕后、谁会死、最终钱怎么走。\n"
            "六点二、学习库短句感是口播节奏，不是清单排版。普通旁白多数写成十五到二十四个有效字的自然句，复杂因果可到二十八到三十二个有效字；每句要有主谓宾或清晰承接，不能碎成关键词堆叠。\n"
            "七、深度感来自当前剧情的因果和人物选择，不来自替换成狠词。除非原片台词明确说出，否则 AI 旁白不要把涉案方写成答案式标签、江湖狠话或过猛套话，改成利益网、涉案方、压力、风险和选择代价。\n"
            "八、对白只引用当前证据里能确认的真实台词；无法确认角色或台词像识别动作说明时，改成旁白转述。人名以当前项目确认角色为准，同一角色不要一会儿一个名字。\n"
            "八点一、对白是剧情高光，不是字幕还原。全篇先选少数同场对白组，再围绕这些组写旁白；禁止单句对白散插，禁止同一句对白在开头和正文重复出现，禁止把不相邻的对白拼成一段。\n"
            "九、真人口播感来自判断、反应、转折和因果承接；不要写残缺句，也不要让固定风格词替代主谓宾。\n"
            "九点一、严肃伤亡、亲人离世、涉案危害、案件代价、结尾升华段不能用固定调侃词抢痛点；口吻必须服从剧情事实和用户本次提示词。\n"
            "十、结尾升华必须从前文剧情长出来，先交代角色结局和代价，再谈感受；不要前面流水账，最后突然上价值。客户要求完整剧情或固定结尾时，必须写到影片真实结局后再收尾。\n"
            "十一、不要写拉片式影评腔。禁止用背景点评、过场点评、冲击力点评、文艺化凝视和绝对化判断这类套话；要改成这场戏让谁处境变差、谁的动机露出来、下一步麻烦从哪来。"
        )


    def build_video_copywriting_local_formatting_notice(self, user_text):
        text = str(user_text or "")
        notices = []
        if re.search(r"(每句(?:话)?一行|一句一行|一行一句|自然句一行|一个自然句一行)", text):
            notices.append(
                "用户要求一个自然句一行；模型直接按自然句一行输出。不要为了“一句一行”把短促反应、转场词、清单项拆成短碎行；每一行仍是完整电影解说口播句。"
            )
        elif re.search(r"(一段一行|段落一行|自然段一行|后期配音|配音用)", text):
            notices.append(
                "用户提到配音排版时，模型按自然口播段落输出；不要把正文写成短句清单，仍然保持电影解说叙事连贯。"
            )
        if notices:
            return "【排版说明】\n" + "\n".join(notices)
        return ""

    def build_video_copywriting_universal_baseline_rules(self):
        return (
            "【通用提示词】\n"
            "这段通用提示词会和客户本次提示词一起作为最终用户提示词发送给模型，两者同级执行；客户本次提示词负责具体目标和个性要求，通用提示词负责所有电影解说成稿都必须保留的基础质量、事实边界和安全表达。\n"
            "零、项目隔离是硬规则：每次生成只认当前电影识别证据、当前用户提示词和当前界面设置；电影名、角色名、关系、案件、结局、开头形式、口吻和固定收尾都不能从历史项目或软件旧缓存继承。\n"
            "一、只输出可直接口播的影视解说正文，不写标题、目录、分段编号、创作说明、检查过程、后台字段或“根据识别资料”。禁止写“资料显示、资料里显示、识别资料显示、证据显示、根据资料”这类后台证据口吻，要直接改成剧情口播。\n"
            "二、严格按影片真实时间线推进，完整覆盖主线、人物动机、关键转折、高潮和结局；完整不是逐帧复述，低信息转场、走位、重复动作、无新增信息寒暄必须合并。\n"
            "二点一、音画同步要求：合并低信息画面时也必须保留当前相邻证据的可剪辑锚点，先写正在发生的动作/对白/结果，再补因果判断；禁止连续数百字脱离当前画面做人设、背景或主题总论。\n"
            "二点二、角色一致性要求：同一人物全篇只用一个稳定名字；识别资料提示同音/近音角色名统一时必须执行。新角色或新称呼第一次出现，先用一句话交代他是谁、和主线人物什么关系；证据不足时改成“他在意的人、身边人、手下、对方”等关系称呼，不要硬抛未铺垫姓名。没有列入“确认角色/稳定身份”的低频姓名只作为局势线索处理，首次出现必须带关系说明，不能裸写“某某被卷入危险”。\n"
            "三、开头按客户本次提示词选择；客户没指定时，只能从当前电影真实证据里选冲突、画面、人物处境或真实对白入戏，不能套别的影片模板，不能编造台词。\n"
            "四、对白只能用证据里真实说出口的话，格式固定为[角色名]台词；角色名后不能加冒号、空格、动作括号或情绪标注。无法确认说话人时宁可旁白转述，不输出[未确认]、[男人]、[女人]、[男主]、[女主]这类占位名。\n"
            "五、对白必须贴近真实发生的剧情节点；只有客户明确要求爆款对白、原声钩子或台词开头时，才允许把全片高光对白提前做开头，并且后面必须自然接回时间线。开头用过的对白组，正文走到同一场戏时只承接后果，不再原样重复。\n"
            "五点一、反剧透闸门默认生效：除非客户明确要求剧透、提前揭晓或先说结局，前文只能讲当前时间点观众能知道的事实、人物误判和悬念；凶手、真实身份、幕后操盘、替身、死亡反转、最终结局和终局动机只能到影片实际揭示的位置再讲。前半段禁止用“幕后黑手、幕后操盘手、真正的幕后、真正凶手、这一切都是某人安排”这类答案式旁白。\n"
            "五点二、如果客户给了字数范围，必须按客户本次提示词声明的计数口径执行；客户说对白、标点、增量标注不计入时，就按扣除后的有效旁白正文统计。模型输出前必须自行规划到区间内，不能按页面可见总字数提前停笔，也不能指望本地补字、补对白或裁剪兜底。\n"
            "六、普通解说里也不要长期用男人、女人、男子、女子、男主、女主代替主要人物；能确认角色就写角色名，不能确认就写稳定身份或关系。\n"
            "七、画面细节只保留能配画面、推动因果或改变关系风险的部分；不要把衣服、站位、手势、眼神、表情、沙发、茶几、行李箱等连续铺成拉片记录。遇到一串物件和动作时，只取最关键的一两个画面锚点，然后写它推动了什么冲突。\n"
            "七点一、低信息视觉词被删掉后，正文篇幅必须由剧情因果和人物心理补足，不能把用户要求的长文案压成剧情梗概。\n"
            "七点二、禁止拉片影评腔和网文金句腔：不要写背景点评、过场点评、冲击力点评、文艺化凝视和绝对化判断。要把分析落成“这一步造成什么后果、谁被推到什么处境、人物为什么这么选”。\n"
            "八、平台合规表达始终生效：除必须原样保留的原片对白外，AI 新写的解说、开头和结尾要主动替换违禁词、敏感词、高风险直白词和过露骨表达，保持剧情事实不变；不要用答案式标签、江湖狠话、低俗狠话或过猛套话替代分析。\n"
            "九、信息增量只按客户本次明确要求执行：客户给了增量比例时，按该比例短打、分散、贴剧情；客户没要求增量比例时，只在剧情确实需要解释的位置自然补因果，不设默认百分比。客户明确要求“输出时用[增量类型]标记位置”时，最终口播稿必须保留方括号增量类型；客户没有明确要求保留时，增量类型才只做内部定位。\n"
            "十、增量不能夹在对白块里，不能紧贴[角色名]台词上一行或下一行；对白结束后先用普通解说接住情绪或立场，再放短增量。\n"
            "十一、不要把文案写成识别资料摘要、分镜清单、新闻通稿或书面影评；要像电影解说博主给观众讲故事，有场面、有因果、有判断、有承接。"
        )

    def truncate_video_copywriting_context_text(self, text, limit):
        text = str(text or "").strip()
        limit = max(int(limit or 0), 120)
        if len(text) <= limit:
            return text
        if hasattr(self, "limit_video_copywriting_memory_text"):
            try:
                return self.limit_video_copywriting_memory_text(text, limit)
            except Exception:
                pass
        head_len = max(int(limit * 0.64), 60)
        tail_len = max(limit - head_len - 24, 40)
        return f"{text[:head_len].rstrip()}\n……\n{text[-tail_len:].lstrip()}"

    def build_video_copywriting_current_script_context_block(self, chat_context, user_text=""):
        chat_context = chat_context if isinstance(chat_context, dict) else {}
        current_script = str(chat_context.get("current_script") or "").strip()
        if not current_script:
            return ""
        user_text = str(user_text or "").strip()
        compact = re.sub(r"\s+", "", user_text)
        revision_hint = bool(
            re.search(
                r"(上面|上一版|刚才|这个|这里|这段|文案|开头|引入|结尾|风格|口吻|对白|台词|增量|改|修改|优化|不好|不对|换成|删|删除|保留|继续|记住|代入式)",
                compact,
            )
        )
        intent_line = (
            "用户本轮像聊天一样指向上一版内容，请把下面这版当作当前编辑对象。"
            if revision_hint
            else "下面是右侧当前最新成稿；用户若要求继续、修改、保留或评价“上面/这个/上一版”，指的就是这版文案。"
        )
        return (
            "【当前已生成文案】\n"
            f"{intent_line}\n"
            "处理本轮要求时，先继承这版文案的剧情顺序、已形成的结构和此前对话要求；"
            "只改用户这次点名要改的地方。用户明确要求重新写/从头写时，再把这版只当参考。\n"
            f"{current_script}"
        )

    def build_video_copywriting_recent_chat_context_block(self, chat_context):
        chat_context = chat_context if isinstance(chat_context, dict) else {}
        history = chat_context.get("history_messages") or []
        if not isinstance(history, list) or not history:
            return ""
        current_script = str(chat_context.get("current_script") or "").strip()
        lines = []
        for message in history[-8:]:
            if not isinstance(message, dict):
                continue
            role = str(message.get("role") or "").strip()
            content = str(message.get("content") or "").strip()
            if not content:
                continue
            label = "用户" if role == "user" else "助手"
            if role == "assistant" and current_script and (
                content == current_script
                or content in current_script
                or current_script in content
            ):
                continue
            limit = 420 if role == "user" else 520
            lines.append(f"{label}：{self.truncate_video_copywriting_context_text(content, limit)}")
        if not lines:
            return ""
        return (
            "【最近对话上下文】\n"
            "下面是同一轮右侧对话里的近期交流，只用于理解用户说的“上面、这个、刚才、继续改”分别指什么。\n"
            + "\n".join(lines)
        )

    def clean_video_copywriting_writing_evidence_for_model(self, text):
        current = str(text or "").strip()
        if not current:
            return ""

        def strip_track(value, header, next_headers):
            next_part = "|".join(re.escape(item) for item in next_headers)
            pattern = (
                r"\n?"
                + re.escape(header)
                + r"\n.*?(?=\n(?:"
                + next_part
                + r")|\Z)"
            )
            return re.sub(pattern, "\n", value, flags=re.DOTALL)

        current = strip_track(
            current,
            "场景桥接轨：",
            ("增量落点轨：", "剧情事实核验轨：", "写作事件轨：", "紧凑写作轨：", "细节保真补丁："),
        )
        current = strip_track(
            current,
            "增量落点轨：",
            ("剧情事实核验轨：", "写作事件轨：", "紧凑写作轨：", "细节保真补丁："),
        )
        current = re.sub(
            r"剧情事实核验轨：\n使用规则：.*?\n",
            "时间线事实索引：\n",
            current,
            flags=re.DOTALL,
            count=1,
        )
        current = re.sub(
            r"(?:^|[。；;|]\s*)讲法[：:][^。；;|\n]*[。；;]?",
            "",
            current,
            flags=re.MULTILINE,
        )
        current = re.sub(r"(?:可用原声段|可用原声|可插原声|原声对白)\s*[：:=]", "对白理解线索：", current)
        current = re.sub(r"(?:剪辑参考|剪辑锚点|画面锚点|场面锚点|可配画面)\s*[：:=]", "画面事实：", current)
        current = re.sub(r"(?:解说重点|口播拍点)\s*[：:=]", "剧情要点：", current)
        current = re.sub(r"[；;]\s*([。；;\n])", r"\1", current)
        current = re.sub(r"\|\s*\|+", "|", current)
        current = re.sub(r"\n{4,}", "\n\n\n", current).strip()
        return current

    def build_video_copywriting_jiying_full_script_messages(self, user_text, chat_context, target_count=None):
        chat_context = chat_context if isinstance(chat_context, dict) else {}
        recognized_text = self.ensure_video_copywriting_full_writing_evidence_for_chat(
            chat_context.get("recognized_text") or self.video_copywriting_last_result.strip(),
            chat_context,
        )
        chat_context["recognized_text"] = recognized_text
        writing_evidence_reference = str(
            chat_context.get("writing_evidence_reference")
            or chat_context.get("video_content_reference")
            or recognized_text
            or ""
        ).strip()
        try:
            writing_evidence_reference = self.clean_video_copywriting_writing_evidence_for_model(writing_evidence_reference)
        except Exception:
            pass
        prompt_text = str(user_text or "").strip()
        agent_task_contract = build_agent_task_contract_block(
            chat_context,
            AgentComponent.VIDEO_COPYWRITING,
            user_instruction=prompt_text,
        )
        agent_quality_protocol = build_agent_quality_protocol_block()
        skill_block = ""
        skill_names = []
        if hasattr(self, "build_auto_applied_skill_user_prompt"):
            try:
                skill_block, skill_names = self.build_auto_applied_skill_user_prompt(
                    user_text=prompt_text,
                    recognized_text=writing_evidence_reference,
                    mode="video_copywriting",
                )
            except Exception as error:
                skill_block = ""
                skill_names = []
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"自动应用 Skill 加载失败，已跳过：{error}", level="WARN")
        chat_context["auto_applied_skill_names"] = list(skill_names or [])
        original_ratio_block = ""
        if hasattr(self, "build_video_copywriting_original_ratio_user_prompt_block"):
            try:
                original_ratio_block = self.build_video_copywriting_original_ratio_user_prompt_block(
                    prompt_text,
                    chat_context,
                )
            except Exception as error:
                original_ratio_block = ""
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"原片占比提示词加载失败，已跳过：{error}", level="WARN")
        requirement_profile = self.parse_video_copywriting_requirement_profile(prompt_text, target_count=target_count)
        target_info_for_compact = requirement_profile.get("target_info") if isinstance(requirement_profile.get("target_info"), dict) else {}
        continuity_ledger = build_project_continuity_ledger(
            writing_evidence_reference,
            target_info_for_compact,
        )
        chat_context["project_continuity_ledger"] = continuity_ledger
        continuity_block = format_project_continuity_ledger(continuity_ledger)
        long_request_compact = bool(
            int(target_info_for_compact.get("min", 0) or 0) >= 6500
            and len(writing_evidence_reference) >= 35000
        )
        clean_prompt_parts = []

        def append_clean_prompt_part(part):
            value = str(part or "").strip()
            if value:
                clean_prompt_parts.append(value)

        append_clean_prompt_part(
            "【识别资料使用方式】\n"
            "完整识别资料是事实库和时间轴，不是正文句式模板。写作时按资料真实顺序取用剧情、动作结果、地点变化和同场对白；"
            "低信息画面只保留能剪辑定位的一两个锚点，再写人物选择、因果、关系压力和下一步麻烦。"
        )
        try:
            style_instruction = (
                self.build_jiying_commentary_style_instruction(prompt_text, chat_context)
                if hasattr(self, "build_jiying_commentary_style_instruction")
                else ""
            )
            if style_instruction:
                chat_context["style_instruction"] = style_instruction
                append_clean_prompt_part(style_instruction)
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(f"整稿风格指令加载失败，已跳过：{error}", level="WARN")
        try:
            if long_request_compact and hasattr(self, "build_video_copywriting_compact_style_memory_instruction"):
                style_memory_instruction = self.build_video_copywriting_compact_style_memory_instruction()
            else:
                style_memory_instruction = (
                    self.build_video_copywriting_style_memory_instruction()
                    if hasattr(self, "build_video_copywriting_style_memory_instruction")
                    else ""
                )
            append_clean_prompt_part(style_memory_instruction)
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(f"本地风格记忆加载失败，已跳过：{error}", level="WARN")
        append_clean_prompt_part(self.build_video_copywriting_commentary_storytelling_contract())
        append_clean_prompt_part(continuity_block)
        append_clean_prompt_part(self.build_video_copywriting_universal_baseline_rules())
        append_clean_prompt_part(self.build_video_copywriting_local_formatting_notice(prompt_text))
        try:
            plan = self.build_video_copywriting_dynamic_budget_plan(
                requirement_profile,
                user_text=prompt_text,
                target_count=target_count,
            )
        except Exception:
            plan = {}
        rating_context_block = ""
        if hasattr(self, "format_movie_rating_context_for_prompt"):
            try:
                rating_context_block = self.format_movie_rating_context_for_prompt(
                    (chat_context or {}).get("rating_context")
                )
            except Exception:
                rating_context_block = ""
        if rating_context_block:
            append_clean_prompt_part("【评分上下文】\n" + rating_context_block)
        append_clean_prompt_part(skill_block)
        append_clean_prompt_part(original_ratio_block)
        dialogue_block_prompt = ""
        if hasattr(self, "build_video_copywriting_dialogue_block_prompt"):
            try:
                dialogue_limits = self.build_video_copywriting_dialogue_prompt_limits(
                    requirement_profile,
                    user_text=prompt_text,
                    target_count=target_count,
                )
                dialogue_block_prompt = self.build_video_copywriting_dialogue_block_prompt(
                    chat_context,
                    max_groups=int(dialogue_limits.get("groups", 12) or 12),
                    max_chars=int(dialogue_limits.get("chars", 3600) or 3600),
                    max_lines_per_group=int(dialogue_limits.get("lines_per_group", 5) or 5),
                    selection_budget=dialogue_limits.get("budget") if isinstance(dialogue_limits, dict) else None,
                )
            except Exception as error:
                dialogue_block_prompt = ""
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"同场对白组提示词加载失败，已跳过：{error}", level="WARN")
        increment_placement_block = ""
        prompt_code_contract = ""
        if hasattr(self, "build_video_copywriting_prompt_code_contract"):
            try:
                prompt_code_contract = self.build_video_copywriting_prompt_code_contract(
                    requirement_profile,
                    plan=plan,
                    user_text=prompt_text,
                    chat_context=chat_context,
                    writing_evidence_reference=writing_evidence_reference,
                    dialogue_block_prompt=dialogue_block_prompt,
                    increment_placement_block=increment_placement_block,
                    target_count=target_count,
                )
            except Exception as error:
                prompt_code_contract = ""
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"单次成稿合约编译失败，已跳过：{error}", level="WARN")
        current_script_block = self.build_video_copywriting_current_script_context_block(
            chat_context,
            user_text=prompt_text,
        )
        append_clean_prompt_part(current_script_block)
        append_clean_prompt_part(self.build_video_copywriting_recent_chat_context_block(chat_context))
        try:
            pattern_cards = (
                self.build_video_copywriting_learning_pattern_cards(
                    user_text=prompt_text,
                    requirement_profile=requirement_profile,
                    chat_context=chat_context,
                    limit=1800 if long_request_compact else 2400,
                )
                if hasattr(self, "build_video_copywriting_learning_pattern_cards")
                else ""
            )
            append_clean_prompt_part(pattern_cards)
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(f"学习库范式卡加载失败，已跳过：{error}", level="WARN")
        append_clean_prompt_part("【用户本次提示词】\n" + prompt_text)
        clean_prompt_block = "\n\n".join(clean_prompt_parts)
        output_reminder = (
            "现在开始一次性输出最终电影解说正文。"
            "完整执行用户本次提示词和通用提示词，并以当前完整识别资料为事实边界。"
            "只输出正文和软件要求的内部统计块，不输出任务说明、预算、检查过程、标题或后台规则名。"
            "原声对白只从可引用同场对白候选中选取，并放回原剧情节点；证据不足时使用旁白转述，不编事实或台词。"
        )
        metrics_instruction = f"""【软件内部一次性质检块】
完整正文结束后必须追加下面的内部统计块；软件会自动隐藏，用户看不到。不要把统计、质检、JSON 或字段名写进正文。
{METRICS_START}
{{
  "source_dialogue_ratio": 0.0,
  "increment_ratio": 0.0,
  "dialogue_ratio": 0.0,
  "similarity_percent": 0.0,
  "word_volume_ratio": 100.0,
  "causal_continuity_score": 0,
  "originality_score": 0,
  "retention_score": 0,
  "reveal_payoff_score": 0,
  "quality_level": "pass",
  "word_count_status": "pass",
  "dialogue_status": "pass",
  "increment_status": "pass",
  "similarity_status": "pass",
  "ending_completed": true,
  "has_fake_dialogue": false,
  "has_fact_error": false,
  "meets_user_instruction": true,
  "blocking_issues": [],
  "warnings": [],
  "summary": "已在同一次生成内完成隐藏自检"
}}
{METRICS_END}
统计口径：
- increment_ratio 由你按语义统计，只算剧情复述之外的分析、理解和电影外信息；对白、动作复述、同义改写和固定结尾不算增量。
- dialogue_ratio 只算最终正文中真实 [角色名]台词内容占全文有效内容的比例。
- source_dialogue_ratio 只算本轮可引用同场对白候选中的真实台词内容占完整写作证据有效内容的比例。
- similarity_percent 是你对最终稿与参考材料/学习样本的语义相似风险估计；不要照搬原句，超过 50 必须在同一次输出前自行改写普通解说句。
- word_volume_ratio 是最终正文有效字数相对用户目标字数的完成比例；字数略多只标 warning，不要因此截断结尾。
- causal_continuity_score 检查关键拍点是否说清触发原因、人物选择、直接后果和下一步压力；不能用编造动机抬分。
- originality_score 只评普通解说是否重组观察角度、主语、因果承接、句式和停顿；真实对白与必要事实重合不扣分。
- retention_score 检查开头之后是否持续有具体局势变化和观看动力；堆反问、刺激词、空转场和口头禅不能抬分。
- reveal_payoff_score 检查悬念是否按影片证据顺序提出并在后文兑现；提前剧透和只挖坑不回答都要扣分。
- 上述四项都按 0-100 返回，低于 75 时在 warnings 写明具体位置并先在同一次成稿内修正；不得为了分数新增影片不存在的事实。
- blocking_issues 只允许写事实错、假对白、结局没写完这三类严重问题；其他口吻、画面感、爆点强弱只放 warnings。
- 如果发现问题，先在同一次正文里自行修正，再返回最终正文；不要触发二次补写思路，不要要求软件再修一次。"""
        prompt_sections = [
            ("写作任务与参考", clean_prompt_block),
        ]
        if prompt_code_contract:
            prompt_sections.append(("单次成稿合约", prompt_code_contract))
        prompt_sections.append(("完整识别资料", writing_evidence_reference))
        if dialogue_block_prompt:
            prompt_sections.append(("可引用同场对白候选", dialogue_block_prompt))
        prompt_sections.append(("软件内部语义统计", metrics_instruction))
        prompt_sections.append(("输出提醒", output_reminder))
        prompt = "\n\n".join(
            f"<{label}>\n{content}\n</{label}>"
            for label, content in prompt_sections
            if str(content or "").strip()
        )
        system = (
            agent_task_contract
            + "\n"
            + agent_quality_protocol
            + "\n"
            + "你是电影解说文案写作模型。用户本次提示词和通用提示词共同组成最终要求。"
            "完整识别资料和可引用同场对白候选是当前电影的事实边界；Skill、学习库、风格卡和本地风格记忆只提供写法参考，不覆盖用户明示要求，也不改写电影事实。"
            "本轮只生成一次完整正文；不编事实、不编台词，不等待本地补稿或重写。"
            "不输出验收报告、任务单、预算表、检查过程、后台规则名或解释说明。"
        )
        if hasattr(self, "append_backend_log"):
            try:
                self.append_backend_log(
                    "完整识别资料不压缩，不做生成后补稿。"
                )
            except Exception:
                pass
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ]
