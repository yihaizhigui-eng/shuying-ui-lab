# -*- coding: utf-8 -*-
"""Deterministic scoring for one-pass video copywriting outputs.

This module does not repair or rewrite generated copy. It only reads the
current user prompt, derives the requirements that are actually present, and
scores the model output against those requirements.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


_ZH_DIGITS = {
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

_INCREMENT_LABEL_RE = re.compile(
    r"^\s*\[(?:[^\]\n]{0,20}增量|逻辑分析|动机分析|电影剧情以外|镜头语言|导演|伏笔解读|个人拆解|人物心理|剧情增量)[^\]\n]{0,20}\]\s*"
)
_DIALOGUE_LINE_RE = re.compile(r"^\s*`?\[([^\]\n]{1,40})\]\s*(.+?)\s*`?\s*$")
_GENERIC_ROLE_RE = re.compile(r"^(?:男主|女主|男人|女人|男子|女子|男|女|角色|某人|旁白|画外音)$")
_PUNCT_RE = re.compile(r"[^\w\u4e00-\u9fff]")
_SENSITIVE_RE = re.compile(
    r"(毒品|吸毒|贩毒|毒贩|毒枭|毒王|白粉|鸦片|枪支|手枪|开枪|枪声|火力|交火|狙击手|弹壳|"
    r"鲜血|血泊|血流成河|血淋淋|血雨腥风|尸体|遗体|满身是血|砍刀|砍断|斩断|断指|伤口|"
    r"杀戮|杀人|杀了|杀掉|杀死|砍死|杀红了眼|杀红眼|大开杀戒|暗杀|自杀|跳楼|纵身跃下|"
    r"教唆谋杀|谋杀|买命|以暴制暴|暴力|肾上腺素|深渊|评论区|点赞|关注|转发|三连|抖音)"
)
_ACTION_LIST_RE = re.compile(
    r"(沙发|茶几|手提包|行李箱|衣物|身体前倾|伸手|拉住|站位|表情|神色|眼神|穿着|身穿|"
    r"画面一转|镜头给到|镜头切到|屏幕显示|车门|方向盘|文件|桌上|墙上|门口|楼梯)"
)
def _compact(text: str) -> str:
    return re.sub(r"\s+", "", str(text or ""))


def parse_count_number(value: Any) -> int:
    text = str(value or "").strip().replace(",", "").replace("，", "")
    if not text:
        return 0
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return int(float(text))
    if text in _ZH_DIGITS:
        return int(_ZH_DIGITS[text])
    total = 0
    section = 0
    number = 0
    unit_map = {"十": 10, "百": 100, "千": 1000}
    seen = False
    for char in text:
        if char in _ZH_DIGITS:
            number = _ZH_DIGITS[char]
            seen = True
        elif char in unit_map:
            section += (number or 1) * unit_map[char]
            number = 0
            seen = True
        elif char == "万":
            total += (section + number or 1) * 10000
            section = 0
            number = 0
            seen = True
    result = total + section + number
    return int(result if seen else 0)


def _apply_count_unit(value: int, unit: str) -> int:
    value = int(value or 0)
    unit = str(unit or "").strip()
    if unit == "万" and value < 10000:
        return value * 10000
    if unit == "千" and value < 1000:
        return value * 1000
    return value


def parse_target_range(prompt: str) -> dict[str, Any]:
    text = str(prompt or "")
    number_pattern = r"\d+(?:\.\d+)?|[零〇一二两三四五六七八九十百千万]+"
    candidates: list[tuple[int, int]] = []
    range_re = re.compile(
        rf"(?P<left>{number_pattern})\s*(?P<left_unit>万|千)?\s*(?:-|~|—|到|至)\s*"
        rf"(?P<right>{number_pattern})\s*(?P<right_unit>万|千)?\s*(?:字|字符|中文字符)?"
    )
    for match in range_re.finditer(text):
        left = parse_count_number(match.group("left"))
        right = parse_count_number(match.group("right"))
        inherited_unit = match.group("right_unit") or match.group("left_unit")
        left = _apply_count_unit(left, match.group("left_unit") or inherited_unit)
        right = _apply_count_unit(right, match.group("right_unit") or inherited_unit)
        if left and right:
            candidates.append(tuple(sorted((left, right))))
    if candidates:
        minimum, maximum = max(candidates, key=lambda item: item[1])
        return {
            "min": minimum,
            "max": maximum,
            "target": int((minimum + maximum) / 2),
            "explicit": True,
            "is_range": True,
        }
    single_matches = re.findall(r"(?<!\d)(\d+)(?!\d)\s*(?:字|字符|中文字符)", text)
    if single_matches:
        target = max(int(value) for value in single_matches)
        tolerance = max(80, int(target * 0.025))
        return {
            "min": max(1, target - tolerance),
            "max": target + tolerance,
            "target": target,
            "explicit": True,
            "is_range": False,
        }
    return {"min": 0, "max": 0, "target": 0, "explicit": False, "is_range": False}


def _iter_prompt_clauses(prompt: str, keyword: str) -> list[str]:
    clauses: list[str] = []
    for sentence in re.split(r"[\r\n。！？!?；;]", str(prompt or "")):
        sentence = sentence.strip()
        if sentence and keyword in sentence:
            clauses.append(sentence[:180])
    return clauses


def parse_percent_range(prompt: str, *keywords: str) -> dict[str, Any]:
    number = r"\d+(?:\.\d+)?|[零一二两三四五六七八九十百千万]+"
    range_re = re.compile(
        rf"(?:百分之\s*)?(?P<left>{number})\s*(?P<left_mark>%|％)?\s*"
        rf"(?:-|~|—|到|至)\s*(?:百分之\s*)?(?P<right>{number})\s*(?P<right_mark>%|％)?"
    )
    single_re = re.compile(rf"(?:百分之\s*)?(?P<num>{number})\s*(?P<mark>%|％)?")
    for keyword in keywords:
        for clause in _iter_prompt_clauses(prompt, keyword):
            ratio_context = bool(re.search(r"(占比|比例|百分比|%|％|百分之)", clause))
            for match in range_re.finditer(clause):
                tail = clause[match.end() : match.end() + 4]
                has_percent = bool(
                    match.group("left_mark")
                    or match.group("right_mark")
                    or "百分之" in match.group(0)
                    or re.search(r"[%％]", tail)
                    or ratio_context
                )
                if not has_percent or re.search(r"(字|字符|分钟|秒|句|行)", tail):
                    continue
                low, high = sorted((parse_count_number(match.group("left")), parse_count_number(match.group("right"))))
                if low > 0 and high <= 100:
                    return {"text": f"{low:g}%-{high:g}%", "low": float(low), "high": float(high)}
            for match in single_re.finditer(clause):
                tail = clause[match.end() : match.end() + 12]
                has_percent = bool(match.group("mark") or "百分之" in match.group(0) or ratio_context or re.search(r"[%％]", tail[:4]))
                if not has_percent or re.search(r"(字|字符|分钟|秒|句|行)", tail[:4]):
                    continue
                value = parse_count_number(match.group("num"))
                if value > 0 and value <= 100:
                    return {"text": f"{value:g}%", "low": float(value), "high": float(value)}
    return {"text": "", "low": None, "high": None}


def parse_requirement_profile(prompt: str) -> dict[str, Any]:
    compact = _compact(prompt)
    target_info = parse_target_range(prompt)
    dialogue = parse_percent_range(prompt, "原声", "对白", "台词", "原片")
    increment = parse_percent_range(prompt, "增量", "信息增量", "剧情增量")
    return {
        "target_info": target_info,
        "exclude_dialogue_from_count": bool(
            re.search(r"(不包含|不含|不计算|不算).{0,12}(角色名|台词|对白|原声)", compact)
            or re.search(r"(角色名|台词|对白|原声).{0,12}(不包含|不含|不计算|不算)", compact)
        ),
        "exclude_punctuation_from_count": bool(
            re.search(r"(不包含|不含|不计算|不算).{0,8}(标点|符号)", compact)
            or re.search(r"(标点|符号).{0,8}(不包含|不含|不计算|不算)", compact)
        ),
        "exclude_increment_labels_from_count": bool(
            re.search(r"(不包含|不含|不计算|不算).{0,12}(增量标注|增量标签|情绪标注)", compact)
            or re.search(r"(增量标注|增量标签|情绪标注).{0,12}(不包含|不含|不计算|不算)", compact)
        ),
        "sentence_per_line": bool(re.search(r"每句(?:话)?一行|一句一行|一行一句|自然句一行|一个自然句一行", compact)),
        "dialogue_requested": bool(re.search(r"原声|对白|台词|\[角色名\]", compact)),
        "dialogue_ratio": dialogue,
        "increment_requested": bool(re.search(r"增量|信息增量|剧情增量|逻辑分析|动机分析|伏笔解读|镜头语言", compact)),
        "increment_ratio": increment,
        "increment_labels_required": bool(
            re.search(r"(输出时|最终|成稿|口播稿|必须|需要|要).{0,24}(\[增量类型\]|\[[^\]]*增量[^\]]*\]|增量标签|增量标记|标记位置)", compact)
            or re.search(r"(\[增量类型\]|\[[^\]]*增量[^\]]*\]).{0,24}(标记|输出|保留|显示)", compact)
        ),
        "sensitive_requested": bool(re.search(r"(违禁|敏感词|敏感表达).{0,16}(替换|同义词|规避|改写)|不要出现抖音", compact)),
        "strict_story_order": bool(re.search(r"(严格)?按照.*?(剧情顺序|时间顺序)|剧情顺序|时间线", compact)),
        "complete_plot": bool(re.search(r"剧情完整|每段剧情都要有|不能.*?一笔带过|不可以.*?一笔带过|主线.*?完整", compact)),
    }


def is_increment_line(line: str) -> bool:
    return bool(_INCREMENT_LABEL_RE.match(str(line or "").strip()))


def is_dialogue_line(line: str) -> bool:
    current = str(line or "").strip()
    match = _DIALOGUE_LINE_RE.match(current)
    if not match:
        return False
    role = match.group(1).strip()
    return not is_increment_line(current) and not re.search(
        r"(增量|逻辑|动机|镜头|伏笔|导演|人物|剧情|影评|观后感|金句|感悟|升华|互动|转折|铺垫|悬念|反转)",
        role,
    )


def count_chars(text: str, *, remove_punctuation: bool = False) -> int:
    value = str(text or "")
    if remove_punctuation:
        value = _PUNCT_RE.sub("", value)
    return len(re.sub(r"\s+", "", value))


def strip_increment_label(line: str) -> str:
    return _INCREMENT_LABEL_RE.sub("", str(line or "").strip(), count=1)


def split_dialogue(script: str) -> tuple[list[dict[str, Any]], list[str]]:
    dialogue: list[dict[str, Any]] = []
    narration: list[str] = []
    for raw in str(script or "").splitlines():
        line = str(raw or "").strip()
        if not line:
            continue
        match = _DIALOGUE_LINE_RE.match(line)
        if match and is_dialogue_line(line):
            dialogue.append({"line": line, "role": match.group(1).strip(), "body": match.group(2).strip().strip("`")})
        else:
            narration.append(line)
    return dialogue, narration


def count_effective_body_chars(script: str, profile: dict[str, Any]) -> int:
    parts: list[str] = []
    for raw in str(script or "").splitlines():
        line = str(raw or "").strip()
        if not line:
            continue
        if profile.get("exclude_dialogue_from_count") and is_dialogue_line(line):
            continue
        if profile.get("exclude_increment_labels_from_count"):
            line = strip_increment_label(line)
            line = re.sub(r"\[[^\]\n]{1,40}\]", "", line)
        parts.append(line)
    return count_chars("\n".join(parts), remove_punctuation=bool(profile.get("exclude_punctuation_from_count")))


def count_increment_chars(script: str, profile: dict[str, Any]) -> tuple[int, int, int]:
    remove_punctuation = bool(profile.get("exclude_punctuation_from_count"))
    lines = [str(line or "").strip() for line in str(script or "").splitlines()]
    total = count_effective_body_chars(script, profile)
    increment_chars = 0
    block_count = 0
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line:
            index += 1
            continue
        if is_increment_line(line):
            block_count += 1
            body_parts = [strip_increment_label(line)]
            lookahead = index + 1
            followups = 0
            while lookahead < len(lines) and followups < 2:
                next_line = lines[lookahead]
                if not next_line or is_dialogue_line(next_line) or is_increment_line(next_line):
                    break
                if re.search(r"(再说|转眼|直到|哪知|不料|这时|另一边|接着|随后)", next_line) and followups > 0:
                    break
                body_parts.append(next_line)
                followups += 1
                lookahead += 1
            increment_chars += count_chars("\n".join(body_parts), remove_punctuation=remove_punctuation)
            index = max(index + 1, lookahead)
            continue
        if not profile.get("increment_labels_required") and re.search(r"(这说明|意味着|表面上|但你|导演|镜头|伏笔|动机|心理|逻辑|现实里|换句话说)", line):
            increment_chars += count_chars(line, remove_punctuation=remove_punctuation)
        index += 1
    return increment_chars, total, block_count


def dialogue_stats(script: str, profile: dict[str, Any]) -> dict[str, Any]:
    dialogue, _narration = split_dialogue(script)
    chars = sum(count_chars(item.get("body", "")) for item in dialogue)
    body_chars = count_effective_body_chars(script, profile)
    ratio_base = body_chars + chars if profile.get("exclude_dialogue_from_count") else count_chars(script)
    blocks = 0
    previous_dialogue = False
    singleton_blocks = 0
    current_block_len = 0
    repeated: dict[str, int] = {}
    generic_roles = 0
    for raw in str(script or "").splitlines() + [""]:
        line = str(raw or "").strip()
        if is_dialogue_line(line):
            if not previous_dialogue:
                blocks += 1
                current_block_len = 0
            previous_dialogue = True
            current_block_len += 1
            match = _DIALOGUE_LINE_RE.match(line)
            if match:
                role = match.group(1).strip()
                body = re.sub(r"\s+", "", match.group(2).strip())
                if _GENERIC_ROLE_RE.match(role):
                    generic_roles += 1
                if body:
                    repeated[body] = repeated.get(body, 0) + 1
        else:
            if previous_dialogue and current_block_len == 1:
                singleton_blocks += 1
            previous_dialogue = False
            current_block_len = 0
    duplicate_lines = sorted([body for body, count in repeated.items() if count > 1], key=len, reverse=True)[:8]
    return {
        "chars": chars,
        "ratio": chars / max(ratio_base, chars, 1) * 100.0,
        "line_count": len(dialogue),
        "block_count": blocks,
        "singleton_blocks": singleton_blocks,
        "generic_role_lines": generic_roles,
        "duplicate_dialogue_bodies": duplicate_lines,
    }


def _range_status(value: float, low: float | None, high: float | None, tolerance: float = 0.05) -> str:
    if low is not None and value + tolerance < low:
        return "low"
    if high is not None and value - tolerance > high:
        return "high"
    return "ok"


def score_video_copywriting_script(script: str, user_prompt: str, *, movie_name: str = "") -> dict[str, Any]:
    profile = parse_requirement_profile(user_prompt)
    target_info = profile.get("target_info") or {}
    body_chars = count_effective_body_chars(script, profile)
    dialogue = dialogue_stats(script, profile)
    increment_chars, increment_total, increment_blocks = count_increment_chars(script, profile)
    increment_ratio = increment_chars / max(increment_total, 1) * 100.0
    dialogue_ratio_req = profile.get("dialogue_ratio") or {}
    increment_ratio_req = profile.get("increment_ratio") or {}
    requirements: list[dict[str, Any]] = []
    issues: list[str] = []
    hard_pass = True
    # This scorer is a metrics reporter. Severe blocking is handled by
    # validate_video_copywriting_final_script so local code does not turn
    # user-specific writing targets into hidden rewrite/fallback decisions.
    hard_requirement_kinds: set[str] = set()

    def add_requirement(kind: str, label: str, value: Any, low: Any = None, high: Any = None, status: str = "ok", detail: str = "") -> None:
        nonlocal hard_pass
        requirements.append(
            {"kind": kind, "label": label, "value": value, "low": low, "high": high, "status": status, "detail": detail}
        )
        if status not in {"ok", "info"} and kind in hard_requirement_kinds:
            hard_pass = False
            issues.append(detail or f"{label}未达标")

    target_min = int(target_info.get("min", 0) or 0)
    target_max = int(target_info.get("max", 0) or 0)
    if target_min or target_max:
        status = "ok"
        if target_min and body_chars < target_min:
            status = "low"
        elif target_max and body_chars > target_max:
            status = "high"
        add_requirement(
            "length",
            "有效正文",
            body_chars,
            low=target_min or None,
            high=target_max or None,
            status=status,
            detail=f"有效正文约 {body_chars} 字，用户目标 {target_min or '-'}-{target_max or '-'} 字。",
        )

    if profile.get("dialogue_requested") and dialogue_ratio_req.get("low") is not None:
        status = _range_status(dialogue["ratio"], dialogue_ratio_req.get("low"), dialogue_ratio_req.get("high"))
        add_requirement(
            "dialogue",
            "对白占比",
            round(dialogue["ratio"], 2),
            low=dialogue_ratio_req.get("low"),
            high=dialogue_ratio_req.get("high"),
            status=status,
            detail=(
                f"对白约 {dialogue['ratio']:.1f}%，用户要求 {dialogue_ratio_req.get('text')}；"
                f"{dialogue['line_count']} 行/{dialogue['block_count']} 组，正文约 {dialogue['chars']} 字。"
            ),
        )
    elif profile.get("dialogue_requested"):
        add_requirement("dialogue", "对白使用", dialogue["line_count"], status="info", detail="用户要求对白但未给比例，只记录不做比例硬判。")

    if profile.get("increment_requested") and increment_ratio_req.get("low") is not None:
        status = _range_status(increment_ratio, increment_ratio_req.get("low"), increment_ratio_req.get("high"))
        if profile.get("increment_labels_required") and increment_blocks <= 0:
            status = "low"
        add_requirement(
            "increment",
            "增量占比",
            round(increment_ratio, 2),
            low=increment_ratio_req.get("low"),
            high=increment_ratio_req.get("high"),
            status=status,
            detail=(
                f"增量约 {increment_ratio:.1f}%，用户要求 {increment_ratio_req.get('text')}；"
                f"有效增量约 {increment_chars} 字/{increment_blocks} 处。"
            ),
        )
    elif profile.get("increment_requested"):
        add_requirement("increment", "增量使用", increment_blocks, status="info", detail="用户要求增量但未给比例，只记录不做比例硬判。")

    dialogue_quality_issues = []
    if dialogue.get("singleton_blocks"):
        dialogue_quality_issues.append(f"单句对白块 {dialogue['singleton_blocks']} 组")
    if dialogue.get("generic_role_lines"):
        dialogue_quality_issues.append(f"泛角色对白 {dialogue['generic_role_lines']} 行")
    if dialogue.get("duplicate_dialogue_bodies"):
        dialogue_quality_issues.append(f"重复对白 {len(dialogue['duplicate_dialogue_bodies'])} 条")
    if dialogue_quality_issues:
        add_requirement(
            "dialogue_quality",
            "对白连续性",
            len(dialogue_quality_issues),
            status="warn",
            detail="；".join(dialogue_quality_issues),
        )

    dialogue_lines, narration_lines = split_dialogue(script)
    narration_text = "\n".join(narration_lines)
    sensitive_hits = sorted(set(_SENSITIVE_RE.findall(narration_text)))
    if profile.get("sensitive_requested") and sensitive_hits:
        add_requirement(
            "sensitive",
            "敏感表达",
            len(sensitive_hits),
            status="warn",
            detail="旁白仍有用户要求替换的敏感/平台词：" + "、".join(sensitive_hits[:12]),
        )

    dash_count = len(re.findall(r"(?m)^(?!\[[^\]\n]{1,40}\]).*[—－-]{2,}", script))
    action_hits = len(_ACTION_LIST_RE.findall(narration_text))
    narration_count = max(len(narration_lines), 1)
    action_density = action_hits / narration_count
    if dash_count:
        add_requirement("format", "破折号", dash_count, status="warn", detail=f"旁白仍有连续破折号/拖尾符号 {dash_count} 处。")
    if action_density >= 0.18 and action_hits >= 18:
        add_requirement(
            "style",
            "拉片清单风险",
            round(action_density, 3),
            status="warn",
            detail=f"低信息动作/物件词约 {action_hits} 次，可能仍像分镜清单。",
        )

    score = 100.0
    for item in requirements:
        status = item.get("status")
        if status == "low" or status == "high":
            score -= 22.0
        elif status == "warn":
            score -= 8.0
    score = max(0.0, round(score, 1))
    return {
        "movie": movie_name,
        "score": score,
        "hard_pass": bool(hard_pass),
        "issues": issues[:12],
        "profile": profile,
        "metrics": {
            "effective_chars": body_chars,
            "visible_chars": count_chars(script),
            "dialogue": dialogue,
            "increment_chars": increment_chars,
            "increment_total_chars": increment_total,
            "increment_ratio": increment_ratio,
            "increment_blocks": increment_blocks,
            "sensitive_hits": sensitive_hits,
            "narration_line_count": len(narration_lines),
            "dialogue_line_count": len(dialogue_lines),
            "action_list_hits": action_hits,
            "dash_count": dash_count,
        },
        "requirements": requirements,
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Score a video copywriting script against a dynamic user prompt.")
    parser.add_argument("--script", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--movie", default="")
    args = parser.parse_args()
    script = Path(args.script).read_text(encoding="utf-8-sig", errors="replace")
    prompt = Path(args.prompt).read_text(encoding="utf-8-sig", errors="replace")
    print(json.dumps(score_video_copywriting_script(script, prompt, movie_name=args.movie), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
