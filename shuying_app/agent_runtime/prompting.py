# -*- coding: utf-8 -*-
"""Compile one authoritative task contract for all writing agents."""

from __future__ import annotations

from typing import Any

from .contracts import AgentComponent, AgentRequirements
from .movie_commentary_policy import build_movie_commentary_product_contract
from .requirements import format_agent_requirements


_COMPONENT_LABELS = {
    AgentComponent.VIDEO_COPYWRITING: "视频识别文案 Agent",
    AgentComponent.SELECTED: "精选作品 Agent",
    AgentComponent.WASH: "爆款洗稿 Agent",
}


def requirements_from_context(context: dict[str, Any] | None) -> AgentRequirements:
    source = context if isinstance(context, dict) else {}
    raw = source.get("agent_requirements")
    if isinstance(raw, AgentRequirements):
        return raw
    if isinstance(raw, dict):
        try:
            return AgentRequirements.model_validate(raw)
        except Exception:
            pass
    return AgentRequirements()


def _ratio_line(label: str, low: float | None, high: float | None) -> str:
    if low is None and high is None:
        return ""
    low_value = low if low is not None else high
    high_value = high if high is not None else low
    if low_value == high_value:
        return f"- {label}：{float(low_value):g}%（模型按语义统计并在首稿内达成）"
    return f"- {label}：{float(low_value):g}%-{float(high_value):g}%（模型按语义统计并在首稿内达成）"


def build_agent_task_contract_block(
    context: dict[str, Any] | None,
    component: AgentComponent | str,
    *,
    user_instruction: str = "",
) -> str:
    component_enum = component if isinstance(component, AgentComponent) else AgentComponent(str(component))
    requirements = requirements_from_context(context)
    lines = [
        "【总 Agent 本轮权威任务单】",
        f"- 执行组件：{_COMPONENT_LABELS.get(component_enum, component_enum.value)}",
        f"- 硬性要求摘要：{format_agent_requirements(requirements)}",
    ]
    if requirements.word_exact is not None:
        lines.append(f"- 有效正文字数：以 {requirements.word_exact} 字为中心，允许的浮动只采用用户原话或当前组件已有口径；模型必须在首稿内尽量达成。")
    elif requirements.word_min is not None or requirements.word_max is not None:
        lines.append(f"- 有效正文字数：{requirements.word_min or 0}-{requirements.word_max or '不限'} 字，模型必须在首稿内尽量落入区间；交付后如仍有偏差，只作为质检提醒，不得拒绝、空回或丢弃成稿。")
    original_line = _ratio_line("原片/真实对白占比", requirements.original_ratio_min, requirements.original_ratio_max)
    increment_line = _ratio_line("语义增量占比", requirements.increment_ratio_min, requirements.increment_ratio_max)
    if original_line:
        lines.append(original_line)
    if increment_line:
        lines.append(increment_line)
    if requirements.similarity_limit is not None:
        lines.append(f"- 相似度：不得超过 {requirements.similarity_limit:g}%，优先改普通解说，不改真实原片对白。")
    if requirements.supplement_opening is not None:
        lines.append(
            "- 开头：允许补写；长度按本次目标文案和独立开头合同动态确定。必须从当前影片具体冲突入戏，但除非用户明确指定，不套固定四句或固定口头禅。"
            if requirements.supplement_opening
            else "- 开头：禁止新增、抽取、前置或风格化，只从原稿/影片原起点继续。"
        )
    if requirements.opening_style:
        lines.append(f"- 开头风格：{requirements.opening_style}。")
    if requirements.ending_type:
        ending_label = "电视剧专用结尾" if requirements.ending_type == "tv" else "电影专用结尾"
        lines.append(
            f"- 结尾硬合同：{ending_label}目标 {requirements.ending_word_target or '按组件规定'} 字，"
            f"必须在 {requirements.ending_word_min or 0}-{requirements.ending_word_max or '不限'} 字内；"
            "只统计结尾区域，剧情正文总字数不参与这个硬限制。"
        )
        if requirements.ending_type == "tv":
            lines.append(
                "- 电视剧结尾会在正文完成后由独立子任务生成并验收；正文阶段必须写到当前原稿最后剧情状态，"
                "不能省略尾段、不能提前写电视剧总结，也不能添加电影式固定结尾。"
            )
    elif requirements.supplement_ending is not None:
        lines.append("- 结尾：允许按用户结构补写。" if requirements.supplement_ending else "- 结尾：禁止新增固定收尾、评分、祝福或互动，只保留原有结尾功能。")
    if requirements.output_format:
        lines.append(f"- 输出格式：{requirements.output_format}。真实对白必须是一行完整台词，不能拆断，不能写成冒号格式。")
    if user_instruction.strip():
        lines.append("- 用户本次原始指令必须逐项落实；任务单只做结构化确认，不得弱化、改写或遗漏用户原话。")
    lines.extend(
        [
            "- 事实优先级：当前完整识别资料/原稿 > 用户本次明示要求 > Skill 与学习库写法参考。Skill 不能改人物、剧情顺序、对白原句和结局。",
            "- 首稿要求：先在模型内部完成完整故事规划、硬指标核对和去 AI 味处理，再连续输出可直接交付的正文；不要把任务单、预算、自检或质检过程写给用户。",
            "- 交付原则：首稿必须在模型内部一次性完成规划、自检和修正；组件返回成稿后只记录质检提醒，不得因机械指标偏差拒绝、空回或丢弃可用正文。",
        ]
    )
    product_contract = build_movie_commentary_product_contract(component_enum)
    if product_contract:
        lines.extend(("", product_contract))
    return "\n".join(lines)


def build_agent_quality_protocol_block() -> str:
    return """【统一质检协议（只在模型内部执行）】
逐项核对：问题类型、严重程度、具体位置、目标值、当前值、修复方式。
发现问题时先在当前回答内部修正，再输出最终正文；不要输出质检表。
模型负责语义增量与原片/对白占比判断；软件本地只负责总字数、相似度和读取模型返回的比例，不用关键词冒充语义统计。"""
