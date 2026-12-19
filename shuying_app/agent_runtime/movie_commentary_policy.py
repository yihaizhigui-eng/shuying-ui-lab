# -*- coding: utf-8 -*-
"""Domain policy shared by ShuYing movie-commentary writing components."""

from __future__ import annotations

from typing import Any

from .contracts import AgentComponent


MOVIE_WRITING_COMPONENTS = {
    AgentComponent.VIDEO_COPYWRITING,
    AgentComponent.SELECTED,
    AgentComponent.WASH,
}


_COMPONENT_FOCUS = {
    AgentComponent.VIDEO_COPYWRITING: "以当前影片识别证据为事实边界，从零组织一篇完整电影解说",
    AgentComponent.SELECTED: "保留原稿事实与时间线，增加贴剧情的理解深度并重构普通解说表达",
    AgentComponent.WASH: "锁定原稿剧情拍点与真实对白，用新的叙事骨架完成低相似表达",
}


def normalize_movie_component(component: AgentComponent | str) -> AgentComponent:
    return component if isinstance(component, AgentComponent) else AgentComponent(str(component))


def is_movie_writing_component(component: AgentComponent | str) -> bool:
    try:
        return normalize_movie_component(component) in MOVIE_WRITING_COMPONENTS
    except (TypeError, ValueError):
        return False


def resolve_project_length_profile(
    context: dict[str, Any] | None,
    *,
    source_chars: int = 0,
) -> dict[str, int | str | bool]:
    """Resolve length from this task only; there is deliberately no product-wide cap."""
    source = context if isinstance(context, dict) else {}

    def positive_int(*keys: str) -> int:
        for key in keys:
            try:
                value = int(source.get(key) or 0)
            except (TypeError, ValueError):
                continue
            if value > 0:
                return value
        return 0

    actual_source_chars = max(int(source_chars or 0), positive_int("source_chars", "current_script_chars"))
    target = positive_int("requested_target_chars", "target_chars", "word_exact")
    low = positive_int("word_min") or target
    high = positive_int("word_max") or target
    if low and high and high < low:
        high = low
    mode = "user_target" if target or low or high else "actual_source"
    return {
        "mode": mode,
        "source_chars": actual_source_chars,
        "target_chars": target,
        "word_min": low,
        "word_max": high,
        "has_fixed_product_cap": False,
    }


def movie_commentary_objective_profile(component: AgentComponent | str) -> dict[str, Any]:
    component_enum = normalize_movie_component(component)
    if component_enum not in MOVIE_WRITING_COMPONENTS:
        return {}
    return {
        "domain": "movie_commentary",
        "component": component_enum.value,
        "focus": _COMPONENT_FOCUS[component_enum],
        "priority": [
            "current_project_facts",
            "causal_continuity",
            "reveal_and_payoff",
            "original_expression",
            "oral_delivery",
            "mechanical_metrics",
        ],
        "quality_dimensions": [
            "factual_accuracy",
            "causal_continuity",
            "originality",
            "retention",
            "reveal_payoff",
        ],
        "project_length_policy": "actual_user_task",
    }


def build_movie_commentary_product_contract(component: AgentComponent | str) -> str:
    component_enum = normalize_movie_component(component)
    if component_enum not in MOVIE_WRITING_COMPONENTS:
        return ""
    focus = _COMPONENT_FOCUS[component_enum]
    return f"""【述影电影解说产品合同】
- 本组件目标：{focus}。
- 优先级固定为：当前项目事实正确 > 人物与因果连续 > 悬念提出和后文兑现 > 普通解说原创重构 > 真人口播质感 > 字数、比例等机械指标。低优先级不能破坏高优先级。
- 项目长度按用户本次实际原稿、识别资料和目标字数决定，不设固定产品上限，也不从历史项目继承长度。单次上下文不足时按剧情拍点分段，必须传递人物状态、已知事实、未兑现悬念和上一段直接后果，不能直接截掉中段。
- 写作前在内部建立事实链：每个关键拍点都核对“触发原因 -> 人物选择 -> 可见后果 -> 关系/信息变化 -> 下一步压力”。证据只能证明发生了什么时，不擅自补动机；用克制旁白保留未知。
- 信息释放必须跟随影片真实揭示顺序。悬念只能来自当前已经出现的冲突、误判或风险；后文必须在对应证据出现时兑现，不能只挖坑不回答，也不能为了钩子提前泄露真相。
- 留存不等于堆反问和刺激词。每个叙事小单元先承接上一结果，再给新动作或新信息，最后留下一个具体的新压力；连续反问、空转场、假悬念和重复口头禅都要删除。
- 原创度来自重新组织普通解说的观察角度、主语、因果承接、句式和停顿，不来自同义词替换。真实对白与剧情事实保持不变；学习库和 Skill 只学习方法，不复用历史原句、人物、情节或固定壳子。
- 开头先用当前影片的具体人物、现场动作或异常结果让观众入戏。除非用户明确指定，不强制“前一秒/下一秒”“问题来了”或固定自我介绍句式；署名和片名需要出现时自然承接一次即可。
- 流量目标用可解释的观看动力实现：开头建立问题，中段持续改变局势，关键反转按证据揭示，结尾兑现前文问题和人物代价。禁止用与正文无关的夸张标题感、虚假承诺或诱导互动冒充爆款。"""
