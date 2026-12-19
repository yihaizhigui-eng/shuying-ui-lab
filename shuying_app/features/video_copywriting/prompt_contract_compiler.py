# -*- coding: utf-8 -*-
"""Prompt-as-code contract compiler for one-pass video copywriting."""

from __future__ import annotations

import re


class VideoCopywritingPromptContractCompilerMixin:
    def _video_copywriting_prompt_contract_line(self, text, limit=180):
        value = re.sub(r"\s+", " ", str(text or "")).strip()
        if limit and len(value) > limit:
            value = value[:limit].rstrip() + "..."
        return value

    def _video_copywriting_prompt_contract_evidence_notes(self, writing_evidence_reference=""):
        text = str(writing_evidence_reference or "")
        if not text.strip():
            return []
        keywords = (
            "确认角色",
            "角色名统一规则",
            "ASR校准",
            "ASR/对白校准",
            "识别状态",
            "完整识别状态",
            "完整识别结果",
            "证据完整度",
        )
        notes = []
        seen = set()
        for raw_line in re.split(r"[\r\n]+", text):
            line = self._video_copywriting_prompt_contract_line(raw_line, 220)
            if not line or not any(keyword in line for keyword in keywords):
                continue
            key = re.sub(r"\s+", "", line)
            if key in seen:
                continue
            seen.add(key)
            notes.append(line)
            if len(notes) >= 5:
                break
        return notes

    def _video_copywriting_prompt_contract_dialogue_stats(self, chat_context=None, dialogue_block_prompt=""):
        context = chat_context if isinstance(chat_context, dict) else {}
        evidence = context.get("dialogue_evidence")
        if not isinstance(evidence, list):
            evidence = []
        line_count = 0
        char_count = 0
        stable_speakers = set()
        for item in evidence:
            if not isinstance(item, dict):
                continue
            dialogue = str(item.get("dialogue") or "").strip()
            if not dialogue:
                continue
            speaker = str(item.get("speaker") or "").strip()
            line_count += 1
            char_count += len(re.sub(r"\s+", "", dialogue))
            if speaker and speaker != "未确认":
                stable_speakers.add(speaker)

        prompt_text = str(dialogue_block_prompt or "")
        pool_chars = 0
        event_count = 0
        pool_match = re.search(r"可引用台词池约\s*(\d+)\s*字", prompt_text)
        if pool_match:
            pool_chars = int(pool_match.group(1))
        event_match = re.search(r"下方有\s*(\d+)\s*个", prompt_text)
        if event_match:
            event_count = int(event_match.group(1))
        if event_count <= 0:
            event_count = len(re.findall(r"(?m)^D\d+\.", prompt_text))
        return {
            "line_count": line_count,
            "char_count": char_count,
            "stable_speaker_count": len(stable_speakers),
            "pool_chars": pool_chars or char_count,
            "event_count": event_count,
        }

    def _video_copywriting_prompt_contract_budget(self, profile, plan):
        try:
            return self.build_video_copywriting_dialogue_budget_values(plan, profile)
        except Exception:
            return {}

    def _video_copywriting_prompt_contract_display_budget(self, profile, target_min, target_value, target_max):
        try:
            return self.get_video_copywriting_prompt_display_budget(
                profile,
                target_min=target_min,
                target_value=target_value,
                target_max=target_max,
            )
        except Exception:
            return 0, 0, 0

    def build_video_copywriting_prompt_code_contract(
        self,
        profile,
        plan=None,
        user_text="",
        chat_context=None,
        writing_evidence_reference="",
        dialogue_block_prompt="",
        increment_placement_block="",
        target_count=None,
    ):
        profile = profile if isinstance(profile, dict) else {}
        plan = plan if isinstance(plan, dict) else {}
        target_info = profile.get("target_info") if isinstance(profile.get("target_info"), dict) else {}
        if isinstance(target_count, dict):
            target_info = {**target_info, **target_count}

        target_min = int(plan.get("min", 0) or target_info.get("min", 0) or 0)
        target_max = int(plan.get("max", 0) or target_info.get("max", 0) or plan.get("target", 0) or 0)
        target_value = int(plan.get("target", 0) or target_info.get("target", 0) or target_max or target_min or 0)
        display_min, display_target, display_max = self._video_copywriting_prompt_contract_display_budget(
            profile,
            target_min,
            target_value,
            target_max,
        )
        dialogue_stats = self._video_copywriting_prompt_contract_dialogue_stats(
            chat_context,
            dialogue_block_prompt=dialogue_block_prompt,
        )
        dialogue_budget = self._video_copywriting_prompt_contract_budget(profile, plan)
        evidence_notes = self._video_copywriting_prompt_contract_evidence_notes(writing_evidence_reference)

        lines = [
            "【模型需求解析合约 v3】",
            "本段只供模型内部开写前执行，最终正文禁止输出本段、预算表、检查过程或后台规则名。",
            "用户本次原始提示词是唯一创作需求来源；本地 profile、预算、学习库、Skill 和风格记忆只把用户明示要求翻译得更可执行，不能替用户新增要求，也不能覆盖当前电影事实。",
            "完整识别资料只作事实证据；正文、节奏、口吻、增量和结尾都由模型按用户提示词一次规划，本地不会再补剧情、补对白、补增量或补字数。",
        ]

        if target_min and target_max:
            target_text = f"{target_min}-{target_max}"
            target_goal = target_value or int((target_min + target_max) / 2)
            has_count_exclusions = bool(
                profile.get("exclude_dialogue_from_count")
                or profile.get("exclude_punctuation_from_count")
                or profile.get("exclude_increment_labels_from_count")
                or profile.get("sentence_per_line")
            )
            if has_count_exclusions and display_target and display_target > target_goal:
                lines.append(
                    f"字数交付硬闸：最终正文必须落在用户口径 {target_text} 字内，低于 {target_min} 字和超过 {target_max} 字都算失败；"
                    f"本轮用户声明了对白、标点、标签或排版扣除项，模型内部必须先按约 {display_target} 个页面可见字符施工，"
                    f"不能把用户口径 {target_goal} 字误当成页面可见长度而提前收尾。刚过下限不能停，接近上限只能压缩低信息动作、重复描写和空泛评价，不能压真实终局、主线因果和用户结尾。"
                )
            else:
                lines.append(
                    f"字数交付硬闸：最终正文必须落在用户口径 {target_text} 字内，低于 {target_min} 字和超过 {target_max} 字都算失败；"
                    f"模型内部先按约 {target_goal} 字施工，刚过下限不能收尾，接近上限只能压缩低信息动作、重复描写和空泛评价，不能压真实终局、主线因果和用户结尾。"
                )
            if target_max <= 3600 and not (
                profile.get("exclude_dialogue_from_count")
                or profile.get("exclude_punctuation_from_count")
                or profile.get("exclude_increment_labels_from_count")
                or profile.get("sentence_per_line")
            ):
                lower_guard = min(target_max, max(target_min + 120, int(target_goal * 0.94)))
                upper_guard = max(target_min, min(target_max - 80, int(target_goal * 1.06)))
                lines.append(
                    f"短稿有效字数硬闸：本轮验收按有效正文字符，不靠标点、空格、换行或短碎句凑字；"
                    f"低于约 {lower_guard} 个有效正文字符不要进入最终收尾，超过约 {upper_guard} 个有效正文字符必须立刻收束低信息旁白并写真实结局。"
                )
            if (
                display_min
                and display_max
                and display_max > target_max
                and (
                    profile.get("exclude_dialogue_from_count")
                    or profile.get("exclude_punctuation_from_count")
                    or profile.get("exclude_increment_labels_from_count")
                    or profile.get("sentence_per_line")
                )
            ):
                lines.append(
                    f"可见长度辅助线：如果用户声明了扣除项，页面可见正文通常要先写到约 {display_target or display_min} 字附近，"
                    f"低于约 {display_min} 可见字不要进入最终收尾；可见长度只是施工提示，最终仍按用户口径 {target_text} 字验收。"
                )
        elif target_value:
            lines.append(
                f"字数交付硬闸：用户本轮目标约 {target_value} 字，模型内部先规划完整主线和真实结局，再围绕目标容量收束；不能只写开头或第一幕。"
            )
        else:
            lines.append("字数交付口径：用户没有给可靠字数时，长度以用户原始提示词为准，不继承旧任务长短模板。")

        pool_chars = int(dialogue_stats.get("pool_chars") or 0)
        pool_lines = int(dialogue_stats.get("line_count") or 0)
        pool_speakers = int(dialogue_stats.get("stable_speaker_count") or 0)
        pool_events = int(dialogue_stats.get("event_count") or 0)
        lines.append(
            f"可靠对白证据池：约 {pool_chars} 字、{pool_lines} 行、{pool_events} 个同场事件、{pool_speakers} 个稳定说话人；这是候选池，不是逐条搬运清单。"
        )
        if dialogue_budget:
            min_chars = int(dialogue_budget.get("min_chars", 0) or 0)
            max_chars = int(dialogue_budget.get("max_chars", 0) or 0)
            target_chars = int(dialogue_budget.get("target_chars", 0) or min_chars or 0)
            group_min = int(dialogue_budget.get("group_min", 0) or 0)
            group_max = int(dialogue_budget.get("group_max", 0) or group_min or 0)
            line_min = int(dialogue_budget.get("line_min", 0) or 0)
            line_max = int(dialogue_budget.get("line_max", 0) or line_min or 0)
            lines.append(
                f"对白预算硬闸：用户对白比例换算为真实[角色名]台词正文约 {min_chars}-{max_chars} 字，优先贴近 {target_chars} 字；"
                f"开写前从候选池选约 {group_min or 1}-{group_max or 3} 组同场连续对白，整体约 {line_min or 1}-{line_max or 8} 行，但最终以台词正文数字为主控。"
            )
            if pool_chars and min_chars and pool_chars < min_chars:
                lines.append(
                    "对白池不足处理：可靠对白池少于用户预算时，只能用足真实可靠对白并用旁白转述不足部分；禁止编台词、合并跨场台词、改写台词或把解说旁白标成角色对白。"
                )
            else:
                lines.append(
                    "对白使用方法：开头高光对白也计入总量；同一句台词全篇只出现一次；接近对白目标后，其余对白证据只作剧情理解或旁白转述，不能为了行数冲过上限；超过台词正文上限就是客户比例执行失败。"
                )
        elif profile.get("dialogue_requested"):
            lines.append("对白口径：用户要求原声/台词但没有给比例时，只自然选用可靠同场真实台词；不确定说话人或语义断裂时改成旁白转述。")
        else:
            lines.append("对白口径：用户未要求对白时，不设默认对白比例；候选对白只作理解剧情的证据。")

        if profile.get("increment_ratio"):
            inc_min = int(plan.get("increment_prompt_min_chars", 0) or plan.get("increment_min_chars", 0) or 0)
            inc_max = int(plan.get("increment_prompt_max_chars", 0) or plan.get("increment_max_chars", 0) or 0)
            inc_target = int(plan.get("increment_prompt_target_chars", 0) or ((inc_min + inc_max) // 2 if inc_min and inc_max else 0))
            block_min = int(plan.get("increment_prompt_block_min", 0) or 0)
            block_max = int(plan.get("increment_prompt_block_max", 0) or block_min or 0)
            lines.append(
                f"语义增量预算：用户增量比例解析为 {profile.get('increment_ratio')}，有效增量正文约 {inc_min}-{inc_max} 字，优先贴近 {inc_target} 字，约 {block_min or 1}-{block_max or 1} 处。"
            )
            lines.append(
                "增量统计按语义，不按标签：凡是剧情复述以外的原因解释、动机判断、人物心理、伏笔解读、镜头含义、主题判断、现实启发和结尾影评，都计入增量预算；纯剧情复述即使带标签也不算有效增量；没有标签的分析腔同样会消耗增量预算。"
            )
            if profile.get("increment_labels_required"):
                lines.append(
                    "用户要求保留增量标签时，标签必须保留在对应剧情位置的行首；同一处增量只打一个标签，标签后写一到两句有效解释，下一行回普通剧情。"
                )
                lines.append(
                    "增量标签白名单：只允许使用[逻辑分析增量]、[动机分析增量]、[伏笔解读增量]、[镜头语言增量]、[电影剧情以外的信息增量]、[个人拆解分析人物心里增量]；"
                    "禁止自造[主题升华增量]、[关系增量]、[局势增量]、[情绪增量]等标签。"
                )
                lines.append(
                    "标签启用时的增量边界：所有剧情复述以外的解释、判断、影评和现实启发都必须放进带增量标签的行里；"
                    "非标签普通剧情行只能写画面、行动、后果和承接，不能再写隐藏分析。"
                )
            else:
                lines.append("用户未要求增量标签时，增量只写成自然口播，不要为了统计强加方括号标签。")
            lines.append(
                "增量和主线的冲突处理：接近增量目标后停止新增分析腔；普通剧情行只讲画面锚点、动作结果、人物选择、因果承接和下一场压力，不能继续偷占增量预算；普通剧情里不要写“本质上、其实、真正、说明、意味着、问题在于、说到底”这类分析句式。"
            )
        elif profile.get("increment_requested"):
            lines.append("增量口径：用户要求增量但未给比例时，只在真正需要解释当前剧情的位置短写，不默认扩成长分析段。")
        else:
            lines.append("增量口径：用户未要求增量时，不设默认增量比例。")

        if profile.get("original_dialogue_opening") or profile.get("highlight_dialogue_opening"):
            lines.append(
                "开头硬闸：用户要求原片/热门对白开头时，正文第一个可见字符必须是“[”，第一行必须来自同一个 D 编号同场真实[角色名]台词；不能先写旁白、标题或规则说明。"
            )
        if profile.get("ending_eight_steps") or profile.get("fixed_ending") or profile.get("complete_plot") or profile.get("strict_story_order"):
            lines.append(
                "结尾硬闸：先按影片真实时间线写到真实终局，再执行用户指定结尾或固定收尾；固定收尾后立即停止，禁止再回头补背景。"
            )
            lines.append(
                "结局事实硬闸：证据若明确写出某角色死亡、被捕、入狱、逃脱、获救或生还，终局必须点名该角色并写出具体状态；禁止用“付出代价”“没能全身而退”“没有赢回什么”等模糊句替代。"
            )

        if evidence_notes:
            lines.append("证据状态提示：" + "；".join(evidence_notes[:5]) + "。")
        if increment_placement_block:
            lines.append("增量落点参考只是一张证据地图，只帮助模型把用户要求的增量放到对应剧情节点，不代表用户一定要求新增标签或本地补增量。")

        lines.extend(
            [
                "写作算法：开写前在模型内部先建立完整主线、真实终局、用户结尾路径和容量账本，再把对白、增量、口吻、排版嵌入对应剧情节点。",
                "学习库写法：每场只取一两个可剪画面锚点或同场对白，然后写人物处境、选择、直接后果、关系压力和下一场麻烦；不要把完整识别资料逐条改成拉片清单。",
                "素材不足边界：证据不足时不编事实、不编台词、不编评分热评；改用旁白转述、模糊指控或跳过。",
                "停笔条件：只有主线写到真实结局、用户明示结尾完成、字数进入目标区间、对白和增量没有越界，才允许停止输出。",
            ]
        )
        return "\n".join(line for line in lines if str(line or "").strip())
