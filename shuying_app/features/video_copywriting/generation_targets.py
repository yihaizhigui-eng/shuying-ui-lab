# -*- coding: utf-8 -*-
"""Video copywriting target length parsing and generation trigger helpers."""

from __future__ import annotations

import re

_deps = {}
VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS = 9000
VIDEO_COPYWRITING_LONG_SCRIPT_PRECISE_TARGET_TRIGGER_CHARS = 3500
VIDEO_COPYWRITING_LONG_SCRIPT_SINGLE_TARGET_TOLERANCE = 0.025
VIDEO_COPYWRITING_LONG_SCRIPT_TRIGGER_CHARS = 6000



def configure_video_copywriting_generation_targets_dependencies(**deps):
    global VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS, VIDEO_COPYWRITING_LONG_SCRIPT_PRECISE_TARGET_TRIGGER_CHARS, VIDEO_COPYWRITING_LONG_SCRIPT_SINGLE_TARGET_TOLERANCE, VIDEO_COPYWRITING_LONG_SCRIPT_TRIGGER_CHARS
    _deps.update(deps)
    VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS = deps.get("VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS", VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS)
    VIDEO_COPYWRITING_LONG_SCRIPT_PRECISE_TARGET_TRIGGER_CHARS = deps.get("VIDEO_COPYWRITING_LONG_SCRIPT_PRECISE_TARGET_TRIGGER_CHARS", VIDEO_COPYWRITING_LONG_SCRIPT_PRECISE_TARGET_TRIGGER_CHARS)
    VIDEO_COPYWRITING_LONG_SCRIPT_SINGLE_TARGET_TOLERANCE = deps.get("VIDEO_COPYWRITING_LONG_SCRIPT_SINGLE_TARGET_TOLERANCE", VIDEO_COPYWRITING_LONG_SCRIPT_SINGLE_TARGET_TOLERANCE)
    VIDEO_COPYWRITING_LONG_SCRIPT_TRIGGER_CHARS = deps.get("VIDEO_COPYWRITING_LONG_SCRIPT_TRIGGER_CHARS", VIDEO_COPYWRITING_LONG_SCRIPT_TRIGGER_CHARS)


class VideoCopywritingGenerationTargetsMixin:
    def parse_video_copywriting_count_number(self, value):
        value = str(value or "").strip().replace(",", "").replace("，", "")
        if not value:
            return 0
        zh_digit_map = {
            "零": 0,
            "〇": 0,
            "一": 1,
            "二": 2,
            "两": 2,
            "三": 3,
            "四": 4,
            "五": 5,
            "六": 6,
            "七": 7,
            "八": 8,
            "九": 9,
        }
        if re.fullmatch(r"\d+(?:\.\d+)?", value):
            return int(float(value))
        if value in zh_digit_map:
            return zh_digit_map[value]
        total = 0
        section = 0
        number = 0
        unit_map = {"十": 10, "百": 100, "千": 1000}
        for char in value:
            if char in zh_digit_map:
                number = zh_digit_map[char]
            elif char in unit_map:
                section += (number or 1) * unit_map[char]
                number = 0
            elif char == "万":
                total += (section + number or 1) * 10000
                section = 0
                number = 0
        return int(total + section + number)

    def apply_video_copywriting_count_unit(self, value, unit):
        value = int(value or 0)
        unit = str(unit or "").strip()
        if unit == "万" and value < 10000:
            return value * 10000
        if unit == "千" and value < 1000:
            return value * 1000
        return value

    def normalize_video_copywriting_target_word_range(self, target, minimum=None, maximum=None, explicit=False, is_range=False):
        target = int(target or 0)
        minimum = int(minimum if minimum is not None else target)
        maximum = int(maximum if maximum is not None else target)
        if minimum > maximum:
            minimum, maximum = maximum, minimum
        if target <= 0:
            target = int((minimum + maximum) / 2) if maximum > 0 else 0
        if not is_range and target > 0:
            tolerance = max(80, int(target * VIDEO_COPYWRITING_LONG_SCRIPT_SINGLE_TARGET_TOLERANCE))
            minimum = max(1, target - tolerance)
            maximum = target + tolerance
        target = max(minimum, min(maximum, target)) if maximum > 0 else target
        if maximum > 0:
            minimum = min(minimum, maximum)
            target = min(target, maximum)
        return {
            "min": int(minimum),
            "max": int(maximum),
            "target": int(target),
            "explicit": bool(explicit),
            "is_range": bool(is_range),
        }

    def parse_video_copywriting_target_word_range(self, text):
        text = str(text or "").strip()
        if not text:
            return self.normalize_video_copywriting_target_word_range(0)
        number_pattern = r"\d+(?:\.\d+)?|[零〇一二两三四五六七八九十百千万]+"
        range_candidates = []
        range_pattern = re.compile(
            rf"(?P<left>{number_pattern})\s*(?P<left_unit>万|千)?\s*(?:-|~|—|到|至)\s*"
            rf"(?P<right>{number_pattern})\s*(?P<right_unit>万|千)?\s*(?:字|字符|中文字符)?"
        )
        for match in range_pattern.finditer(text):
            left = self.parse_video_copywriting_count_number(match.group("left"))
            right = self.parse_video_copywriting_count_number(match.group("right"))
            left_unit = match.group("left_unit")
            right_unit = match.group("right_unit")
            inherited_unit = right_unit or left_unit
            left = self.apply_video_copywriting_count_unit(left, left_unit or inherited_unit)
            right = self.apply_video_copywriting_count_unit(right, right_unit or inherited_unit)
            if left and right:
                lower, upper = sorted((left, right))
                range_candidates.append((lower, upper))
        if range_candidates:
            minimum, maximum = max(range_candidates, key=lambda item: item[1])
            target = int((minimum + maximum) / 2)
            return self.normalize_video_copywriting_target_word_range(
                target,
                minimum=minimum,
                maximum=maximum,
                explicit=True,
                is_range=True,
            )

        ascii_single_matches = re.findall(r"(?<!\d)(\d+)(?!\d)\s*(?:字|字符|中文字符)", text)
        if ascii_single_matches:
            target = max(int(value) for value in ascii_single_matches if int(value) > 0)
            return self.normalize_video_copywriting_target_word_range(target, explicit=True, is_range=False)

        single_candidates = []
        single_pattern = re.compile(
            rf"(?P<num>{number_pattern})\s*(?P<unit>万|千)?\s*(?:字|字符|中文字符)"
        )
        for match in single_pattern.finditer(text):
            value = self.parse_video_copywriting_count_number(match.group("num"))
            value = self.apply_video_copywriting_count_unit(value, match.group("unit"))
            if value:
                single_candidates.append(value)
        if single_candidates:
            target = max(single_candidates)
            return self.normalize_video_copywriting_target_word_range(target, explicit=True, is_range=False)
        if re.search(r"(长文案|长篇|超长|完整文案|完整流水账|一整篇|万字)", text):
            target = VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS
            tolerance = max(500, int(target * 0.08))
            return {
                "min": target - tolerance,
                "max": target + tolerance,
                "target": target,
                "explicit": False,
                "is_range": False,
            }
        return self.normalize_video_copywriting_target_word_range(0)


    def get_video_copywriting_long_target_info(self, user_text):
        info = dict(self.parse_video_copywriting_target_word_range(user_text))
        if int(info.get("target", 0) or 0) <= 0:
            info = self.parse_video_copywriting_target_word_range("长文案")
        info["min"] = max(1, int(info.get("min", 0) or 0))
        info["max"] = max(info["min"], int(info.get("max", info["min"]) or info["min"]))
        info["target"] = max(info["min"], min(info["max"], int(info.get("target", info["min"]) or info["min"])))
        return info


    def format_video_copywriting_target_word_label(self, target_info):
        target_info = target_info if isinstance(target_info, dict) else {}
        minimum = int(target_info.get("min", 0) or 0)
        maximum = int(target_info.get("max", 0) or 0)
        target = int(target_info.get("target", 0) or 0)
        if target_info.get("is_range") and minimum and maximum and minimum != maximum:
            return f"{minimum}-{maximum} 字"
        if target:
            return f"{target} 字"
        return f"{VIDEO_COPYWRITING_LONG_SCRIPT_DEFAULT_TARGET_CHARS} 字"

    def count_video_copywriting_script_chars(self, text):
        return len(re.sub(r"\s+", "", str(text or "")))

    def get_video_copywriting_generation_target_info(self, user_text):
        info = self.get_video_copywriting_long_target_info(user_text)
        info = dict(info or {})
        if info.get("is_range"):
            minimum = int(info.get("min", 0) or 0)
            maximum = int(info.get("max", minimum) or minimum)
            if maximum > minimum:
                range_width = maximum - minimum
                if maximum >= 6500:
                    target_ratio = 0.72
                elif maximum >= 3500:
                    target_ratio = 0.62
                else:
                    target_ratio = 0.50
                info["target"] = max(minimum, min(maximum, int(minimum + range_width * target_ratio)))
        return info
