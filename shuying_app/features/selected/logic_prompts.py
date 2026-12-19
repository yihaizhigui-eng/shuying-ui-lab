# -*- coding: utf-8 -*-
"""Selected-script prompt builders."""

from __future__ import annotations

import re
import math
import threading
import tkinter as tk
from tkinter import messagebox

from shuying_app.features.ai_metrics import METRICS_END, METRICS_START
from shuying_app.features.script_workspace.ending_contract import get_ending_contract
from shuying_app.features.script_workspace.opening_contract import resolve_opening_length_range
from shuying_app.features.script_workspace.length_target import (
    build_length_strategy_contract,
    build_originality_reconstruction_contract,
    get_context_length_range,
)

_deps = {}


def configure_selected_logic_prompts_dependencies(**deps):
    _deps.update(deps)
    globals().update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"selected logic dependency not configured: {name}")
    return value


class SelectedLogicPromptsMixin:
    def get_selected_pre_contract_ending_steps_text(self):
        contract = get_ending_contract("selected", "movie")
        return f"""下面是结尾的内部执行顺序，只用于组织内容，绝对不能把步骤名、栏目名、任务词或方括号总结句写进成稿。
总要求：结尾必须以“故事到这里就结束了，”开头；目标 {contract.target_chars} 字，必须控制在 {contract.min_chars}-{contract.max_chars} 字；输出不要加编号，不要写“第一步/第二步”，也不要写小标题。
按这个顺序暗中完成：
- 先把影片最后发生了什么讲清楚，交代关键人物最后落到哪里，主要问题怎么收住。
- 接一句真实判断，点出这部片子让人难受、震动、上头或后劲大的地方，必须贴前文具体剧情。
- 用“我看完最直接的感觉是……”或类似口播句，说出博主自己的真实感受。
- 写一句短、有记忆点的判断压住情绪，但不要鸡汤化。
- 自然出现一次《片名》，把片名揉进一句观后判断里；这句话必须来自前文具体情节，不允许写成标题式总结。
- 如果有可靠豆瓣评分，就写“豆瓣 X.X 分，我觉着……”；如果没有可靠评分，不允许编造具体分数，可以写“豆瓣评分暂时没有稳定参考，但只按我的观感来讲，我觉着……”。
- 把电影落到生活经验里，说它提醒了什么，语气要像聊天，不要写成口号。
- 先用“希望 / 愿”之类的话做情绪祝福或温柔收束；然后抛出一个和电影关键取舍相关的二选一问题；最后必须使用固定收尾：“好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是[目前IP名]。期待下一部电影里再次与你见面。”
禁止公式句：不要用“片名 + 讲的就是 / 讲的是 / 这就是 / 这才是 / 表面上本质上”这类标题式总结。"""

    def get_selected_increment_strategy_text(self, context):
        ratio = None
        if isinstance(context, dict):
            ratio = context.get("source_increment_ratio")
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            ratio = None

        if ratio is None:
            return """原稿增量占比由你在本次生成前内部语义判断：先通读原稿，区分剧情复述、对白和剧情以外信息；如果原稿已有增量偏高，就减少、合并或压缩空泛增量，把最终成稿压回 35%-40%；如果不足，只补缺口；不要重复补同类增量。"""
        if ratio < 32:
            return f"""原稿增量占比约 {ratio:.1f}%，明显不足：这次需要补足缺口，但只补有效增量，把最终成稿控制在 35%-40%；不要为了凑比例插空话。"""
        if ratio < 35:
            return f"""原稿增量占比约 {ratio:.1f}%，略低：只做少量补充，把关键节点的动机、风险、潜台词补到位，最终成稿控制在 35%-40%。"""
        if ratio <= 40:
            return f"""原稿增量占比约 {ratio:.1f}%，已经达标：本次重点是整篇洗稿降重和表达升级，不要主动增加新知识卡；只保留、改写和重排已有有效增量。"""
        return f"""原稿增量占比约 {ratio:.1f}%，已经偏高：本次重点是洗稿降重，并压缩空泛分析、套话和重复判断；保留有效增量，最终成稿最低不得低于 35%，上限按 40% 控制。"""

    def build_selected_increment_budget_text(self, text, context=None, current_ratio=None, mode="generation"):
        total_chars = self.count_wash_text_chars(text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(text or "")))
        total_chars = max(int(total_chars or 0), 1)
        ratio = current_ratio
        if ratio is None and isinstance(context, dict):
            ratio = context.get("source_increment_ratio")
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            ratio = None

        _source_chars, target_low, _target_high = self.get_selected_length_target_range(context, text)
        expected_chars = int(target_low or total_chars) if mode == "generation" else total_chars
        target_ratio = 37.0
        average_block_chars = 72
        if ratio is None:
            estimated_blocks = max(10, min(46, round(expected_chars * 0.28 / average_block_chars)))
            density = max(220, min(620, int(expected_chars / max(estimated_blocks, 1))))
            return (
                f"本轮增量预算：原稿增量占比未稳定获取，完整成稿至少安排约 {estimated_blocks}-{estimated_blocks + 4} 段短增量，"
                f"平均每 {density} 字左右自然插入一段。"
                "每段一到两句，约 45-90 字，只写剧情之外的因果、动机、风险、潜台词、关系变化或选择代价。"
                "可以把原稿里空泛的动作流水账改写成增量，但不要把剧情复述、同义改写、普通动作描述当增量。"
            )
        if ratio < 35:
            current_increment_chars = total_chars * ratio / 100
            target_increment_chars = expected_chars * target_ratio / 100
            deficit_chars = max(target_increment_chars - current_increment_chars, expected_chars * (35 - ratio) / 100)
            block_count = max(4, min(56, int((deficit_chars + average_block_chars - 1) // average_block_chars)))
            density = max(180, min(620, int(expected_chars / max(block_count, 1))))
            return (
                f"本轮增量预算：当前估算增量约 {ratio:.1f}%，低于 35%。"
                f"本稿必须新增或改写出约 {block_count}-{block_count + 3} 段短增量，平均每 {density} 字左右自然插入一段。"
                "每段一到两句，45-90 字，必须写成自然口播句，不要输出 [增量]、增量类型或加粗标记。"
                "优先补在人物做选择、局势转折、信息反常、压力升级、关系变化、关键台词之后；"
                "优先把空镜头、动作流水账、重复转场改成因果解释型增量，不要只靠扩写加字；"
                "不要集中堆在开头或结尾，不要贴着对白行，不要用空泛影评凑数。"
            )
        if ratio <= 40:
            return (
                f"本轮增量预算：当前估算增量约 {ratio:.1f}%，已经在目标区间。"
                "原则上不新增大段增量，只允许为衔接和关键节点补 0-2 段短增量；重点改写原文骨架、降低相似度。"
            )
        current_increment_chars = total_chars * ratio / 100
        target_increment_chars = expected_chars * target_ratio / 100
        excess_chars = max(current_increment_chars - target_increment_chars, expected_chars * (ratio - 40) / 100)
        block_count = max(2, min(36, int((excess_chars + average_block_chars - 1) // average_block_chars)))
        return (
            f"本轮增量预算：当前估算增量约 {ratio:.1f}%，已经偏高。"
            f"本稿不再新增知识卡，必须在正文中段压缩或合并约 {block_count}-{block_count + 2} 段空泛增量，"
            "优先删短重复判断、套话分析、远离剧情的背景课，只保留贴当前剧情的有效增量；"
            "开头钩子、起讲承接语和结尾结构不参与压缩，最终成稿最低不得低于 35%，上限按 40% 控制。"
        )

    def build_selected_full_coverage_contract(self, source_text, original_opening, context):
        body_chars = self.count_wash_text_chars(source_text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(source_text or "")))
        opening_chars = self.count_wash_text_chars(original_opening) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(original_opening or "")))
        try:
            full_source_chars = int((context or {}).get("selected_full_source_chars") or 0)
        except (TypeError, ValueError):
            full_source_chars = 0
        if full_source_chars <= 0:
            full_source_chars = body_chars + opening_chars
        target_low, target_high = get_context_length_range(full_source_chars, context)
        preferred_chars = int((context or {}).get("target_chars") or target_low)
        guard = str((context or {}).get("global_guard") or "").strip()
        guard_block = f"\n\n【剧情事实护栏】\n{guard}" if guard else ""
        supplement_opening = bool((context or {}).get("supplement_opening"))
        supplement_ending = bool((context or {}).get("supplement_ending"))
        independent_movie_ending = bool((context or {}).get("independent_movie_ending"))
        opening_min, opening_target, opening_max = resolve_opening_length_range(context, source_text)
        tv_ending = bool((context or {}).get("tv_ending"))
        if independent_movie_ending:
            ending_coverage_rule = (
                "- 电影专用结尾已交给软件后置子任务单独生成：当前阶段只写剧情正文，必须覆盖到原稿最后结局，"
                "但不要写“故事到这里就结束了”、豆瓣评分、祝福、二选一互动或固定收尾。"
            )
        elif tv_ending:
            ending_coverage_rule = (
                "- 电视剧专用结尾已交给软件后置子任务单独生成：当前阶段只写剧情正文，必须覆盖到原稿最后剧情状态，"
                "不要提前写剧情总结、情绪升华、固定收尾、下一集钩子或后续剧情。"
            )
        elif supplement_ending:
            ending_coverage_rule = (
                "- 必须按原稿剧情顺序覆盖到最后结局：先写完正文剧情，再在全文最后 380-460 字完成结尾结构；结尾结构只能出现在全文最后，不能替代正文。"
            )
        else:
            ending_coverage_rule = (
                "- 必须按原稿剧情顺序覆盖到最后结局：结尾只做原位洗稿，不新增固定收尾、豆瓣评分、祝福或二选一互动。"
            )
        opening_coverage_rule = (
            "- 如果上方已拆出原声对白开头，下面的普通解说文案就是对白之后的完整剧情主体，不是摘要；必须从第一场正文一直洗到片尾。"
            if supplement_opening
            else "- 用户未勾选补开头：不要拆出、抽取、挪动或新增开头，只按原稿现有开头结构原位洗稿。"
        )
        length_strategy = build_length_strategy_contract(context, full_source_chars)
        return f"""【全文覆盖硬规则】
- 这次输出必须是一篇从开头承接到片尾结局的完整精选口播稿，不是摘要、不是片段、不是结尾八步示范、不是影评总结。
- 原稿有效字数约 {full_source_chars} 字；本次实际目标为 {target_low}-{target_high} 字，优先接近 {preferred_chars} 字。
- 输出前必须把全文尽量压到 {target_low}-{target_high} 字；增量、对白承接和结尾都必须包含在这个总量里，不能额外加字。
- 如果内部粗估超过 {target_high} 字，先压缩重复复述、长增量、套话转场、背景解释和冗余情绪句，压回 {target_low}-{target_high} 字后再输出。
{ending_coverage_rule}
- 如果模型在长度、增量、对白和结尾之间需要取舍，优先级固定为：剧情完整度 > 原文案对白占比一致 > 关键人物关系 > 相似度降重 > 增量占比 > 结尾字数微调。
- 如果一次输出仍有少量字数偏差，不能拒绝交付、不能输出空结果，也不能把正文改成摘要；必须保留完整剧情正文。
- 禁止提前收束：在写到原稿最后主要结局之前，不要出现“故事到这里就结束了”“最后我们再说”“这部片告诉我们”这类结尾句。
{opening_coverage_rule}

{length_strategy}{guard_block}"""

    def build_selected_metrics_instruction(self):
        return f"""【软件内部统计块】
- 完整正文写完后，必须在最后追加一个软件内部统计块，用于界面直接显示语义指标。
- 统计块只能使用下面格式，不能加解释，不能写进正文语气里：
{METRICS_START}
{{"source_dialogue_ratio": 12.4, "increment_ratio": 37.6, "dialogue_ratio": 12.4, "causal_continuity_score": 86, "originality_score": 88, "retention_score": 84, "reveal_payoff_score": 85}}
{METRICS_END}
- source_dialogue_ratio 统计原文案里真实角色对白行的对白内容占原文案有效内容的比例。
- increment_ratio 只统计正文里的真正语义增量占全文有效内容的比例；剧情复述、动作描述、同义改写、所有角色对白和结尾八步结构都不算增量；正文里不能靠标签标记增量。
- dialogue_ratio 只统计所有真实角色对白行的对白内容占全文有效内容的比例；普通旁白复述对白含义不算对白。
- dialogue_ratio 必须对齐 source_dialogue_ratio；精选不能为了增加增量而减少原片对白占比，也不能额外添加不存在的原片对白来抬高占比。
- 四项质量分均为 0-100：causal_continuity_score 检查相邻剧情拍点是否写清触发、选择和直接后果；originality_score 检查普通解说是否完成叙事角度和句子骨架重构，而非同义词替换；retention_score 检查中段是否持续有新动作、新信息或具体压力；reveal_payoff_score 检查悬念是否在证据出现的位置兑现且没有提前剧透。
- 四项分数必须按当前完整成稿逐项复核后如实填写，不能固定抄示例分数；低于目标时先在同一次回答里定点修正文稿，再输出最终正文和统计块。
- 不要统计字数，不要输出 word_count、chars、tokens；字数由软件本地计算。"""

    def get_selected_text_chars(self, text):
        if hasattr(self, "count_wash_text_chars"):
            return self.count_wash_text_chars(text)
        return len(re.sub(r"\s+", "", str(text or "")))

    def get_selected_length_target_range(self, context=None, fallback_text=""):
        try:
            source_chars = int((context or {}).get("selected_full_source_chars") or 0)
        except (TypeError, ValueError):
            source_chars = 0
        if source_chars <= 0:
            source_chars = self.get_selected_text_chars(fallback_text)
        if source_chars <= 0:
            return 0, 0, 0
        target_low, target_high = get_context_length_range(source_chars, context)
        return source_chars, target_low, target_high

    def get_selected_execution_budget_factor(self, context=None):
        model = (context or {}).get("selected_model") or ""
        if hasattr(self, "is_selected_gemini_pro_model") and self.is_selected_gemini_pro_model(model):
            return 0.36
        return 0.82

    def build_selected_model_grid_contract(self, context=None):
        model = (context or {}).get("selected_model") or ""
        if not (hasattr(self, "is_selected_gemini_pro_model") and self.is_selected_gemini_pro_model(model)):
            return ""
        source_chars, target_low, target_high = self.get_selected_length_target_range(context)
        target_text = f"{target_low}-{target_high}" if target_low and target_high else "只比原稿多 5%-6%"
        return f"""【Gemini 原生通道首轮硬栅格】
- 这是 Gemini 首轮正式成稿，不允许写成长稿后等待二次修复；你必须第一次就把成稿压在 {target_text} 字。
- 输出前在内部用中文字符粗算总字数：如果超过 {target_high or '目标上限'} 字，先删长增量、重复情绪、背景解释和套话转场，再输出；不要把超长稿交出来。
- 上方动态节点是写作格子，不是扩写提纲；节点预算是上限，不是建议扩写量；每个节点只写一段自然口播，普通节点 1 句，关键冲突节点最多 2-3 句。
- 低预算节点只保留“发生了什么 + 为什么影响下一步”，禁止补背景课、禁止补第二段增量、禁止展开人物内心长分析。
- 每个节点最多 1 条隐性语义增量；精选增量靠高频短插，不靠长段分析，单条控制在 25-55 字；略讲节点不写增量；对白前后必须先接普通解说，不要连续堆分析句。
- 全文禁止连续两句都是分析判断；如果连续两个增量都想写，必须合并成一句短判断，或者把第二条改成普通解说承接句。
- 为了守住 {target_text} 字，允许合并同一动作链里的重复表达，但不允许漏掉前因后果、人物关系、关键反转和结局。
- 最终输出只能是正文和软件内部统计块，不要输出节点编号、预算、栅格、检查过程。"""

    def selected_node_boundary_score(self, line):
        text = str(line or "").strip()
        if not text:
            return 3
        score = 0
        if re.search(r"(直到|谁知|没想到|可偏偏|不料|转眼|后来|另一边|与此同时|就在这时|结果|最终|这时|随后)", text):
            score += 3
        if re.search(r"(监狱|警局|医院|法庭|办公室|车上|家里|夜里|楼下|天台|码头|牢房)", text):
            score += 2
        if re.match(r"^\[[^\]\r\n]{1,18}\]", text):
            score += 2
        if re.search(r"(杀|抓|逃|打|审|威胁|举报|卧底|交易|证据|反转|背叛|死亡|释放|判刑|调查)", text):
            score += 2
        return score

    def classify_selected_node(self, text, index, total):
        clean = str(text or "")
        chars = self.get_selected_text_chars(clean)
        high_markers = (
            "没想到", "谁知", "不料", "可偏偏", "直到", "威胁", "举报", "卧底",
            "证据", "交易", "背叛", "反转", "杀", "抓", "逃", "审", "判刑", "死亡",
        )
        dialogue_count = sum(1 for line in clean.splitlines() if re.match(r"^\s*\[[^\]\r\n]{1,18}\]", line.strip()))
        score = sum(1 for marker in high_markers if marker in clean)
        if dialogue_count:
            score += 1
        if chars >= 260:
            score += 1
        if index <= 1 or index >= max(total - 1, 1):
            score += 1
        if score >= 3:
            return "精讲"
        if score <= 0 and chars < 180:
            return "略讲"
        return "中讲"

    def get_selected_node_increment_hint(self, text, node_type):
        clean = str(text or "")
        if node_type == "略讲":
            return "禁止，保留预算给剧情推进"
        if any(word in clean for word in ("为什么", "动机", "选择", "背叛", "威胁", "举报")):
            return "允许 45-90 字，写动机/选择代价"
        if any(word in clean for word in ("证据", "调查", "卧底", "交易", "反转")):
            return "允许 45-90 字，写局势风险/伏笔"
        if any(word in clean for word in ("监狱", "牢房", "审讯", "打", "逃")):
            return "允许 45-90 字，写压迫感/镜头节奏"
        if node_type == "精讲":
            return "允许 45-80 字，写当前剧情下一层原因"
        return "可选 45-70 字，必须贴当前剧情"

    def split_selected_budget_nodes(self, source_text, max_nodes=42):
        lines = [line.strip() for line in str(source_text or "").splitlines() if line.strip()]
        nodes = []
        current = []
        current_chars = 0
        for index, line in enumerate(lines):
            line_chars = max(self.get_selected_text_chars(line), 1)
            score = self.selected_node_boundary_score(line)
            should_break = current and (
                current_chars >= 190
                or score >= 4
                or (len(current) >= 3 and current_chars >= 110)
            )
            if should_break:
                nodes.append("\n".join(current))
                current = []
                current_chars = 0
            current.append(line)
            current_chars += line_chars
        if current:
            nodes.append("\n".join(current))
        if len(nodes) > max_nodes:
            merged = []
            total = len(nodes)
            start = 0
            for group_index in range(max_nodes):
                end = round((group_index + 1) * total / max_nodes)
                if end <= start:
                    end = start + 1
                group = nodes[start:end]
                if group:
                    merged.append("\n".join(group))
                start = end
            if start < total and merged:
                merged[-1] = "\n".join([merged[-1], *nodes[start:]])
            nodes = merged
        return nodes[:max_nodes]

    def build_selected_dynamic_node_budget_pack(self, source_text, context=None):
        source_chars, target_low, target_high = self.get_selected_length_target_range(context, source_text)
        if source_chars <= 0:
            return ""
        model = (context or {}).get("selected_model") or ""
        max_nodes = 25 if hasattr(self, "is_selected_gemini_pro_model") and self.is_selected_gemini_pro_model(model) else 42
        nodes = self.split_selected_budget_nodes(source_text, max_nodes=max_nodes)
        if not nodes:
            return ""
        ending_budget = (
            430
            if bool((context or {}).get("supplement_ending"))
            and not bool((context or {}).get("independent_movie_ending"))
            else 0
        )
        budget_factor = self.get_selected_execution_budget_factor(context)
        execution_target = max(math.floor(target_low * budget_factor), 1)
        if budget_factor >= 0.9:
            execution_target = max(execution_target, target_low)
        body_target = max(execution_target - ending_budget, 1)
        node_chars = [max(self.get_selected_text_chars(node), 1) for node in nodes]
        total_node_chars = max(sum(node_chars), 1)
        raw_budgets = [max(80, round(body_target * chars / total_node_chars)) for chars in node_chars]
        diff = body_target - sum(raw_budgets)
        if raw_budgets:
            raw_budgets[-1] = max(80, raw_budgets[-1] + diff)
        if budget_factor >= 0.9:
            budget_guidance = (
                "执行预算是每个节点的写作边界，不是建议写满。"
                "每个节点必须保留原稿剧情动作、人物反应和因果衔接，不能为了控字数压缩剧情拍点。"
                "超过目标上限后，优先合并重复情绪、长增量和低价值转场，只压缩增量和套话，不压缩剧情复述。"
            )
        else:
            budget_guidance = (
                "执行预算是当前模型的上限栅格，不是扩写建议。"
                "每个节点的增量必须占用该节点预算，不能额外加字；每个节点只写一个剧情推进点，禁止拆成多行短句拖长。"
                "精讲节点只补足前因后果；略讲节点只保留必要动作和转场。"
            )
        lines = [
            "【动态节点预算任务包】",
            "这是本次精选文案的执行地图。你必须按节点顺序写，但不要输出节点编号、预算、类型这些过程信息。",
            f"全文真实目标：{target_low}-{target_high} 字；执行预算约 {execution_target} 字；正文节点预算合计约 {sum(raw_budgets)} 字；结尾预算约 {ending_budget} 字；模型预算系数 {budget_factor:.3f}。",
            budget_guidance,
        ]
        if ending_budget:
            lines.append("结尾只在全文最后写，不能提前出现，也不能挤占正文节点预算。")
        for index, node in enumerate(nodes, start=1):
            node_type = self.classify_selected_node(node, index, len(nodes))
            budget = raw_budgets[index - 1]
            inc_hint = self.get_selected_node_increment_hint(node, node_type)
            compact = re.sub(r"\s+", " ", node).strip()
            if len(compact) > 180:
                compact = compact[:180].rstrip() + "..."
            lines.append(f"{index}. 类型：{node_type}；预算：约 {budget} 字；增量：{inc_hint}；原稿节点：{compact}")
        return "\n".join(lines)

    def build_selected_semantic_increment_contract(self):
        return """【语义增量硬规则】
- 增量占比按语义判断，不按标签数量机械判断；精选最终目标必须稳定在 35%-40%，最低不得低于 35%。
- 增量只由大模型按语义识别和统计，成稿正文里禁止出现 [增量]、[逻辑分析增量]、[人物心理增量]、加粗符号或任何“增量类型”标签。
- 剧情复述不算增量：角色做了什么、事件怎么推进、场景怎么切换、同义改写后的情节复述，都不算。
- 人物对白不算增量：任何 [角色名]台词 行、原片对白、对白含义复述，都不能计入增量。
- 结尾不算正文增量：故事结局交代、影评感悟、观后感、金句、豆瓣评分、现实升华、祝福和互动引导只算结尾结构，不能拿来凑正文语义增量。
- 真正增量只能是剧情复述之外的信息：人物心理、动机因果、关系变化、局势风险、潜台词、镜头/构图/表演/音乐、主题判断、现实映射、类型规律、选择代价。
- 增量必须伪装成正常解说里的判断句或因果句，直接贴着当前画面说人话；不要写成知识卡、影评段、论文句或“这体现了人性的复杂”这种空话。
- 每条增量必须从上一句普通解说里抓一个具体锚点，例如人物动作、表情、场景物件、关系变化、台词后的反应，再给出一句短判断。
- 生成正文前必须在内部先判断原稿已有语义增量是“不足 / 达标 / 偏高”；这个判断只在内部使用，不能输出。
- 如果原稿增量偏高，最终成稿要减少、合并或压缩原有增量到 35%-40%，不能继续新增增量；剧情复述和关键拍点不能被牺牲。
- 压缩、合并或删除原有增量时，不能让上下文断掉：必须用一句普通剧情叙述、人物反应、因果承接或 8 字以内转场词补上连接，让上一句能自然接到下一句剧情。
- 被压掉的增量位置不能直接空过去；如果前后两段剧情原本靠这段增量连接，必须改成“发生了什么 / 人物怎么反应 / 于是转到哪里”的普通解说句。
- 如果原稿增量已经达标，只做洗稿迁移和表达优化，不主动新增知识卡。
- 如果原稿增量不足，只在安全区补缺口，不能把全文写长。
- 生成前必须在内部先判断哪些剧情节点适合精讲、哪些略讲、哪些节点适合插入语义增量；不要输出这个计划。
- 输出前必须在内部按“非剧情信息 / 全文有效内容”估算一次语义增量占比；如果低于 35% 或高于 40%，先自行改正文稿，再输出最终稿。
- 如果原稿已经有增量，必须优先改写、迁移和优化已有增量；不足时只补缺口，偏高时压缩空泛增量，禁止在原稿已有增量基础上盲目叠加。
- 增量不能作为额外段落无限追加；如果原稿增量不足，只在安全区补缺口；如果原稿增量偏高，只压缩或合并原有增量，不允许压缩剧情复述来凑比例。
- 增量必须自然穿插在解说之后，不能紧贴对白前后，不能集中堆在开头、结尾或某一段。
- 每条增量必须锚定上一句普通解说里的当前剧情事实，只能解释当前场景、当前人物、当前选择或当前风险；不能跨到上一场戏或下一场戏。
- 出现“另一边、与此同时、转眼、随后、镜头一转、到了”这类场景切换后，后面的增量只能分析新场景，不能再说上一场的台词或人物处境。
- 如果增量里出现“这句话、这几句、这段对白、这番话”，它前面必须先有一句普通解说明确概括这段对白的含义；不能把这类增量放在场景切换句之后。
- 禁止连续两句都是分析判断；如果两个增量点相邻，合并成一句短判断，或者把第二条写成普通解说承接句。"""

    def build_selected_storybeat_contract(self):
        return f"""【剧情拍点锁定规则】
- 本次必须按原稿行序推进：不是把全文重组为剧情摘要，也不是先总结后补对白；一个动作变化、情绪变化、人物决定、场景切换、信息揭露或连续对白块，都算一个剧情拍点。
- 写作前必须在内部把原稿拆成剧情拍点；输出时必须按原稿顺序覆盖每个拍点，不要输出拍点清单、编号或分析过程。
- 自然口播一句一行必须保留：一行是一句能直接配音的完整自然句，可以比原文行数多或少，但不能把多个重要拍点压成一句，也不能把普通拍点扩成一大段。
- 普通拍点只写当前一两行的“发生了什么 + 这一步为什么推到下一步”；关键冲突拍点最多两到三句；对白块保持角色格式，不改成旁白解释，也不能先旁白复述对白再重复输出对白。
- 同一动作链里的碎短句可以合并成一句自然口播，但前因、后果、人物反应和关键转折不能丢。
- 相似度只作为成稿后的重复风险信号；不要为了降低风险值新增拍点、扩写背景、绕写情绪或把一句话说成三句话。
- 如果字数、相似度和增量发生冲突，优先级是：剧情拍点完整 > 当前目标字数区间 > 增量贴合度 > 相似度风险值；不要为了追求极低相似度牺牲剧情或硬凑字数。"""

    def build_selected_full_prompt(self, source_text, original_opening, context):
        original_note = original_opening or "无"
        opening_min, opening_target, opening_max = resolve_opening_length_range(context, source_text)
        feedback_instruction = self.build_data_feedback_instruction(mode="selected")
        increment_strategy = self.get_selected_increment_strategy_text(context)
        increment_budget = self.build_selected_increment_budget_text(source_text, context, mode="generation")
        presenter_profile = context.get("presenter_profile") or context.get("presenter_name") or ""
        rating_instruction = self.format_movie_rating_context_for_prompt((context or {}).get("rating_context"))
        coverage_contract = self.build_selected_full_coverage_contract(source_text, original_opening, context)
        metrics_instruction = self.build_selected_metrics_instruction()
        semantic_increment_contract = self.build_selected_semantic_increment_contract()
        storybeat_contract = self.build_selected_storybeat_contract()
        node_budget_pack = self.build_selected_dynamic_node_budget_pack(source_text, context)
        model_grid_contract = self.build_selected_model_grid_contract(context)
        originality_contract = build_originality_reconstruction_contract()
        account_stage_instruction = (
            self.build_account_stage_writing_instruction()
            if hasattr(self, "build_account_stage_writing_instruction")
            else ""
        )
        supplement_opening = bool((context or {}).get("supplement_opening"))
        supplement_ending = bool((context or {}).get("supplement_ending"))
        tv_ending = bool((context or {}).get("tv_ending"))
        locked_opening = str((context or {}).get("locked_opening_text") or "").strip()
        locked_story_intro = str((context or {}).get("locked_story_intro_text") or "").strip()
        independent_movie_ending = bool((context or {}).get("independent_movie_ending"))
        if locked_opening:
            locked_intro_note = (
                f"\n软件还会在锁定开头后固定拼接这句起讲承接语：{locked_story_intro}\n"
                "当前正文禁止重复这句或另写一条起讲承接语，第一句直接进入原稿第一场具体剧情。"
                if locked_story_intro
                else ""
            )
            opening_hook_instruction = f"""【独立开头已生成并锁定】
下面这段开头已经由软件单独生成、验收并锁定，当前正文阶段禁止重写、改写、复述或再次输出它：
{locked_opening}

当前任务只生成开头之后的剧情正文：第一句从起讲承接语或正文第一场戏开始，不要再写“前一秒/下一秒”“问题来了”“大家好，我是”“接下来让我们深度分析”。{locked_intro_note}"""
        elif supplement_opening:
            opening_hook_instruction = self.build_selected_opening_hook_instruction(
                source_text,
                original_opening,
                (context or {}).get("opening_style") or "",
            )
        else:
            opening_hook_instruction = ""
        if locked_opening:
            opening_goal_rule = """8. 已勾选补开头，但开头已由独立子任务生成并锁定：本次只写剧情正文，不许重写开头、不许另起一个开头、不许重复固定桥。
9. 正文第一句必须自然承接已锁定开头，进入原稿第一场正文；如果软件已提供固定起讲承接语，正文不得重复承接语，不要把正文写成新的开场白。"""
            opening_source_instruction = """开头处理说明：
独立开头会由软件拼接到正文前面。当前只输出正文主体和软件内部统计块，不要重复锁定开头。"""
        elif supplement_opening:
            opening_goal_rule = f"""8. 已勾选补开头：本次仍然一次性生成完整精选成稿，但开头必须先在内部通读全篇后反推，不允许只看原稿前三百字硬写。
9. 已勾选补开头：本次开头约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字；第一句或前两句必须提出具体问题并制造悬念，问题必须贴住人物选择、剧情冲突或结局反差，不能空泛。
10. 已勾选补开头：开头可以提炼全篇主题方向，但不能提前说透答案，不能提前剧透结局，不能写成影评摘要或 AI 总结。
11. 已勾选补开头：开头不能先打招呼或先报片名；署名与片名需要出现时，在后半段自然带出一次并接回正文第一场戏，禁止强制套固定自我介绍句。"""
            opening_source_instruction = f"""原声对白开头：
{original_note}

如果上面“原声对白开头”不是“无”，完整成稿必须原样放在最前面，后文不要重复它。
如果有原声对白开头，对白后必须紧接与本次整篇目标相称的精选解说承接段；承接段要建立具体问题或压力，并自然带出署名、片名后进入剧情正文，不套固定句式。
如果是“无”，请直接生成约 {opening_target} 字、控制在 {opening_min}-{opening_max} 字的解说开头；不要写“原声开头”字样，开头前禁止出现任何角色对白行，不能自动抽对白或把正文对白挪到开头。"""
        else:
            opening_hook_instruction = "【开头处理规则】用户未勾选“补开头”：不要新增、重构、抽取、挪动或风格化开头；不要套开头钩子；不要把正文对白挪到最前面；只按原稿现有开头结构原位洗稿。"
            opening_goal_rule = """8. 未勾选补开头：不要补写开头、不要选择开头风格、不要添加开头钩子，只把原稿开头按原位置洗稿。
9. 未勾选补开头：如果原稿开头本来是解说就洗解说，如果本来是对白就按原位置保留对白格式，不能为了“开头效果”搬动内容。"""
            opening_source_instruction = """开头处理说明：
用户未勾选“补开头”，本次不单独处理原声对白开头，不新增起讲承接语，不把正文对白抽到最前面；原稿开头是什么结构，就在原位置洗成什么结构。"""
        bridge_instruction = self.build_selected_story_bridge_instruction(source_text)
        if independent_movie_ending:
            ending_instruction = ""
            ending_goal_rule = "12. 已勾选补结尾，但电影专用结尾会在正文完成后由独立子任务生成：本次只写到原稿最后剧情结局，禁止写固定电影结尾。"
            ending_rule_block = (
                "【独立电影结尾规则】当前阶段不要执行结尾结构清单，不要写“故事到这里就结束了”、豆瓣评分、祝福、二选一互动或固定收尾；"
                "软件会在正文验收后单独生成并追加电影专用结尾。"
            )
        elif tv_ending:
            ending_instruction = ""
            ending_goal_rule = "12. 已勾选电视剧专用结尾：本次正文必须写到原稿最后剧情状态，但禁止提前写电视剧总结、情绪升华、固定收尾或下一集钩子。"
            ending_rule_block = (
                "【独立电视剧结尾规则】当前阶段不要执行电影结尾结构清单；"
                "软件会在正文验收后根据当前完整成稿单独生成剧情总结与情绪升华结尾。"
            )
        elif supplement_ending:
            ending_instruction = self.get_selected_pre_contract_ending_steps_text()
            ending_goal_rule = "12. 已勾选补结尾：结尾必须按后面的结尾规则完成，不是通用长文结尾；必须有祝福、二选一互动问题和固定收尾，但它只负责全文最后一段，不能挤占或替代正文剧情。"
            ending_rule_block = f"""内部结尾结构清单（只约束全文最后 380-460 字，不约束正文前中段）：
{ending_instruction}"""
        else:
            ending_goal_rule = "12. 未勾选补结尾：不要新增、重构或套固定结尾；不要添加豆瓣评分、祝福、二选一互动问题或固定收尾，只按原稿结尾原位洗稿。"
            ending_rule_block = "【结尾处理规则】用户未勾选“补结尾”：不要执行结尾八步结构，不要额外补结尾，不要添加固定收尾，只按原稿已有结尾正常洗稿。"
        return f"""请把下面这份普通影视解说文案，一次性重构成“精选作品（签约前）”完整成稿。

核心目标：
1. 这是一篇基于原稿逐行顺序升级的精选文案：必须按原稿从上到下推进，不是剧情摘要、不是先总结后补对白、不是审查报告。
2. 保留剧情顺序、人物关系和关键情节，一直覆盖到原稿最后结局；每一行或小拍点都要在相同位置附近有对应表达，不能把后面的剧情或对白提前搬到前面。
3. 相似度只作为成稿后的重复风险检查，不是写作目标；不要围绕百分比绕写、扩写或添加无关表达。完成事实重构后，非对白相似度应自然低于 {self.get_selected_similarity_limit():.0f}% 风险线。
4. 字数以【字数与剧情完整性硬合同】里的动态目标为准；用户未设置时才执行原稿增加 5%-6%，用户设置后必须执行自定义目标及完整剧情保底。
5. 增量占比控制在 35%-40%，最低不得低于 35%；剧情复述和人物对白都不算增量；增量要短、碎、轻，贴住当前剧情事实写原因、风险、动机、潜台词、关系变化、局势反差或选择代价；如果原稿增量低，先把空泛剧情复述改成因果解释，再少量新增，不要靠长篇扩写。
5.1 增量必须包含在当前动态目标字数内，不能额外扩写；如果原稿已有增量偏高，应减少、合并或压缩增量，把它降到标准区间，剧情复述和关键拍点不能被牺牲。
5.2 每次减少或合并增量后，必须补一条普通解说承接句或自然转场，保证故事前后接得住；不能出现上一句还在分析，下一句突然跳到新场景的断裂感。
5.3 每条增量必须只解释紧挨着的当前剧情事实；如果前一句已经切到新人物或新场景，增量必须跟新人物新场景有关，不能回头解释上一段对白。
6. 先在内部统计原文案真实角色对白占比；精选成稿的真实角色对白占比必须与原文案一致，不能因为精选增量减少对白，也不能为了凑比例新增原片没有的对白。
7. 首稿就要有人味：像真人影视解说博主边讲边判断，有口播停顿、情绪反应和个人态度，但不要油腻、不要堆口头禅、不要套模板。
8. 所有人物对白统一写成方括号角色名后直接接台词内容，例如：[监狱长]如果你还有尊严的话；不要输出“台词/对白”两个字，不要加冒号，不要写成“角色名：台词”；增量不要紧贴对白。
{opening_goal_rule}
10. 除 [角色名] 原声对白行外，正文数字尽量写成中文口播数字。
11. 增量必须隐性融入正文，成稿里不要输出 [增量]、增量类型标签或加粗符号；大模型必须在软件内部统计块里按语义上报 increment_ratio；增量不能贴着角色对白行。
{ending_goal_rule}
13. 只输出完整成稿和软件内部统计块，不要输出标题、解释、写作过程、分区标题或质检报告。
14. 生成时先在内部规划完整剧情顺序，再一次性输出全文；自检只用于修正文稿，不能把全文压缩成摘要，不能只输出开头、结尾或观点总结。
15. 不要把“自检、达标、相似度、增量占比、质检”等过程词写进成稿；最终只给用户能直接口播的文案。
16. 排版必须按自然口播语义一句一行：一行是一句完整自然句，不能把一句话拆成几个短词组，也不能用顿号堆叠快节奏并列句。
17. 禁止三连标签句，例如“讲A、讲B、讲C”“有A、有B、有C”“不是A、不是B、而是C”；并列信息必须改成自然完整口语句。

{storybeat_contract}

{coverage_contract}

{semantic_increment_contract}

{metrics_instruction}

{node_budget_pack}

{model_grid_contract}

{originality_contract}

{account_stage_instruction}

【非对白降重硬规则】
- 角色对白行和真实原声开头可以按要求保留；除此之外，所有普通解说句都必须换句子骨架、换切入角度、换连接方式。
- 不是机械替换同义词：先把原文每一行拆成“当前剧情事实”，再用龟龟口播重新讲出来，但行序、信息出现位置和对白位置不能乱。
- 原文里的判断句、转场句、情绪句、增量句不能整句沿用；尤其不要连续保留原文的主谓宾顺序。
- 相同剧情可以保留，但表达必须像重新讲了一遍：主语、因果顺序、停顿位置和口语反应都要重新组织。
- 如果某段为了完整度不得不贴近原文事实，优先改写普通解说，不要动原片对白。

{opening_hook_instruction}

{bridge_instruction}

本次增量处理策略：
{increment_strategy}

本次增量执行预算：
{increment_budget}

{ending_rule_block}

{opening_source_instruction}

片名 / 作品名：{context["movie_name"]}
个人 IP / 口吻参考：{presenter_profile}

{self.get_ai_script_compliance_rule()}

{feedback_instruction}

{rating_instruction}

需要升级的普通解说正文（如果上方有原声对白，这里就是对白之后的完整剧情主体，必须一直洗到片尾结局）：
{source_text}"""
