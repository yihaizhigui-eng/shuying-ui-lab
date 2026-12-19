# -*- coding: utf-8 -*-
"""Build a stable task contract from UI options and natural-language requests."""

from __future__ import annotations

import re
from typing import Any

from .contracts import AgentComponent, AgentRequirements
from shuying_app.features.script_workspace.ending_contract import resolve_ending_contract


_RANGE_SEP = r"(?:-|~|～|—|–|至|到)"


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "是", "开启", "勾选"}:
        return True
    if text in {"0", "false", "no", "否", "关闭", "未勾选"}:
        return False
    return None


def _ratio_from_text(text: str, labels: tuple[str, ...]) -> tuple[float | None, float | None]:
    label_pattern = "|".join(re.escape(item) for item in labels)
    pattern = re.compile(
        rf"(?:{label_pattern})[^\d%。！？\n]{{0,24}}?"
        rf"(\d+(?:\.\d+)?)\s*%\s*(?:{_RANGE_SEP}\s*(\d+(?:\.\d+)?)\s*%)?",
        re.I,
    )
    match = pattern.search(text)
    if not match:
        return None, None
    low = float(match.group(1))
    high = float(match.group(2)) if match.group(2) else low
    return min(low, high), max(low, high)


def _word_target_from_text(text: str) -> tuple[int | None, int | None, int | None]:
    range_match = re.search(rf"(\d{{3,6}})\s*{_RANGE_SEP}\s*(\d{{3,6}})\s*字", text)
    if range_match:
        low = int(range_match.group(1))
        high = int(range_match.group(2))
        return None, min(low, high), max(low, high)
    exact_patterns = (
        r"(?:字数|篇幅|全文)\s*(?:为|是|控制在|达到|：|:)?\s*(\d{3,6})\s*字",
        r"(?:生成|写|输出)(?:一篇)?\s*(\d{3,6})\s*字",
    )
    for pattern in exact_patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1)), None, None
    return None, None, None


def build_agent_requirements(
    component: AgentComponent,
    instruction: str = "",
    context: dict[str, Any] | None = None,
    account_name: str = "",
) -> AgentRequirements:
    context = dict(context or {})
    text = str(instruction or "")
    exact, word_min, word_max = _word_target_from_text(text)
    context_exact = _number(context.get("word_exact"))
    context_word_min = _number(context.get("word_min"))
    context_word_max = _number(context.get("word_max"))
    if context_exact is not None:
        exact = int(context_exact)
        word_min = word_max = None
    elif context_word_min is not None or context_word_max is not None:
        exact = None
        word_min = int(context_word_min) if context_word_min is not None else None
        word_max = int(context_word_max) if context_word_max is not None else None
    if (
        component in {AgentComponent.SELECTED, AgentComponent.WASH}
        and context_exact is None
        and context_word_min is None
        and context_word_max is None
    ):
        # Ignore incidental length wording in rewrite prompts, but honor the
        # explicit range calculated by the local length-target controller.
        exact = word_min = word_max = None
    original_min, original_max = _ratio_from_text(text, ("原片", "原声", "对白"))
    increment_min, increment_max = _ratio_from_text(text, ("增量", "非剧情信息"))

    context_original = _number(
        context.get("original_ratio")
        or context.get("original_ratio_target")
        or context.get("target_original_ratio")
    )
    if context_original is not None:
        original_min = original_max = context_original
    else:
        context_original_min = _number(context.get("original_ratio_min"))
        context_original_max = _number(context.get("original_ratio_max"))
        if context_original_min is not None or context_original_max is not None:
            original_min = context_original_min
            original_max = context_original_max
    context_increment = _number(
        context.get("increment_ratio")
        or context.get("increment_ratio_target")
        or context.get("target_increment_ratio")
    )
    if context_increment is not None:
        increment_min = increment_max = context_increment
    else:
        context_increment_min = _number(context.get("increment_ratio_min"))
        context_increment_max = _number(context.get("increment_ratio_max"))
        if context_increment_min is not None or context_increment_max is not None:
            increment_min = context_increment_min
            increment_max = context_increment_max

    if increment_min is None and component == AgentComponent.WASH:
        increment_min, increment_max = 20.0, 22.0
    elif increment_min is None and component == AgentComponent.SELECTED:
        increment_min, increment_max = 35.0, 40.0

    supplement_opening = _boolean(context.get("supplement_opening"))
    if supplement_opening is None:
        supplement_opening = _boolean(context.get("supplementOpening"))
    supplement_ending = _boolean(context.get("supplement_ending"))
    if supplement_ending is None:
        supplement_ending = _boolean(context.get("supplementEnding"))
    tv_ending = _boolean(context.get("tv_ending"))
    if tv_ending is None:
        tv_ending = _boolean(context.get("tvEnding"))
    if supplement_opening is None:
        if re.search(r"(?:不要|不需要|无需|禁止|不)\s*补(?:充)?开头", text):
            supplement_opening = False
        elif re.search(r"补(?:充)?开头", text):
            supplement_opening = True
    if supplement_ending is None:
        if re.search(r"(?:不要|不需要|无需|禁止|不)\s*补(?:充)?结尾", text):
            supplement_ending = False
        elif re.search(r"补(?:充)?结尾", text):
            supplement_ending = True
    if tv_ending is None:
        if re.search(r"(?:不要|不需要|无需|禁止|不)\s*(?:电视剧|剧集).*?结尾", text):
            tv_ending = False
        elif re.search(r"(?:电视剧|剧集).*?结尾", text):
            tv_ending = True
    if tv_ending:
        supplement_ending = False
    ending_contract = None
    if component in {AgentComponent.SELECTED, AgentComponent.WASH}:
        ending_contract = resolve_ending_contract(
            component,
            supplement_ending=bool(supplement_ending),
            tv_ending=bool(tv_ending),
        )

    opening_style = str(context.get("opening_style") or context.get("openingStyle") or "").strip()
    if not opening_style:
        for label in ("悬念提问", "原片对白", "对白开头", "冲突开头", "反常识开头", "结果前置"):
            if label in text:
                opening_style = label
                break
    similarity_limit = _number(context.get("similarity_limit"))
    if similarity_limit is None:
        similarity_match = re.search(
            r"(?:相似度|查重(?:率|占比)?)\s*(?:最高|不能超过|低于|控制在|≤|<=|：|:)?\s*(\d+(?:\.\d+)?)\s*%",
            text,
        )
        if similarity_match:
            similarity_limit = float(similarity_match.group(1))
    return AgentRequirements(
        movie_name=str(context.get("movie_name") or "").strip(),
        presenter_name=str(context.get("presenter_name") or context.get("signature") or "").strip(),
        account_name=str(account_name or context.get("account_name") or "").strip(),
        word_exact=exact,
        word_min=word_min,
        word_max=word_max,
        original_ratio_min=original_min,
        original_ratio_max=original_max,
        increment_ratio_min=increment_min,
        increment_ratio_max=increment_max,
        similarity_limit=similarity_limit,
        supplement_opening=supplement_opening,
        opening_style=opening_style,
        supplement_ending=supplement_ending,
        tv_ending=tv_ending,
        ending_type=ending_contract.ending_type if ending_contract else "",
        ending_word_target=ending_contract.target_chars if ending_contract else None,
        ending_word_min=ending_contract.min_chars if ending_contract else None,
        ending_word_max=ending_contract.max_chars if ending_contract else None,
        output_format=(
            str(context.get("output_format") or "").strip()
            or ("[角色名]台词" if "[角色名]" in text or "角色名]台词" in text else "")
        ),
    )


def format_agent_requirements(requirements: AgentRequirements) -> str:
    parts = []
    if requirements.word_exact is not None:
        parts.append(f"字数 {requirements.word_exact} 字")
    elif requirements.word_min is not None or requirements.word_max is not None:
        parts.append(f"字数 {requirements.word_min or 0}-{requirements.word_max or '不限'} 字")
    if requirements.original_ratio_min is not None:
        if requirements.original_ratio_max == requirements.original_ratio_min:
            parts.append(f"原片 {requirements.original_ratio_min:g}%")
        else:
            parts.append(f"原片 {requirements.original_ratio_min:g}%-{requirements.original_ratio_max:g}%")
    if requirements.increment_ratio_min is not None:
        if requirements.increment_ratio_max == requirements.increment_ratio_min:
            parts.append(f"增量 {requirements.increment_ratio_min:g}%")
        else:
            parts.append(f"增量 {requirements.increment_ratio_min:g}%-{requirements.increment_ratio_max:g}%")
    if requirements.similarity_limit is not None:
        parts.append(f"相似度不超过 {requirements.similarity_limit:g}%")
    if requirements.supplement_opening is not None:
        parts.append("补开头" if requirements.supplement_opening else "不补开头")
    if requirements.opening_style:
        parts.append(f"开头风格 {requirements.opening_style}")
    if requirements.supplement_ending is not None and not requirements.tv_ending:
        parts.append("补结尾" if requirements.supplement_ending else "不补结尾")
    if requirements.tv_ending:
        parts.append("电视剧专用结尾")
    if requirements.ending_type and (
        requirements.ending_word_min is not None or requirements.ending_word_max is not None
    ):
        ending_label = "电视剧结尾" if requirements.ending_type == "tv" else "电影结尾"
        parts.append(
            f"{ending_label} {requirements.ending_word_min or 0}-"
            f"{requirements.ending_word_max or '不限'} 字"
        )
    if requirements.output_format:
        parts.append(f"格式 {requirements.output_format}")
    if requirements.account_name:
        parts.append(f"账号 {requirements.account_name}")
    return "、".join(parts) or "按当前组件设置执行"
