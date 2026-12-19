# -*- coding: utf-8 -*-
"""Generation strategy isolated to the video-recognition copywriting flow.

This layer does not rewrite, trim, or repair model output. It only shapes the
single model request for the video-recognition component so it no longer shares
delivery heuristics with selected/wash copywriting flows.
"""

from __future__ import annotations

import hashlib
import json
import re


VIDEO_RECOGNITION_SCRIPT_TASK_KIND = "video_recognition_script_generation"


class VideoRecognitionGenerationStrategyMixin:
    def get_video_recognition_script_task_kind(self):
        return VIDEO_RECOGNITION_SCRIPT_TASK_KIND

    def is_video_recognition_script_dialogue_opening_requested(self, user_text=""):
        text = re.sub(r"\s+", "", str(user_text or ""))
        if not text:
            return False
        opening_terms = r"(开头|开场|第一行|开篇|开局|前面|片头)"
        dialogue_terms = r"(对白|台词|原声|原片|角色说|爆款对白|高光对白|热门对白)"
        return bool(
            re.search(opening_terms + r".{0,36}" + dialogue_terms, text)
            or re.search(dialogue_terms + r".{0,36}" + opening_terms, text)
        )

    def get_video_recognition_script_count_profile(self, user_text="", target_info=None):
        try:
            profile = self.get_video_copywriting_generation_count_profile(user_text, target_info)
        except Exception:
            profile = {}
        return profile if isinstance(profile, dict) else {}

    def get_video_recognition_script_dynamic_plan(self, user_text="", target_info=None):
        profile = self.get_video_recognition_script_count_profile(user_text, target_info)
        try:
            plan = self.build_video_copywriting_dynamic_budget_plan(
                profile,
                user_text=user_text,
                target_count=target_info,
            )
        except Exception:
            plan = {}
        return plan if isinstance(plan, dict) else {}

    def get_video_recognition_script_dialogue_budget(self, user_text="", target_info=None):
        profile = self.get_video_recognition_script_count_profile(user_text, target_info)
        if not profile.get("dialogue_ratio"):
            return {}
        plan = self.get_video_recognition_script_dynamic_plan(user_text, target_info)
        try:
            budget = self.build_video_copywriting_dialogue_budget_values(plan, profile)
        except Exception:
            budget = {}
        return budget if isinstance(budget, dict) else {}

    def build_video_recognition_script_story_budget_lines(
        self,
        target_min=0,
        target_max=0,
        target_value=0,
        family="generic",
        count_sensitive=False,
    ):
        try:
            target_min = int(target_min or 0)
            target_max = int(target_max or 0)
            target_value = int(target_value or 0)
        except Exception:
            target_min = target_max = target_value = 0
        if target_value <= 0 and target_min and target_max:
            target_value = int((target_min + target_max) / 2)
        if target_value <= 0:
            target_value = target_max or target_min or 0
        if target_value <= 0:
            return []

        if target_max and target_max <= 4500:
            layout = [
                ("开头对白与悬念引入", 0.12, 0.16),
                ("建置主线与人物关系", 0.20, 0.24),
                ("矛盾升级与关键选择", 0.25, 0.29),
                ("高潮反转与结局推进", 0.22, 0.26),
                ("真实结局与用户指定收尾", 0.13, 0.17),
            ]
            line_hint = "短稿必须少铺垫、多推进；每个低信息过场最多一句，不能吃掉结局篇幅。"
        else:
            layout = [
                ("开头对白与悬念引入", 0.08, 0.12),
                ("建置主线与人物关系", 0.18, 0.24),
                ("矛盾升级与关键选择", 0.24, 0.30),
                ("高潮反转与结局推进", 0.24, 0.30),
                ("真实结局与用户指定收尾", 0.12, 0.18),
            ]
            line_hint = "长稿可以展开关键戏，但每一段都要服务剧情推进，不能把镜头清单和分析腔当正文扩写。"

        pieces = []
        for label, low_ratio, high_ratio in layout:
            low = max(1, int(target_value * low_ratio))
            high = max(low, int(target_value * high_ratio))
            pieces.append(f"{label}约 {low}-{high} 字")
        if family == "gpt" and count_sensitive:
            model_hint = "GPT 本轮必须按扣除项后的有效字数施工，不能看到页面篇幅已经很长就提前收尾；先达到有效字数下限，再按可见字数上限收束。"
        elif family == "gpt":
            model_hint = "GPT 容易超长，写到每一段高位时必须立刻进入下一段，不要补总结句撑场。"
        elif family == "gemini":
            model_hint = "Gemini 容易在思考里绕远，正文只保留可直接配画面的叙事句，不输出推理过程。"
        else:
            model_hint = "模型必须按用户字数完成一篇完整稿，不允许把结尾压成一句摘要。"
        return [
            "动态篇幅账本：" + "；".join(pieces) + "。",
            line_hint,
            model_hint,
            "写到结尾前必须在脑内核对一次：正文是否已经达到用户下限、是否还没超过用户上限、是否已经交代真实结局；核对过程不要输出。",
            "如果篇幅紧张，压缩旁枝、重复动作、空泛评价和低信息转场；不得压缩真实结局、主线因果、用户指定开头/结尾和真实对白约束。",
        ]

    def build_video_recognition_script_short_line_budget_line(self, target_min=0, target_max=0, family="generic"):
        try:
            target_min = int(target_min or 0)
            target_max = int(target_max or 0)
        except Exception:
            target_min = target_max = 0
        if target_max <= 0 or target_max > 4500:
            return ""
        if family == "gpt":
            line_min = max(30, int(target_min / 68) if target_min else 30)
            line_max = max(line_min + 4, int(target_max / 60))
            line_max = min(line_max, 44)
            return (
                f"GPT短稿行数账本：本轮建议 {line_min}-{line_max} 个有效自然行，"
                "旁白单行平均 42-58 字，超过 65 字就拆短或删掉空泛分析；写满行数后只能交代结局，不再扩写观点。"
            )
        if family == "gemini":
            line_min = max(44, int(target_min / 50) if target_min else 44)
            line_max = max(line_min + 5, int(target_max / 46))
            line_max = min(line_max, 58)
            return (
                f"Gemini短稿行数账本：本轮至少写到 {line_min} 个有效自然行，再进入固定收尾；"
                f"整体控制在 {line_min}-{line_max} 行，低于下限时继续补主线动作和因果，不要提前写余味；"
                "自然行不是碎句拆行，旁白行平均 36-56 字，少于 18 字的短行只能用于强转折。"
            )
        line_min = max(36, int(target_min / 62) if target_min else 36)
        line_max = min(58, max(line_min + 5, int(target_max / 52)))
        return f"短稿行数账本：本轮建议 {line_min}-{line_max} 个有效自然行，靠剧情推进补足，不靠空泛分析补足。"

    def get_video_recognition_script_model_text(self, model_candidates=None):
        candidates = list(model_candidates or [])
        if not candidates:
            return ""
        candidate = candidates[0]
        try:
            runtime_model, _provider_key = self.parse_video_copywriting_model_candidate(candidate)
            return str(runtime_model or candidate or "").strip().lower()
        except Exception:
            return str(candidate or "").strip().lower()

    def get_video_recognition_script_model_family(self, model_candidates=None):
        model_text = self.get_video_recognition_script_model_text(model_candidates)
        if "gemini" in model_text:
            return "gemini"
        if "gpt" in model_text or "openai" in model_text:
            return "gpt"
        if "claude" in model_text:
            return "claude"
        return "generic"

    def get_video_recognition_script_generation_temperature(
        self,
        model_candidates=None,
        user_text="",
        target_info=None,
    ):
        family = self.get_video_recognition_script_model_family(model_candidates)
        profile = self.get_video_recognition_script_count_profile(user_text, target_info)
        count_sensitive = bool(
            profile.get("exclude_dialogue_from_count")
            or profile.get("exclude_punctuation_from_count")
            or profile.get("exclude_increment_labels_from_count")
            or profile.get("sentence_per_line")
        )
        if family == "gemini":
            return 0.18 if count_sensitive else 0.20
        if family == "gpt":
            return 0.12 if count_sensitive else 0.14
        if family == "claude":
            return 0.22 if count_sensitive else 0.24
        return 0.24 if count_sensitive else 0.26

    def get_video_recognition_script_generation_sampling_options(
        self,
        messages=None,
        model_candidates=None,
        user_text="",
        target_info=None,
    ):
        family = self.get_video_recognition_script_model_family(model_candidates)
        model_text = self.get_video_recognition_script_model_text(model_candidates)
        options = {}
        if family == "gemini":
            options["top_p"] = 0.72
            fingerprints = []
            for message in messages or []:
                if not isinstance(message, dict):
                    continue
                content = str(message.get("content") or "")
                fingerprints.append(
                    {
                        "role": str(message.get("role") or ""),
                        "chars": len(content),
                        "sha256": hashlib.sha256(content.encode("utf-8", errors="ignore")).hexdigest(),
                    }
                )
            seed_source = json.dumps(
                {
                    "route": VIDEO_RECOGNITION_SCRIPT_TASK_KIND,
                    "model": model_text,
                    "user": str(user_text or ""),
                    "target": target_info if isinstance(target_info, dict) else {},
                    "messages": fingerprints,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            seed = int(hashlib.sha256(seed_source.encode("utf-8", errors="ignore")).hexdigest()[:12], 16)
            options["seed"] = max(1, seed % 2147483647)
        elif family == "gpt":
            options["top_p"] = 0.74
        elif family == "claude":
            options["top_p"] = 0.86
        else:
            options["top_p"] = 0.9
        return options

    def get_video_recognition_script_generation_max_tokens(
        self,
        base_max_tokens,
        model_candidates=None,
        user_text="",
        target_info=None,
    ):
        try:
            base = int(base_max_tokens or 0)
        except Exception:
            base = 0
        if base <= 0:
            base = 16000
        info = target_info if isinstance(target_info, dict) else {}
        try:
            target_max = int(info.get("max", 0) or info.get("target", 0) or 0)
        except Exception:
            target_max = 0
        try:
            target_min = int(info.get("min", 0) or 0)
        except Exception:
            target_min = 0
        family = self.get_video_recognition_script_model_family(model_candidates)
        count_profile = self.get_video_recognition_script_count_profile(user_text, target_info)
        count_sensitive = bool(
            count_profile.get("exclude_dialogue_from_count")
            or count_profile.get("exclude_punctuation_from_count")
            or count_profile.get("exclude_increment_labels_from_count")
            or count_profile.get("sentence_per_line")
        )
        if target_max <= 0:
            return base
        if family == "gemini":
            # Give Gemini only a small amount of headroom. A large token budget
            # makes this route over-expand instead of merely avoiding shortfall.
            return max(base, min(36000, int(target_max * 1.08) + 260))
        if family == "gpt" and target_max <= 4500:
            # GPT-style models tend to over-expand short commercial scripts.
            # This is an API budget, not local text trimming; the prompt still
            # requires the model to finish the story before stopping.
            floor = 900 if target_max <= 1800 else 1450
            cap = max(floor, int(target_max * 0.58) + 80)
            if target_min:
                cap = max(cap, int(target_min * 0.72))
            return max(floor, min(base, cap))
        if family == "gpt":
            if count_sensitive:
                return base
            return min(base, max(3600, int(target_max * 1.08) + 650))
        return base

    def build_video_recognition_script_model_calibration_prompt(
        self,
        model_candidates=None,
        user_text="",
        target_info=None,
    ):
        info = target_info if isinstance(target_info, dict) else {}
        try:
            target_min = int(info.get("min", 0) or 0)
            target_max = int(info.get("max", 0) or info.get("target", 0) or 0)
            target_value = int(info.get("target", 0) or 0)
        except Exception:
            target_min = target_max = target_value = 0
        if target_value <= 0 and target_min and target_max:
            target_value = int((target_min + target_max) / 2)
        family = self.get_video_recognition_script_model_family(model_candidates)
        model_text = self.get_video_recognition_script_model_text(model_candidates)

        lines = [
            "【视频识别文案生成专用模型画像】",
            "本段只服务视频识别组件的单次整稿生成，不适用于精选作品、爆款洗稿或其他入口。",
            "本地只提供证据、预算、统计和验收；正文长短、节奏、对白使用和结尾完成度由你在本次回答里一次性完成。",
            "不要输出本段标题、画像说明、预算表、自检过程或后台规则名，最终只输出文案正文。",
        ]
        if target_min and target_max:
            target_text = f"{target_min}-{target_max}"
            short_target = target_max <= 4500
            first_line_dialogue = self.is_video_recognition_script_dialogue_opening_requested(user_text)
            count_profile = self.get_video_recognition_script_count_profile(user_text, target_info)
            count_sensitive = bool(
                count_profile.get("exclude_dialogue_from_count")
                or count_profile.get("exclude_punctuation_from_count")
                or count_profile.get("exclude_increment_labels_from_count")
                or count_profile.get("sentence_per_line")
            )
            dialogue_budget = self.get_video_recognition_script_dialogue_budget(user_text, target_info)
            try:
                display_min, display_target, display_max = self.get_video_copywriting_prompt_display_budget(
                    count_profile,
                    target_min=target_min,
                    target_value=target_value,
                    target_max=target_max,
                )
            except Exception:
                display_min = display_target = display_max = 0
            if family == "gemini":
                internal_goal = min(target_max - 35, max(target_min + 180, int(target_value * 1.06)))
                lower_guard = min(target_max, max(target_min + 80, int(target_value * 0.98)))
                lines.append(
                    f"当前模型按历史表现容易偏短。用户验收口径是 {target_text} 字，"
                    f"你内部按约 {internal_goal} 字规划，正文低于约 {lower_guard} 字时不要进入固定结尾，超过 {target_max} 字就是交付失败。"
                )
                lines.append(
                    "接近上限时只能交代真实结局和用户指定结尾，禁止继续扩写分析腔、镜头清单、人物心理长段或重复动作。"
                )
            elif family == "gpt" and count_sensitive:
                visible_goal = int(display_target or display_min or target_value or target_min)
                visible_low = int(display_min or visible_goal)
                visible_high = int(display_max or max(visible_goal, target_max))
                lines.append(
                    f"本轮用户验收的 {target_text} 字会扣除对白、标点、增量标签或排版项，不能按页面可见字符提前收尾。"
                    f"你必须先写满 {target_text} 个有效正文字符；按当前扣除项换算，页面可见成稿应落在约 {visible_low}-{visible_high} 字，内部优先按约 {visible_goal} 个可见字施工。"
                )
                lines.append(
                    f"页面可见正文低于约 {visible_low} 字时禁止进入固定收尾；接近 {visible_high} 字时只压缩重复动作和空泛评价，"
                    "不能压缩真实结局、主线因果、可靠对白和用户指定结尾。"
                )
                lines.append(
                    "有效字数与可见字数必须同时核对：对白和标签可以增加页面长度，但不能拿来冒充用户要求的有效正文容量。"
                )
            elif family == "gpt":
                internal_goal = max(target_min, min(target_max - 360, int(target_value * 0.86)))
                early_close = max(target_min - 80, min(target_max - 420, int(target_value * 0.84)))
                hard_close = max(target_min, min(target_max - 260, int(target_value * 0.90)))
                lines.append(
                    f"当前模型按历史表现容易偏长。用户验收口径是 {target_text} 字，"
                    f"你内部按约 {internal_goal} 字规划；写到约 {early_close} 字开始收束，超过约 {hard_close} 字只允许交代结局和用户指定结尾。"
                )
                lines.append(
                    "不要为了显得深度而扩写分析腔、排比句、清单式镜头语言或重复人物心理；增量和观点必须短小贴当前剧情。"
                )
                lines.append(
                    "GPT短稿刹车：每个剧情节点只保留人物选择、直接后果和下一场压力；低信息过场一句带过，禁止靠多写过场、总结句或分析句把稿子撑到目标上限之外。"
                )
            else:
                internal_goal = target_value or int((target_min + target_max) / 2)
                lines.append(
                    f"用户验收口径是 {target_text} 字，你内部按约 {internal_goal} 字规划，"
                    "先保证故事写到真实结局，再在范围内收束表达。"
                )
            lines.extend(
                self.build_video_recognition_script_story_budget_lines(
                    target_min=target_min,
                    target_max=target_max,
                    target_value=target_value,
                    family=family,
                    count_sensitive=count_sensitive,
                )
            )
            if count_sensitive:
                lines.append(
                    "动态篇幅账本里的各幕字数按用户的有效正文口径分配；真实对白、标点、增量标签和换行造成的可见增量另算，不能挤占各幕有效剧情容量。"
                )
            if short_target:
                if not count_profile.get("sentence_per_line"):
                    lines.append(
                        "排版覆盖：用户没有明确要求每句话一行时，不要把一句完整旁白拆成多行；每行应是可直接配音的完整语义句组。"
                    )
                short_line_budget = self.build_video_recognition_script_short_line_budget_line(
                    target_min=target_min,
                    target_max=target_max,
                    family=family,
                )
                if short_line_budget:
                    lines.append(short_line_budget)
                lines.append(
                    "短稿容量账本：同一事件不要连续写三句以上动作清单；每个增量块只写一到两句，约 35-75 字，写完立刻回到剧情。"
                )
                lines.append(
                    "增量标签写法：如果用户要求保留增量标签，标签必须和增量正文写在同一行，例如[逻辑分析增量]这里写一句短分析；不要单独输出只有标签的一行。"
                )
                lines.append(
                    "对白容量账本：如果用户要求 10%-15% 对白，占比到达区间后停止新增对白；剩余真实台词只能转成旁白复述，不能继续按[角色名]台词堆行数。"
                )
            if dialogue_budget:
                lines.append(
                    f"对白硬预算：用户本次对白比例解析为约 {float(dialogue_budget.get('low', 0) or 0):g}%-"
                    f"{float(dialogue_budget.get('high', 0) or 0):g}，按本稿字数只能写约 "
                    f"{int(dialogue_budget.get('min_chars', 0) or 0)}-{int(dialogue_budget.get('max_chars', 0) or 0)} 字真实台词，"
                    f"贴近 {int(dialogue_budget.get('target_chars', 0) or 0)} 字，最多不得超过 {int(dialogue_budget.get('max_chars', 0) or 0)} 字。达到上限后禁止再输出新的[角色名]台词，"
                    "剩余对白证据只能变成普通旁白转述；不得把解说旁白、动作描写或不同场次残句伪装成角色台词。"
                )
                lines.append(
                    "对白白名单：最终稿里每一行[角色名]台词，都必须能在“可引用同场对白候选”里找到逐字或高度一致的原句；"
                    "只出现在完整识别资料、ASR、剧情轨道或模型记忆里的疑似台词，一律只能旁白转述，不能包装成[角色名]台词。"
                )
                lines.append(
                    "对白场景锁：同一组对白只能放回它原本对应的剧情节点；开头已使用的对白组，后文不得再次搬到高潮或结尾当作新对峙。"
                    "如果当前剧情节点没有同场可引用对白，就用旁白写动作、选择和后果。"
                )
            lines.append(
                "终局事实锁：影片后段直接导致最终对决的死亡、重伤、倒地、尸体、痛哭、家人遇害、孩子死亡等关键伤亡事实不能省略，"
                "也不能被改写成离开、离婚、失望、情绪崩溃这类弱结果；证据里有终局伤亡，就按真实因果写到结局。"
            )
            if not count_sensitive:
                lines.append(
                    "字数口径：用户没有明确说对白、标点或增量标签不计入时，页面可见正文就是本次验收口径；不要为了所谓扣除项额外放大篇幅。"
                )
            if first_line_dialogue:
                lines.append(
                    "开头硬格式：用户要求对白/原片/原声开头时，最终正文第一行必须是[角色名]真实台词；任何旁白钩子、解说判断或主题句都必须放在真实对白之后。"
                )
                lines.append(
                    "旧默认覆盖：前面若出现“开头不要寒暄、优先用剧情入口衔接”之类默认风格，只在用户没有要求对白/原片/原声开头时生效；本次不得用旁白开头替代真实对白开头。"
                )
        else:
            lines.append("用户没有明确可靠字数时，不继承旧任务长度模板，按用户本次提示词的容量需求自然完成整稿。")

        if re.search(r"gpt|gemini|claude|openai", model_text):
            lines.append(f"当前识别到的生成模型：{model_text}。模型画像只用于控制本次输出稳定性，不改变用户提示词需求。")
        return "\n".join(lines).strip()

    def apply_video_recognition_script_generation_strategy(
        self,
        messages,
        model_candidates=None,
        user_text="",
        target_info=None,
    ):
        result = []
        for message in messages or []:
            if not isinstance(message, dict):
                continue
            next_message = dict(message)
            content = str(next_message.get("content") or "")
            if content:
                content = content.replace(
                    "开头不要寒暄、不要自我介绍，优先用一句剧情入口衔接把观众带进故事，再进入具体动作。",
                    "开头方式完全以用户本次提示词为准；用户要求对白、原片或原声开头时，第一行直接使用可靠的[角色名]真实台词，再进入剧情动作。",
                )
                content = re.sub(
                    r"平均篇幅约\s*\d+\s*字；平均单行约\s*[\d.]+\s*字。",
                    "学习库篇幅统计只说明样稿来源，不作为本次字数参考；本次字数只按用户当前提示词执行。",
                    content,
                )
                content = content.replace(
                    "写视频识别文案时，优先学习 AI 学习卡总结出的",
                    "写视频识别文案时，仅参考 AI 学习卡总结出的",
                )
                next_message["content"] = content
            result.append(next_message)
        calibration = self.build_video_recognition_script_model_calibration_prompt(
            model_candidates=model_candidates,
            user_text=user_text,
            target_info=target_info,
        )
        if calibration:
            result.append({"role": "system", "content": calibration})
        return result
