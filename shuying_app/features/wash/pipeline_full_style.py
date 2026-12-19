# -*- coding: utf-8 -*-
"""Selected-style full draft pipeline for post-contract wash scripts."""

from __future__ import annotations

import difflib
import re
import math
import tkinter as tk

from shuying_app.agent_runtime.contracts import AgentComponent
from shuying_app.agent_runtime.prompting import build_agent_quality_protocol_block, build_agent_task_contract_block
from shuying_app.features.ai_metrics import (
    METRICS_END,
    METRICS_START,
    split_script_metrics_block,
    strip_incomplete_script_metrics_block,
)
from shuying_app.features.opening_strategy_memory import build_opening_strategy_instruction
from shuying_app.features.script_workspace.ending_contract import count_ending_chars, get_ending_contract
from shuying_app.features.script_workspace.opening_contract import (
    build_fallback_story_intro,
    clean_story_intro_text,
    compose_opening_body,
    resolve_opening_length_range,
)
from shuying_app.features.script_workspace.length_target import (
    build_length_strategy_contract,
    build_originality_reconstruction_contract,
    get_context_length_range,
)
from shuying_app.features.video_copywriting.project_continuity import (
    build_project_continuity_ledger,
    format_project_continuity_ledger,
)
from shuying_app.services.ai_models import is_gemini_pro_model, normalize_ai_model_alias
from shuying_app.services.output_length_control import build_output_length_contract

_deps = {}
AI_SETTINGS_PATH = None
WASH_SIMILARITY_LIMIT = 0.45
WASH_SIMILARITY_REPAIR_TARGET = 0.40
AITransientError = RuntimeError

WASH_INCREMENT_TARGET_MIN = 20.0
WASH_INCREMENT_TARGET_MAX = 22.0
WASH_INCREMENT_TARGET = 21.0
WASH_DIALOGUE_RATIO_TOLERANCE = 1.2


def configure_wash_pipeline_full_style_dependencies(**deps):
    global AI_SETTINGS_PATH, WASH_SIMILARITY_LIMIT, WASH_SIMILARITY_REPAIR_TARGET, AITransientError
    _deps.update(deps)
    AI_SETTINGS_PATH = deps.get("AI_SETTINGS_PATH", AI_SETTINGS_PATH)
    WASH_SIMILARITY_LIMIT = deps.get("WASH_SIMILARITY_LIMIT", WASH_SIMILARITY_LIMIT)
    WASH_SIMILARITY_REPAIR_TARGET = deps.get("WASH_SIMILARITY_REPAIR_TARGET", WASH_SIMILARITY_REPAIR_TARGET)
    AITransientError = deps.get("AITransientError", AITransientError)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"wash full-style dependency not configured: {name}")
    return value


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def is_retryable_ai_error(*args, **kwargs):
    return _dep("is_retryable_ai_error")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


class WashPipelineFullStyleMixin:
    def build_wash_project_continuity_block(self, source_text, context=None):
        active_context = context if isinstance(context, dict) else {}
        try:
            source_chars, target_low, target_high = self.get_wash_full_length_target_range(
                active_context,
                source_text,
            )
        except Exception:
            source_chars = len(re.sub(r"\s+", "", str(source_text or "")))
            target_low = int(active_context.get("word_min") or source_chars or 0)
            target_high = int(active_context.get("word_max") or target_low or 0)
        try:
            target_chars = int(
                active_context.get("target_chars")
                or round((int(target_low or 0) + int(target_high or 0)) / 2)
                or source_chars
                or 0
            )
        except (TypeError, ValueError):
            target_chars = int(source_chars or 0)
        ledger = build_project_continuity_ledger(
            source_text,
            {
                "target": target_chars,
                "min": int(target_low or 0),
                "max": int(target_high or 0),
            },
        )
        active_context["project_continuity_ledger"] = ledger
        return format_project_continuity_ledger(ledger)

    def get_wash_full_similarity_limit(self):
        try:
            limit = float(WASH_SIMILARITY_LIMIT)
        except (TypeError, ValueError):
            return 45.0
        return limit * 100 if limit <= 1 else limit

    def get_wash_full_similarity_healthy_range_text(self):
        return "30%-40%"

    def get_wash_full_dialogue_ratio_tolerance(self, context=None):
        try:
            tolerance = float((context or {}).get("dialogue_ratio_tolerance", WASH_DIALOGUE_RATIO_TOLERANCE))
        except (TypeError, ValueError):
            tolerance = WASH_DIALOGUE_RATIO_TOLERANCE
        return max(0.2, min(tolerance, 1.5))

    def normalize_wash_full_dialogue_format(self, text):
        blocked_roles = {
            "要求",
            "注意",
            "提示",
            "备注",
            "剧情",
            "开头",
            "结尾",
            "标题",
            "主题",
            "文案",
            "片名",
            "作品名",
            "个人IP",
            "个人 IP",
            "增量",
            "格式",
            "规则",
        }
        normalized_lines = []
        for line in self.normalize_dialogue_marker_format(text).splitlines():
            literal_dialogue = re.match(
                r"^(\s*)\[([^\]\r\n]{1,24})\]\s*(?:台词|对白)\s*[：:]\s*(\S.*)$",
                line,
            )
            if literal_dialogue:
                indent, role, content = literal_dialogue.groups()
                role = self.strip_dialogue_marker_word(role)
                if not role or role in blocked_roles:
                    normalized_lines.append(line)
                    continue
                normalized_lines.append(f"{indent}[{role}]{content.lstrip()}")
                continue
            if re.match(r"^\s*\[[^\]]+\]\S", line):
                normalized_lines.append(line)
                continue
            match = re.match(r"^(\s*)([\u4e00-\u9fffA-Za-z0-9·•《》（）()]{1,18})\s*[：:]\s*(\S.*)$", line)
            if not match:
                normalized_lines.append(line)
                continue
            indent, role, content = match.groups()
            role = self.strip_dialogue_marker_word(role)
            if not role or role in blocked_roles:
                normalized_lines.append(line)
                continue
            normalized_lines.append(f"{indent}[{role}]{content.lstrip()}")
        return "\n".join(normalized_lines).strip()

    def extract_wash_full_source_dialogue_roles(self, source_text):
        roles = []
        blocked_prefixes = ("增量", "系统", "备注", "旁白", "解说")
        for raw_line in str(source_text or "").splitlines():
            line = raw_line.strip()
            match = re.match(r"^\[([^\]\r\n]{1,24})\]\s*\S", line)
            if not match:
                continue
            role = self.strip_dialogue_marker_word(match.group(1)) if hasattr(self, "strip_dialogue_marker_word") else match.group(1).strip()
            if not role or any(role.startswith(prefix) for prefix in blocked_prefixes):
                continue
            if role not in roles:
                roles.append(role)
        return roles

    def normalize_wash_full_pseudo_dialogue_markers(self, text, source_text):
        source_roles = set(self.extract_wash_full_source_dialogue_roles(source_text))
        if not source_roles:
            return str(text or "").strip()
        blocked_prefixes = ("增量", "系统", "备注", "旁白", "解说")
        normalized_lines = []
        for raw_line in str(text or "").splitlines():
            line = str(raw_line or "").strip()
            match = re.match(r"^\[([^\]\r\n]{1,32})\]\s*(\S.*)$", line)
            if not match:
                normalized_lines.append(line)
                continue
            role, body = match.groups()
            role = self.strip_dialogue_marker_word(role) if hasattr(self, "strip_dialogue_marker_word") else role.strip()
            if role in source_roles or any(role.startswith(prefix) for prefix in blocked_prefixes):
                normalized_lines.append(line)
                continue
            normalized_lines.append(f"{role}，{body.lstrip()}")
        return "\n".join(normalized_lines).strip()

    def get_wash_full_max_tokens(self, stage, source_text, context=None):
        chars = len(str(source_text or ""))
        if stage in ("full", "similarity_repair", "length_repair", "line_structure_repair"):
            try:
                source_chars = int((context or {}).get("wash_full_source_chars") or 0)
            except (TypeError, ValueError):
                source_chars = 0
            if source_chars > 0:
                _target_low, target_high = get_context_length_range(source_chars, context)
                model = (context or {}).get("wash_selected_model") or (context or {}).get("selected_model") or ""
                if self.is_wash_gemini_pro_model(model):
                    return self.get_wash_full_gemini_output_token_budget(target_high)
                buffer = 700 if stage == "similarity_repair" else 450
                return min(max(int(target_high * 0.92) + buffer, 3600), 18000)
            return min(max(int(chars * 1.35) + 900, 4200), 16000)
        if stage == "ending_repair":
            return 1800
        return 5200

    def get_wash_full_gemini_output_token_budget(self, target_high):
        try:
            target = max(int(target_high or 0), 1)
        except (TypeError, ValueError):
            target = 1
        # Gemini Chinese long-form output runs many Chinese chars per token. Keep
        # this proportional to the current manuscript target instead of a fixed
        # cap, so short and long customer drafts scale naturally.
        return max(700, int(target * 0.30) + max(40, int(target * 0.008)))

    def get_wash_full_ending_steps_text(self):
        contract = get_ending_contract("wash", "movie")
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

    def wash_full_is_dialogue_opening_line(self, line):
        text = str(line or "").strip()
        if not text:
            return False
        if re.match(r"^\[(?:增量|旁白|解说|作者|博主|主播|龟龟|六叔)\]", text):
            return False
        return bool(re.match(r"^\[[^\]\r\n]{1,16}\]\s*\S+", text))

    def wash_full_is_opening_label_line(self, line):
        text = str(line or "").strip()
        return bool(re.match(r"^【?(?:原声|对白|台词|电影原声|原片台词|开头原声).{0,8}】?$", text))

    def get_wash_full_original_opening_spoken_text(self, text):
        pieces = []
        for raw_line in str(text or "").splitlines():
            line = raw_line.strip()
            if not line or self.wash_full_is_opening_label_line(line):
                continue
            line = re.sub(r"^\[[^\]\r\n]{1,16}\]\s*", "", line)
            line = re.sub(r"[^\w\u4e00-\u9fff]", "", line)
            if line:
                pieces.append(line)
        return "".join(pieces)

    def estimate_wash_full_original_opening_seconds(self, text):
        spoken = self.get_wash_full_original_opening_spoken_text(text)
        if not spoken:
            return 0.0
        return len(spoken) / 4.5

    def split_wash_full_original_opening(self, source_text):
        lines = str(source_text or "").splitlines()
        nonempty_count = sum(1 for line in lines if line.strip())
        if nonempty_count < 8:
            return "", str(source_text or "").strip()

        first_nonempty = next((index for index, line in enumerate(lines) if line.strip()), None)
        if first_nonempty is None:
            return "", str(source_text or "").strip()

        label_indexes = set()
        start_index = first_nonempty
        if self.wash_full_is_opening_label_line(lines[start_index]):
            label_indexes.add(start_index)
            start_index = next((index for index in range(start_index + 1, len(lines)) if lines[index].strip()), None)
            if start_index is None:
                return "", str(source_text or "").strip()

        if not self.wash_full_is_dialogue_opening_line(lines[start_index]):
            return "", str(source_text or "").strip()

        opening = []
        opening_indexes = set(label_indexes)
        dialogue_count = 0
        for index in range(start_index, len(lines)):
            line = lines[index]
            if not line.strip():
                if opening:
                    opening.append(line)
                    opening_indexes.add(index)
                continue
            if not self.wash_full_is_dialogue_opening_line(line):
                break
            candidate = opening + [line]
            candidate_seconds = self.estimate_wash_full_original_opening_seconds("\n".join(candidate))
            current_seconds = self.estimate_wash_full_original_opening_seconds("\n".join(opening))
            if opening and current_seconds >= 10 and candidate_seconds > 30:
                break
            if not opening and candidate_seconds > 30:
                return "", str(source_text or "").strip()
            opening.append(line)
            opening_indexes.add(index)
            dialogue_count += 1
            if self.estimate_wash_full_original_opening_seconds("\n".join(opening)) >= 30:
                break

        opening_seconds = self.estimate_wash_full_original_opening_seconds("\n".join(opening))
        if dialogue_count <= 0 or opening_seconds < 10 or opening_seconds > 30:
            return "", str(source_text or "").strip()

        rest = [line for index, line in enumerate(lines) if index not in opening_indexes]
        opening_text = "\n".join(opening).strip()
        rest_text = "\n".join(rest).strip()
        if not rest_text:
            return "", str(source_text or "").strip()
        return opening_text, rest_text

    def extract_wash_full_opening_anchor(self, source_text, max_lines=8, char_limit=220):
        anchor_lines = []
        metadata_pattern = re.compile(
            r"^\s*(?:电影名|片名|署名|作者|标题|原稿|文案|修改前|修改后|文件名)\s*[:：]",
            re.I,
        )
        for raw_line in str(source_text or "").splitlines():
            line = re.sub(r"\s+", " ", str(raw_line or "")).strip()
            if not line or metadata_pattern.match(line):
                continue
            anchor_lines.append(line)
            joined = "\n".join(anchor_lines)
            chars = self.count_wash_text_chars(joined) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", joined))
            if len(anchor_lines) >= max_lines or chars >= char_limit:
                break
        return "\n".join(anchor_lines).strip()

    def get_wash_full_complete_source_text(self, source_text, context=None):
        source = str(source_text or "").strip()
        original_opening = str((context or {}).get("wash_original_opening") or "").strip()
        if original_opening and source and not source.startswith(original_opening):
            return f"{original_opening}\n\n{source}".strip()
        return source or original_opening

    def build_wash_full_opening_anchor_instruction(self, source_text, original_opening=""):
        anchor = self.extract_wash_full_opening_anchor(original_opening or source_text)
        if not anchor:
            return ""
        return f"""【补开头首场戏锚点 / 第一句落点硬约束】
下面是原稿最前面的首场戏线索。它只限制补开头第一镜、第一句和前两句落在哪里，不替代原稿全文、用户提示词或对标稿结构：
{anchor}

硬要求：
- 先按用户提示词/软件任务单通读原稿全文，判断改写方向、口吻、主题暗线和正文承接；再用上面首场戏锚点决定第一句落点。
- 第一镜必须先写首场戏现场，再把全篇主题作为暗线压在后面；不能从后文主线、历史背景、人物最终选择或结局反差起笔。
- 首场戏没有揭示的后文身份、幕后、死亡反转、历史主线和最终结局，开头第一段都不能提前写；只能在剧情走到对应证据后出现。
- 第一句必须落在上面锚点里的具体人物、动作或现场冲突上；可以制造悬念，但悬念必须来自首场戏本身。
- 字数修复、二次压缩或质检回写时，也不能删除、替换或改写这个首场戏开头；超字数只压缩正文重复增量、套话、背景解释和冗余情绪。"""

    def get_wash_full_opening_lock_prefix(self, text, context=None):
        opening = self.get_wash_full_supplement_opening_block(text, context)
        opening = split_script_metrics_block(str(opening or ""))[0].strip()
        first_sentence = re.match(r"^(.{6,160}?[。！？!?])", opening, re.S)
        if first_sentence:
            opening = first_sentence.group(1)
        clean = re.sub(r"\s+", "", opening)
        clean = re.sub(r"[^\w\u4e00-\u9fff]", "", clean)
        if not clean:
            return ""
        return clean[: min(60, max(16, int(len(clean) * 0.75)))]

    def wash_full_supplement_opening_preserved(self, before_text, after_text, context=None):
        if not bool((context or {}).get("supplement_opening")):
            return True
        before_prefix = self.get_wash_full_opening_lock_prefix(before_text, context)
        if not before_prefix:
            return True
        after_opening, _rest = self.split_wash_full_intro_position(after_text, context)
        after_opening = after_opening or str(after_text or "")
        after_clean = re.sub(r"\s+", "", split_script_metrics_block(str(after_opening or ""))[0])
        after_clean = re.sub(r"[^\w\u4e00-\u9fff]", "", after_clean)
        return after_clean.startswith(before_prefix)

    def get_wash_full_supplement_opening_block(self, text, context=None):
        clean, _metrics = split_script_metrics_block(str(text or "").strip())
        original_opening = str((context or {}).get("wash_original_opening") or "").strip()
        if original_opening and clean.startswith(original_opening):
            clean = clean[len(original_opening):].lstrip()
        if not clean:
            return ""
        blank_split = re.split(r"\n\s*\n+", clean, maxsplit=1)
        first_block = blank_split[0].strip() if blank_split else ""
        if first_block and self.count_wash_text_chars(first_block) >= 30:
            return first_block
        opening, _rest = self.split_wash_full_intro_position(clean, context)
        return (opening or clean).strip()

    def wash_full_opening_has_unanchored_theme_leak(self, text, source_text, context=None):
        if not bool((context or {}).get("supplement_opening")):
            return False
        anchor = self.extract_wash_full_opening_anchor((context or {}).get("wash_original_opening") or source_text)
        if not anchor:
            return False
        opening = self.get_wash_full_supplement_opening_block(text, context)
        opening_head = opening[:360]
        later_theme_terms = (
            "行刺",
            "刺杀",
            "暗杀",
            "炸药",
            "同归于尽",
            "开枪",
            "真凶",
            "幕后黑手",
            "真实身份",
            "最终结局",
            "替身",
            "叛徒",
            "卧底",
        )
        return any(term in opening_head and term not in anchor for term in later_theme_terms)

    def extract_wash_full_anchor_dialogue_block(self, source_text, context=None):
        anchor = self.extract_wash_full_opening_anchor((context or {}).get("wash_original_opening") or source_text)
        lines = []
        for raw_line in str(anchor or "").splitlines():
            line = str(raw_line or "").strip()
            if self.wash_full_is_dialogue_opening_line(line):
                lines.append(line)
        return "\n".join(lines).strip()

    def build_wash_full_anchor_fallback_opening(self, source_text, context=None):
        anchor = self.extract_wash_full_opening_anchor((context or {}).get("wash_original_opening") or source_text)
        lines = [line.strip() for line in str(anchor or "").splitlines() if line.strip()]
        if not lines:
            return ""
        first = re.sub(r"^\[[^\]\r\n]{1,24}\]\s*", "", lines[0]).strip("。！？!?，, ")
        second = re.sub(r"^\[[^\]\r\n]{1,24}\]\s*", "", lines[1]).strip("。！？!?，, ") if len(lines) > 1 else ""
        dialogue_lines = [line for line in lines if self.wash_full_is_dialogue_opening_line(line)]
        roles = []
        for line in dialogue_lines:
            match = re.match(r"^\[([^\]\r\n]{1,24})\]", line)
            if match and match.group(1).strip() not in roles:
                roles.append(match.group(1).strip())
        subject = roles[0] if roles else "眼前这个人"
        setup = first or "这一幕刚开始就不对劲"
        reaction = f"，{second}" if second else ""
        return (
            f"{setup}{reaction}。\n"
            f"{subject}为什么会在这个时候作出反应，答案还得跟着现场继续往下看。\n"
            "眼前的动作只改变了一小步，可人物关系已经承受了新的压力。\n"
            "这场戏先留下问题，后面的正文再按真实时间线给出答案。"
        ).strip()

    def clean_wash_full_opening_repair_result(self, text):
        clean, _metrics = split_script_metrics_block(str(text or "").strip())
        clean = re.sub(r"^(?:新的)?(?:补开头|开头段|开头|修复后开头)[：:]\s*", "", clean.strip())
        output = []
        for raw_line in clean.splitlines():
            line = str(raw_line or "").strip()
            if not line:
                if output and output[-1]:
                    output.append("")
                continue
            if self.wash_full_is_dialogue_opening_line(line):
                break
            if re.match(r"^【[^】]{1,40}】$", line):
                continue
            output.append(line)
        return "\n".join(output).strip()

    def build_wash_full_opening_learning_reference_block(self, source_text, original_opening="", context=None):
        preferred_style = str((context or {}).get("opening_style") or "").strip()
        reference_link = str((context or {}).get("reference_link") or "").strip()
        lines = ["【对标稿 / 学习库开头结构】"]
        lines.append(f"- 用户手动开头风格：{preferred_style or '自动选择'}")
        lines.append(f"- 用户对标链接：{reference_link or '未填写'}")
        if reference_link:
            lines.append("- 如果本地没有解析到对标链接正文，只把这个链接当成用户意图线索，不能编造链接里的具体句子。")
        try:
            references = self.collect_wash_full_learning_opening_references(
                source_text,
                original_opening,
                limit=4,
            )
        except Exception:
            references = []
        if references:
            for item in references:
                opening = re.sub(r"\s+", " ", item.get("opening") or "").strip()
                if len(opening) > 160:
                    opening = opening[:160].rstrip() + "..."
                style = str(item.get("style") or "学习样稿").strip()
                title = str(item.get("title") or "学习样稿").strip()
                lines.append(f"- {title}：{style}；只学习钩子组织、节奏和承接方式，不复用原句：{opening}")
        else:
            lines.append("- 当前未读取到可用样稿正文：仍按学习库通用原则，从画面、人物压力和剧情矛盾切入，不复用任何固定模板句。")
        lines.append("- 使用方式：先学习结构和节奏，再回到当前原稿写；对标稿/学习库不能覆盖原稿事实、用户提示词或首场戏第一句落点。")
        return "\n".join(lines)

    def build_wash_full_scene_locked_opening_repair_prompt(self, source_text, current_text, context=None):
        complete_source = self.get_wash_full_complete_source_text(source_text, context)
        original_opening = str((context or {}).get("wash_original_opening") or "").strip()
        anchor = self.extract_wash_full_opening_anchor(original_opening or complete_source)
        current_opening, current_rest = self.split_wash_full_intro_position(current_text, context)
        presenter_profile = (context or {}).get("presenter_profile") or (context or {}).get("presenter_name") or ""
        movie_name = str((context or {}).get("movie_name") or "这部作品").strip()
        opening_style = str((context or {}).get("opening_style") or "").strip() or "自动选择"
        reference_link = str((context or {}).get("reference_link") or "").strip() or "未填写"
        limiter = getattr(self, "limit_wash_full_reference_text", None)
        source_reference = limiter(complete_source, 6200) if callable(limiter) else str(complete_source or "")[:6200]
        rest_preview = limiter(current_rest, 800) if callable(limiter) else str(current_rest or "")[:800]
        learning_reference = self.build_wash_full_opening_learning_reference_block(
            complete_source,
            original_opening,
            context,
        )
        compliance_rule = self.get_ai_script_compliance_rule() if hasattr(self, "get_ai_script_compliance_rule") else ""
        opening_min, opening_target, opening_max = resolve_opening_length_range(context, complete_source)
        return f"""只重写“爆款洗稿”的补开头段，不要重写全文，不要输出标题、解释、统计块或角色对白行。

错误原因：
当前开头提前写了后文主题，或者把首场戏锚点当成了全部依据，导致第一句没有按“用户提示词 + 原稿全文 + 对标稿结构 + 首场戏落点”来生成。

你的内部执行顺序：
1. 先看【用户/软件提示词约束】和【原稿全文】，确认这篇稿子的真实剧情、改写方向、口吻、人设和主题暗线。
2. 再看【对标稿 / 学习库开头结构】，只学习开头组织方式、节奏、悬念铺法和承接方式。
3. 最后回到【原稿首场戏锚点】，它只限制第一镜、第一句和前两句的落点；不是让你只看锚点写完整开头。
4. 只输出新的补开头段，后面正文不改。

【用户/软件提示词约束】
- 片名 / 作品名：{movie_name}
- 个人 IP / 口吻参考：{presenter_profile or '按当前账号口吻'}
- 补开头风格：{opening_style}
- 用户对标链接：{reference_link}
- 写作要求：用当前爆款洗稿规则处理整篇原稿，用户提示词和软件任务单优先，学习库只提供语言风格和开头结构参考。

{compliance_rule}

【原稿全文】
{source_reference}

{learning_reference}

原稿首场戏锚点：
{anchor}

当前错误开头：
{current_opening}

开头后面的正文预览（只用于衔接，不要改写）：
{rest_preview}

硬性要求：
1. 只输出一个新的补开头段，本次目标约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字；不能写成标题或摘要。
2. 第一句必须从“原稿首场戏锚点”里的现场动作、人物反应或误会冲突起笔；首场戏只限制第一句/第一镜，不限制你阅读原稿全文。
3. 可以吸收原稿全文的主题暗线，但首场戏锚点没有揭示的后文身份、幕后、死亡反转、历史主线和最终结局，新开头里都禁止提前明说。
4. 不准脑补“行刺、刺杀、暗杀、炸药、同归于尽、开枪”等首场戏没有的危险猜测。
5. 可以有悬念和口播反应，但悬念只能来自上方“原稿首场戏锚点”的当前人物、动作和现场冲突；禁止带入任何历史项目的角色或场景。
6. 不能出现 [角色名] 对白行，不能把后面正文搬上来。
7. 语气像影视解说博主口播，别像影评摘要；学习对标稿的结构，不复用对标稿句子。"""

    def call_wash_full_opening_repair_ai(self, api, prompt, selected_model):
        model = self.normalize_wash_model_name(selected_model)
        messages = [
            {
                "role": "system",
                "content": (
                    "你只负责修复影视解说文案的补开头段。"
                    "必须先按用户/软件提示词通读原稿全文，并参考对标稿或学习库的开头结构；"
                    "首场戏锚点只约束第一镜和第一句落点，不替代原稿全文。"
                    "禁止提前写后文主线。"
                    "禁止脑补首场戏没有的行刺、刺杀、暗杀、炸药、同归于尽或开枪。"
                    "只输出新的开头段，不输出解释、标题、统计块或角色对白行。"
                ),
            },
            {"role": "user", "content": prompt},
        ]
        response = AIManager(api).chat(
            messages,
            retries=1,
            retry_delays=(1.5,),
            temperature=0.25,
            max_tokens=900,
            model=model,
            task_kind="wash_full",
        )
        return self.clean_wash_full_opening_repair_result(api.extract_text(response))

    def replace_wash_full_supplement_opening(self, text, new_opening, context=None):
        replacement = str(new_opening or "").strip()
        clean = str(text or "").strip()
        if not replacement or not clean:
            return clean
        original_opening = str((context or {}).get("wash_original_opening") or "").strip()
        if original_opening and clean.startswith(original_opening):
            tail = clean[len(original_opening):].lstrip()
            old_opening, rest = self.split_wash_full_intro_position(tail, context)
            if rest.strip():
                return f"{original_opening.strip()}\n\n{replacement}\n\n{rest.strip()}".strip()
            return f"{original_opening.strip()}\n\n{replacement}".strip()
        _old_opening, rest = self.split_wash_full_intro_position(clean, context)
        if rest.strip():
            return f"{replacement}\n\n{rest.strip()}".strip()
        return replacement

    def restore_wash_full_supplement_opening(self, reference_text, candidate_text, context=None):
        if not bool((context or {}).get("supplement_opening")):
            return str(candidate_text or "").strip()
        locked_opening = self.get_wash_full_supplement_opening_block(reference_text, context)
        candidate = str(candidate_text or "").strip()
        if not locked_opening or not candidate:
            return candidate
        if self.wash_full_supplement_opening_preserved(reference_text, candidate, context):
            return candidate
        return self.replace_wash_full_supplement_opening(candidate, locked_opening, context)

    def ensure_wash_full_anchor_dialogues_after_opening(self, text, source_text, context=None):
        dialogue_block = self.extract_wash_full_anchor_dialogue_block(source_text, context)
        clean = str(text or "").strip()
        if not dialogue_block or not clean:
            return clean
        first_dialogue = dialogue_block.splitlines()[0].strip()
        compact_first = re.sub(r"\s+", "", first_dialogue)
        opening = self.get_wash_full_supplement_opening_block(clean, context)
        rest = ""
        if opening and clean.startswith(opening):
            rest = clean[len(opening):].lstrip()
        else:
            opening, rest = self.split_wash_full_intro_position(clean, context)
        compact_rest = re.sub(r"\s+", "", rest.lstrip())
        if compact_rest.startswith(compact_first):
            return clean
        dialogue_keys = {
            re.sub(r"\s+", "", line.strip())
            for line in dialogue_block.splitlines()
            if line.strip()
        }
        if rest.strip():
            rest = "\n".join(
                raw_line
                for raw_line in rest.splitlines()
                if re.sub(r"\s+", "", str(raw_line or "").strip()) not in dialogue_keys
            ).strip()
        if not opening.strip():
            return f"{dialogue_block}\n\n{clean}".strip()
        if rest.strip():
            return f"{opening.strip()}\n\n{dialogue_block}\n\n{rest.strip()}".strip()
        return f"{opening.strip()}\n\n{dialogue_block}".strip()

    def repair_wash_full_opening_leak_if_needed(self, api, result_text, source_text, selected_model, context=None):
        current = str(result_text or "").strip()
        if not self.wash_full_opening_has_unanchored_theme_leak(current, source_text, context):
            return current, False
        repaired_opening = ""
        try:
            prompt = self.build_wash_full_scene_locked_opening_repair_prompt(source_text, current, context)
            repaired_opening = self.call_wash_full_opening_repair_ai(api, prompt, selected_model)
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"爆款洗稿开头局部重写失败，改用本地首场戏兜底：{redact_ai_secret(str(error))[:120]}",
                    level="WARN",
                )
        if not repaired_opening:
            repaired_opening = self.build_wash_full_anchor_fallback_opening(source_text, context)
        candidate = self.replace_wash_full_supplement_opening(current, repaired_opening, context)
        candidate = self.ensure_wash_full_anchor_dialogues_after_opening(candidate, source_text, context)
        if self.wash_full_opening_has_unanchored_theme_leak(candidate, source_text, context):
            fallback = self.build_wash_full_anchor_fallback_opening(source_text, context)
            if fallback:
                candidate = self.replace_wash_full_supplement_opening(current, fallback, context)
                candidate = self.ensure_wash_full_anchor_dialogues_after_opening(candidate, source_text, context)
        return candidate, candidate != current

    def get_wash_full_increment_strategy_text(self, context):
        ratio = None
        if isinstance(context, dict):
            ratio = context.get("source_increment_ratio")
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            ratio = None

        if ratio is None:
            return "原稿增量占比由你在本次生成前内部语义判断：先通读原稿，区分剧情复述、对白和剧情以外信息；如果原稿已有增量偏高，就减少、合并或压缩空泛增量，把最终成稿压回 20%-22%；如果不足，只补缺口；不要重复补同类增量。"
        if ratio < WASH_INCREMENT_TARGET_MIN:
            return f"原稿增量占比约 {ratio:.1f}%，不足：先保留并改写原稿已有有效增量，再只补缺口，把最终成稿严格控制在 20%-22%；不要为了凑比例插空话。"
        if ratio <= WASH_INCREMENT_TARGET_MAX:
            return f"原稿增量占比约 {ratio:.1f}%，已经达标：本次重点是把原稿已有增量洗稿迁移到新表达里，同时完成完整成稿和降重，不要在已有增量基础上继续叠加大段新知识卡。"
        return f"原稿增量占比约 {ratio:.1f}%，已经偏高：本次重点是洗稿降重，并压缩空泛分析、套话和重复判断；不要继续叠加增量，最终成稿最低不得低于 20%，上限按 22% 控制。"

    def build_wash_full_increment_budget_text(self, text, context=None, current_ratio=None, mode="generation"):
        total_chars = self.count_wash_text_chars(text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(text or "")))
        total_chars = max(int(total_chars or 0), 1)
        ratio = current_ratio
        if ratio is None and isinstance(context, dict):
            ratio = context.get("source_increment_ratio")
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            ratio = None
        _source_chars, target_low, _target_high = self.get_wash_full_length_target_range(context, text)
        expected_chars = int(target_low or total_chars) if mode == "generation" else total_chars
        average_block_chars = 64
        if ratio is not None and ratio > WASH_INCREMENT_TARGET_MAX:
            current_increment_chars = total_chars * ratio / 100
            target_increment_chars = expected_chars * WASH_INCREMENT_TARGET / 100
            excess_chars = max(
                current_increment_chars - target_increment_chars,
                expected_chars * (ratio - WASH_INCREMENT_TARGET_MAX) / 100,
            )
            block_count = max(2, min(28, int((excess_chars + average_block_chars - 1) // average_block_chars)))
            return (
                f"本轮增量预算：当前估算增量约 {ratio:.1f}%，已经高于 22%。"
                f"本稿不再新增知识卡，必须在正文中段压缩或合并约 {block_count}-{block_count + 2} 段空泛增量，"
                "优先删短重复判断、套话分析、远离剧情的背景课，只保留贴当前剧情的有效增量；"
                "开头钩子、起讲承接语和结尾结构不参与压缩，最终成稿最低不得低于 20%，上限按 22% 控制。"
            )
        if ratio is None:
            estimated_blocks = max(5, min(28, round(expected_chars * 0.16 / average_block_chars)))
            density = max(320, min(900, int(expected_chars / max(estimated_blocks, 1))))
            return (
                f"本轮增量预算：完整成稿安排约 {estimated_blocks}-{estimated_blocks + 3} 段短增量，平均每 {density} 字左右自然插入一段。"
                "每段一到两句，约 40-80 字，只写剧情之外的因果、动机、风险、潜台词、关系变化或选择代价。"
                "由你根据电影剧情自行选择关键节点，不要固定按幕数硬塞；输出前按语义自检到 20%-22%，对白和剧情复述都不计入增量。"
            )
        if ratio < WASH_INCREMENT_TARGET_MIN:
            current_increment_chars = total_chars * ratio / 100
            target_increment_chars = expected_chars * WASH_INCREMENT_TARGET / 100
            deficit_chars = max(target_increment_chars - current_increment_chars, expected_chars * (WASH_INCREMENT_TARGET_MIN - ratio) / 100)
            block_count = max(3, min(32, int((deficit_chars + average_block_chars - 1) // average_block_chars)))
            density = max(280, min(900, int(expected_chars / max(block_count, 1))))
            return (
                f"本轮增量预算：当前估算增量约 {ratio:.1f}%，低于 20%。"
                f"本稿新增或改写出约 {block_count}-{block_count + 2} 段短增量，平均每 {density} 字左右自然插入一段。"
                "这些增量必须写成隐性口播判断句，不要输出 [增量] 标签或加粗标记；不要集中堆在开头或结尾，结尾和对白都不能算增量。"
            )
        if ratio <= WASH_INCREMENT_TARGET_MAX:
            return (
                f"本轮增量预算：当前估算增量约 {ratio:.1f}%，已经在 20%-22% 目标区间。"
                "原则上不新增大段增量，只允许为衔接和关键节点补 0-2 段短增量；重点保持内部洗稿降重后的健康相似度。"
            )
        return (
            f"本轮增量预算：当前估算增量约 {ratio:.1f}%，已经高于 22%。"
            "不要继续加新知识卡，优先压缩空泛分析和重复判断，只保留贴剧情的有效增量。"
        )

    def wash_full_is_story_bridge_sentence(self, text):
        compact = re.sub(r"\s+", "", str(text or "").strip())
        if not compact or len(compact) < 4 or len(compact) > 130:
            return False
        if compact.startswith("[") or compact.startswith("【"):
            return False
        if re.search(r"(故事到这里就结束了|好了今天就聊到这里|期待下一部电影)", compact):
            return False
        if re.search(r"^(?:《[^》]{1,40}》|这部电影|这部片|这场)[^。！？]{0,50}(?:得从|还得从|要从|说起|讲起)", compact):
            return False
        if re.search(r"(天地对决|生死对决|正邪较量|命运齿轮|真正的故事)", compact):
            return False
        bridge_pattern = (
            r"(故事|事情|这事|这一切|这场.*?事|这场.*?局|这场.*?麻烦|这场.*?风波).{0,8}"
            r"(要从|得从|还得从|要先从|还要从|先从|开始于|起于|说起|讲起)"
            r"|(?:时间|镜头|画面|故事线).{0,8}(回到|倒回|拉回|拨回|来到|转到|切到)"
            r"|(?:咱们|我们).{0,8}(先看|先说|把时间|把镜头|回到|从.*?说起)"
            r"|(?:话说回来|说回正片|回到故事|回到电影|回到剧情)"
        )
        return bool(re.search(bridge_pattern, compact))

    def extract_wash_full_story_bridge_sentence(self, source_text, char_limit=900):
        front_lines = []
        total_chars = 0
        for raw_line in str(source_text or "").splitlines():
            line = raw_line.strip()
            if not line:
                if front_lines:
                    front_lines.append("")
                continue
            if self.wash_full_is_opening_label_line(line) or self.wash_full_is_dialogue_opening_line(line):
                continue
            if line.startswith("[增量") or line.startswith("【"):
                continue
            front_lines.append(line)
            total_chars += len(re.sub(r"\s+", "", line))
            if total_chars >= char_limit or len([item for item in front_lines if item.strip()]) >= 14:
                break
        front = "\n".join(front_lines).strip()
        if not front:
            return ""
        candidates = []
        for line in front.splitlines():
            line = line.strip()
            if not line:
                continue
            sentence_parts = [match.group(0).strip() for match in re.finditer(r"[^。！？!?；;\n]{4,130}[。！？!?；;]?", line)]
            candidates.extend(sentence_parts or [line])
        seen = set()
        for sentence in candidates:
            key = re.sub(r"\s+", "", sentence)
            if not key or key in seen:
                continue
            seen.add(key)
            if self.wash_full_is_story_bridge_sentence(sentence):
                return sentence
        return ""

    def build_wash_full_locked_story_intro_text(self, source_text, context=None):
        explicit = clean_story_intro_text((context or {}).get("locked_story_intro_text"))
        if explicit:
            return explicit
        bridge = clean_story_intro_text(self.extract_wash_full_story_bridge_sentence(source_text))
        if bridge:
            return bridge
        return build_fallback_story_intro(
            source_text,
            opening_style=(context or {}).get("opening_style") or "",
            is_dialogue_line=self.wash_full_is_dialogue_opening_line,
            is_opening_label_line=self.wash_full_is_opening_label_line,
        )

    def build_wash_full_story_bridge_instruction(self, source_text):
        bridge = self.extract_wash_full_story_bridge_sentence(source_text)
        base = (
            "[起讲承接语迁移规则]\n"
            "承接语是钩子结束后把观众带入故事的“起讲开关”，应该放在开头之后、正式剧情推进之前。"
            "可用结构只能落在时间、地点、人物处境、事件起点上，比如“故事还得从两年前说起”“镜头先来到美国的一个小镇”“我们先看余顺天当时的处境”。"
            "禁止片名式、主题式、影评式承接：不要写“《片名》这场……得从……说起”“这场天地对决”“真正的故事”“命运齿轮”“一场关于……的较量”。"
        )
        if bridge:
            return base + f"\n原稿中识别到的起讲句：{bridge}\n完整成稿必须迁移或改写保留这个起讲功能，可以换说法降低相似度。"
        return base + "\n如果稿件前部没有稳定起讲句，请根据正文第一场剧情补一条自然承接语，不要写模板化“接下来让我们深度分析”。"

    def classify_wash_full_opening_hook_style(self, opening):
        text = str(opening or "").strip()
        if not text:
            return "人物处境式"
        first = next((line.strip() for line in text.splitlines() if line.strip()), "")
        compact = re.sub(r"\s+", "", text)
        if self.wash_full_is_dialogue_opening_line(first):
            return "爆款原片开头"
        if re.search(r"(试想一下|想象一下|想一下)", compact):
            return "试想一下式"
        if re.search(r"(如果你是|假如你是|如果换成你|要是你是)", compact):
            return "如果你是式"
        if re.search(r"(刚开始|刚一|开局|这天|突然|电话|门外|走廊|房间|病房|夜班|案发|赶到)", compact):
            return "事件压迫式"
        if re.search(r"(不是|真正|可怕|你以为|很多人以为|表面上|看起来)", compact):
            return "反常识式"
        return "人物处境式"

    def infer_wash_full_opening_style_candidates(self, source_text, original_opening=""):
        compact = re.sub(r"\s+", "", str(source_text or ""))
        candidates = []
        if str(original_opening or "").strip():
            candidates.append("爆款原片开头")
        if re.search(r"(护士|医生|警察|律师|司机|父亲|母亲|女孩|男人|女人|孩子|你是|选择|救谁|该不该|怎么办)", compact):
            candidates.append("如果你是式")
        if re.search(r"(夜班|一整晚|一天|房间|医院|病房|走廊|电话|门外|封闭|困在|刚接班|刚开始)", compact):
            candidates.extend(["试想一下式", "事件压迫式"])
        if re.search(r"(不是|真正|表面|看似|以为|反而|可怕|最怕)", compact):
            candidates.append("反常识式")
        if not candidates:
            candidates.append("人物处境式")
        unique = []
        for item in candidates:
            if item not in unique:
                unique.append(item)
        return unique[:3]

    def extract_wash_full_opening_excerpt(self, text, char_limit=260):
        lines = []
        char_count = 0
        for raw_line in str(text or "").splitlines():
            line = raw_line.strip()
            if not line:
                if lines:
                    break
                continue
            if re.fullmatch(r"\d{1,5}", line) or line.startswith("[增量") or line.startswith("【"):
                continue
            lines.append(line)
            char_count += len(re.sub(r"\s+", "", line))
            if char_count >= char_limit:
                break
            if len(lines) >= 5 and not self.wash_full_is_dialogue_opening_line(line):
                break
        return "\n".join(lines).strip()

    def collect_wash_full_learning_opening_references(self, source_text, original_opening="", limit=4):
        rows = []
        if hasattr(self, "iter_builtin_style_samples"):
            try:
                rows.extend(self.iter_builtin_style_samples() or [])
            except Exception:
                rows = []
        if hasattr(self, "load_style_memory_index"):
            try:
                index = self.load_style_memory_index()
                entries = index.get("entries") if isinstance(index, dict) else []
                sample_dir = None
                try:
                    from shuying_app.features.style_memory.logic import ensure_style_memory_dir
                    sample_dir = ensure_style_memory_dir()
                except Exception:
                    sample_dir = None
                for entry in entries[:24]:
                    text = ""
                    sample_file = str(entry.get("sample_file") or "").strip() if isinstance(entry, dict) else ""
                    if sample_dir and sample_file:
                        try:
                            text = (sample_dir / sample_file).read_text(encoding="utf-8")
                        except OSError:
                            text = ""
                    if not text and isinstance(entry, dict):
                        examples = entry.get("examples") if isinstance(entry.get("examples"), list) else []
                        text = "\n".join(str(item) for item in examples[:4])
                    if text:
                        rows.append({"title": entry.get("movie_name") or entry.get("sample_title") or "学习样稿", "text": text})
            except Exception:
                pass
        wanted = self.infer_wash_full_opening_style_candidates(source_text, original_opening)
        selected = []
        seen = set()
        for row in rows:
            opening = self.extract_wash_full_opening_excerpt(row.get("text") or "")
            opening_chars = self.count_wash_text_chars(opening) if hasattr(self, "count_wash_text_chars") else len(opening)
            if opening_chars < 40:
                continue
            style = self.classify_wash_full_opening_hook_style(opening)
            if style not in wanted and len(selected) >= max(1, limit // 2):
                continue
            key = re.sub(r"\s+", "", opening)[:80]
            if key in seen:
                continue
            seen.add(key)
            selected.append({"style": style, "opening": opening, "title": str(row.get("title") or "学习样稿")})
            if len(selected) >= limit:
                break
        return selected[:limit]

    def build_wash_full_opening_hook_instruction(self, source_text, original_opening="", preferred_style=""):
        opening_min, opening_target, opening_max = resolve_opening_length_range({}, source_text)
        reference_lines = []
        try:
            references = self.collect_wash_full_learning_opening_references(source_text, original_opening, limit=4)
        except Exception:
            references = []
        for item in references:
            opening = re.sub(r"\s+", " ", item.get("opening") or "").strip()
            if len(opening) > 130:
                opening = opening[:130].rstrip() + "..."
            style = str(item.get("style") or "学习样稿").strip()
            reference_lines.append(f"- 学习库样稿结构参考：{style}；只学习钩子组织方式，不复用句子：{opening}")
        if str(original_opening or "").strip():
            seconds = self.estimate_wash_full_original_opening_seconds(original_opening)
            length_instruction = (
                "[开头字数 / 原片开头时长硬规则]\n"
                f"当前已识别真实原片对白开头，预计约 {seconds:.1f} 秒；原片对白开头只允许 10-30 秒，不能低于 10 秒，也不能超过 30 秒。\n"
                "原片对白必须原样放在最前面，不改写、不补写、不重复。\n"
                f"原片对白后必须接一段独家解说承接开头，解说承接部分约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字；"
                "这段继续执行下面的开头钩子写作逻辑，并自然接入正文。"
            )
        else:
            length_instruction = (
                "[开头字数硬规则]\n"
                f"没有真实原片对白开头时，必须生成第一段解说开头，约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字。\n"
                "这段要完成钩子、悬念、主题压力和自然入正文，不能写成短标题、影评摘要或泛泛概念。"
            )
        return build_opening_strategy_instruction(
            source_text,
            original_opening,
            mode="wash",
            length_instruction=length_instruction,
            reference_lines=reference_lines,
            preferred_style=preferred_style,
        )

    def count_wash_full_nonempty_lines(self, text):
        return len([line for line in str(text or "").splitlines() if str(line or "").strip()])

    def get_wash_full_min_output_lines(self, source_text):
        source_lines = self.count_wash_full_nonempty_lines(source_text)
        if source_lines < 30:
            return 0
        source_chars = max(self.count_wash_text_chars(source_text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(source_text or ""))), 1)
        avg_chars = source_chars / max(source_lines, 1)
        dialogue_lines = len(self.get_wash_full_protected_dialogue_lines(source_text))
        narration_lines = max(source_lines - dialogue_lines, 0)
        if avg_chars < 12:
            ratio = 0.58
        elif avg_chars < 20:
            ratio = 0.68
        else:
            ratio = 0.78
        line_floor = int(source_lines * ratio)
        dialogue_floor = dialogue_lines + int(narration_lines * 0.35)
        return max(1, min(source_lines, max(line_floor, dialogue_floor)))

    def build_wash_full_density_contract(self, source_text, context=None):
        source_lines = self.count_wash_full_nonempty_lines(source_text)
        if source_lines < 30:
            return ""
        source_chars = self.get_wash_full_text_chars(source_text)
        target_low, target_high = get_context_length_range(source_chars, context)
        return f"""
- 原稿非空行约 {source_lines} 行；完整成稿不是摘要，本次以 {target_low}-{target_high} 字动态目标为边界，不按原稿行数机械凑行。
- 原稿里的短行往往代表一个镜头、动作或情绪拍点。可以合并同一动作链里的碎短行，但不能漏掉前因后果、人物反应和关键转折。
- 输出时按自然口播段落分行：一段承接一组连续画面或一个小剧情拍点，不要把一瞬间画面扩写成长段。
- 重构只改表达骨架，不改变原稿剧情顺序；如果字数和行数冲突，优先守住剧情完整和当前动态目标。"""

    def build_wash_full_line_rewrite_contract(self, source_text):
        source_lines = self.count_wash_full_nonempty_lines(source_text)
        dialogue_blocks = self.get_wash_full_protected_dialogue_blocks(source_text)
        dialogue_count = sum(len(block) for block in dialogue_blocks)
        return f"""【逐行改写结构硬规则】
- 这个功能的正文主体本质是“按原稿行序逐行洗稿 / 小拍点洗稿”，不是把全文先总结成剧情梗概，也不是按大段影评重新编排。
- 原稿非空行约 {source_lines} 行，其中真实对白约 {dialogue_count} 行、连续对白块约 {len(dialogue_blocks)} 组；每个原稿行或连续小拍点都必须在成稿相同位置附近有对应表达。
- 普通解说行可以换句子骨架、换口播节奏、换切入角度，但只能改这一行当前发生的事；不能提前概括后面几行的剧情、对白或人物决定。
- 可以把同一动作链里非常碎的两三行合成一句自然口播，但不能把一整段剧情压成一句总结，也不能把对白前后的因果顺序改乱。
- 连续 [角色名]对白 是保护块：必须整块原样、连续、按原顺序输出；对白块中间不能插旁白、增量、解释或转场。
- 对白块前后的普通解说只能交代动作和反应，禁止提前复述对白原句。不能出现“旁白先说他问你要干什么，下一行又输出 [蒋介石]你要干什么”这种重复。
- 增量只能跟在当前普通解说后面解释当前事实；不能用增量吞掉下一行剧情，也不能把后面对白的含义提前讲完。
- 输出前按原稿从上到下自检一遍：有没有漏行、跳行、提前剧透、对白被改成旁白、对白先复述后重复、连续对白块被拆开。发现就先修完再输出。"""

    def normalize_wash_full_hotspot_key(self, text):
        if hasattr(self, "normalize_wash_similarity_text"):
            return self.normalize_wash_similarity_text(text)
        key = re.sub(r"\s+", "", str(text or ""))
        key = re.sub(r"[^\w\u4e00-\u9fff]+", "", key)
        return key.replace("_", "").lower()

    def get_wash_full_narration_lines_for_similarity(self, text):
        clean, _metrics = split_script_metrics_block(str(text or ""))
        lines = []
        for raw_line in clean.splitlines():
            line = str(raw_line or "").strip()
            if not line or self.get_wash_full_canonical_dialogue_line(line):
                continue
            if line.startswith(METRICS_START) or line.startswith(METRICS_END):
                continue
            lines.append(line)
        return lines

    def get_wash_full_similarity_hotspot_lines(self, source_text, result_text, limit=8):
        source_lines = self.get_wash_full_narration_lines_for_similarity(source_text)
        result_lines = self.get_wash_full_narration_lines_for_similarity(result_text)
        if not source_lines or not result_lines:
            return []
        source_windows = []
        for start in range(len(source_lines)):
            for size in range(1, 6):
                raw = " ".join(source_lines[start:start + size])
                key = self.normalize_wash_full_hotspot_key(raw)
                if len(key) >= 8:
                    source_windows.append(key)
        hotspots = []
        seen = set()
        for line in result_lines:
            key = self.normalize_wash_full_hotspot_key(line)
            if len(key) < 12:
                continue
            best_score = 0.0
            for source_key in source_windows:
                best_score = max(
                    best_score,
                    difflib.SequenceMatcher(None, source_key, key, autojunk=False).ratio(),
                )
                if best_score >= 0.92:
                    break
            if best_score < 0.62:
                continue
            compact = re.sub(r"\s+", "", line)
            if compact in seen:
                continue
            seen.add(compact)
            hotspots.append((best_score, line))
        hotspots.sort(key=lambda item: (item[0], len(item[1])), reverse=True)
        return [line for _score, line in hotspots[:max(1, int(limit or 1))]]

    def build_wash_full_similarity_hotspot_contract(self, source_text, result_text):
        hotspots = self.get_wash_full_similarity_hotspot_lines(source_text, result_text)
        if not hotspots:
            return ""
        lines = ["【高相似普通解说句必须重写】"]
        lines.append("下面这些不是对白，是当前成稿里最像原稿的普通解说句；二次修复必须优先重写它们的句子骨架，连续八个字以上不要沿用原句：")
        for index, line in enumerate(hotspots, start=1):
            lines.append(f"{index}. {line}")
        lines.append("处理方式：只保留事实顺序，换主语位置、动作承接、因果表达和口播节奏；不要删剧情，不要改真实对白。")
        return "\n".join(lines)

    def get_wash_full_text_chars(self, text):
        if hasattr(self, "count_wash_text_chars"):
            return self.count_wash_text_chars(text)
        return len(re.sub(r"\s+", "", str(text or "")))

    def normalize_wash_model_name(self, model):
        return normalize_ai_model_alias(model)

    def is_wash_gemini_pro_model(self, model):
        return is_gemini_pro_model(model)

    def get_wash_full_execution_budget_factor(self, context=None):
        model = (context or {}).get("wash_selected_model") or (context or {}).get("selected_model") or ""
        if self.is_wash_gemini_pro_model(model):
            return 0.46
        return 0.80

    def get_wash_full_temperature(self, stage, model):
        if stage == "full" and self.is_wash_gemini_pro_model(model):
            return 0.52
        if stage == "similarity_repair":
            return 0.46
        if stage in {"line_structure_repair", "length_repair"}:
            return 0.28
        return 0.58 if stage == "full" else 0.68

    def build_wash_full_model_grid_contract(self, context=None):
        model = (context or {}).get("wash_selected_model") or (context or {}).get("selected_model") or ""
        if not self.is_wash_gemini_pro_model(model):
            return ""
        source_chars, target_low, target_high = self.get_wash_full_length_target_range(context)
        target_text = f"{target_low}-{target_high}" if target_low and target_high else "只比原稿多 5%-6%"
        return f"""【Gemini 原生通道首轮硬栅格】
- 这是 Gemini 首轮正式成稿，不允许写成长稿后等待二次修复；你必须第一次就把成稿压在 {target_text} 字。
- 输出前在内部用中文字符粗算总字数：如果超过 {target_high or '目标上限'} 字，先删长增量、重复情绪、背景解释和套话转场，再输出；不要把超长稿交出来。
- 上方动态节点是写作格子，不是扩写提纲；每个节点只写一段自然口播，普通节点 1-2 句，关键冲突节点最多 3-4 句。
- 低预算节点只保留“发生了什么 + 为什么影响下一步”，禁止补背景课、禁止补第二段增量、禁止展开人物内心长分析。
        - 每个节点最多 1 条隐性语义增量；略讲节点不写增量；对白前后必须先接普通解说，不要连续堆分析句。
- 为了守住 {target_text} 字，允许合并同一动作链里的重复表达，但不允许漏掉前因后果、人物关系、关键反转和结局。
- 最终输出只能是正文，不要输出节点编号、预算、栅格、检查过程。"""

    def get_wash_full_length_target_range(self, context=None, fallback_text=""):
        try:
            source_chars = int((context or {}).get("wash_full_source_chars") or 0)
        except (TypeError, ValueError):
            source_chars = 0
        if source_chars <= 0:
            source_chars = self.get_wash_full_text_chars(fallback_text)
        if source_chars <= 0:
            return 0, 0, 0
        target_low, target_high = get_context_length_range(source_chars, context)
        return source_chars, target_low, target_high

    def wash_full_node_boundary_score(self, line):
        text = str(line or "").strip()
        if not text:
            return 3
        score = 0
        if re.search(r"(直到|谁知|没想到|可偏偏|不料|转眼|后来|另一边|与此同时|就在这时|结果|最终|这时|随后)", text):
            score += 3
        if re.search(r"(监狱|警局|医院|法庭|办公室|车上|家里|夜里|楼下|天台|码头|廉政公署|牢房)", text):
            score += 2
        if re.match(r"^\[[^\]\r\n]{1,18}\]", text):
            score += 2
        if re.search(r"(杀|抓|逃|打|审|威胁|举报|卧底|交易|证据|反转|背叛|死亡|释放|判刑|调查)", text):
            score += 2
        return score

    def classify_wash_full_node(self, text, index, total):
        clean = str(text or "")
        chars = self.get_wash_full_text_chars(clean)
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

    def get_wash_full_node_increment_hint(self, text, node_type):
        clean = str(text or "")
        if node_type == "略讲":
            return "禁止，保留预算给剧情推进"
        if any(word in clean for word in ("为什么", "动机", "选择", "背叛", "威胁", "举报")):
            return "允许 40-70 字，写动机/选择代价"
        if any(word in clean for word in ("证据", "调查", "卧底", "交易", "反转")):
            return "允许 40-70 字，写局势风险/伏笔"
        if any(word in clean for word in ("监狱", "牢房", "审讯", "打", "逃")):
            return "允许 40-70 字，写压迫感/镜头节奏"
        if node_type == "精讲":
            return "允许 40-60 字，写关系变化或潜台词"
        return "可选，只有顺手自然才写"

    def split_wash_full_dynamic_nodes(self, source_text, context=None, target_node_chars=280):
        lines = [line.strip() for line in str(source_text or "").splitlines() if line.strip()]
        if not lines:
            return []
        nodes = []
        current = []
        current_chars = 0
        for line in lines:
            line_chars = self.get_wash_full_text_chars(line)
            boundary_score = self.wash_full_node_boundary_score(line)
            should_cut = (
                current
                and current_chars >= target_node_chars
                and (boundary_score >= 2 or current_chars >= target_node_chars * 1.55)
            )
            if should_cut:
                nodes.append("\n".join(current).strip())
                current = []
                current_chars = 0
            current.append(line)
            current_chars += line_chars
        if current:
            nodes.append("\n".join(current).strip())
        if len(nodes) > 36:
            merged = []
            pair = []
            for node in nodes:
                pair.append(node)
                if len(pair) == 2:
                    merged.append("\n".join(pair))
                    pair = []
            if pair:
                merged.append("\n".join(pair))
            nodes = merged
        return nodes

    def build_wash_full_dynamic_node_budget_pack(self, source_text, context=None):
        source_chars, target_low, target_high = self.get_wash_full_length_target_range(context, source_text)
        if source_chars <= 0:
            return ""
        nodes = self.split_wash_full_dynamic_nodes(source_text, context)
        if not nodes:
            return ""
        ending_budget = (
            430
            if bool((context or {}).get("supplement_ending"))
            and not bool((context or {}).get("independent_movie_ending"))
            else 0
        )
        # Models overshoot Chinese per-node budgets differently. Gemini Pro tends
        # to expand long-form prose much more than GPT, so it needs its own factor.
        budget_factor = self.get_wash_full_execution_budget_factor(context)
        execution_target = max(math.floor(target_low * budget_factor), 1)
        if budget_factor >= 1.0:
            execution_target = max(execution_target, target_low)
        body_target = max(execution_target - ending_budget, 1)
        node_chars = [max(self.get_wash_full_text_chars(node), 1) for node in nodes]
        total_node_chars = max(sum(node_chars), 1)
        raw_budgets = [max(80, round(body_target * chars / total_node_chars)) for chars in node_chars]
        diff = body_target - sum(raw_budgets)
        if raw_budgets:
            raw_budgets[-1] = max(80, raw_budgets[-1] + diff)
        if budget_factor >= 0.9:
            budget_guidance = (
                "执行预算是每个节点的写作边界，不是建议写满。"
                "每个节点必须保留原稿剧情动作、人物反应和因果衔接，不能为了控字数压缩剧情拍点。"
                "如果字数紧张，只压缩或合并空泛增量、重复判断和套话转场。"
            )
        else:
            budget_guidance = (
                "执行预算已经按当前模型预留自然浮动空间，不要为了凑满真实目标而额外扩写。"
                "每个节点的增量必须占用该节点预算，不能额外加字。精讲节点写足前因后果；略讲节点只保留必要动作和转场。"
            )

        lines = [
            "【动态节点预算任务包】",
            "这是本次洗稿的执行地图。你必须按节点顺序写，但不要输出节点编号、预算、类型这些过程信息。",
            f"全文真实目标：{target_low}-{target_high} 字；执行预算约 {execution_target} 字；正文节点预算合计约 {sum(raw_budgets)} 字；结尾预算约 {ending_budget} 字；模型预算系数 {budget_factor:.3f}。",
            budget_guidance,
        ]
        if ending_budget:
            lines.append("结尾只在全文最后写，不能提前出现，也不能挤占正文节点预算。")
        for index, node in enumerate(nodes, start=1):
            node_type = self.classify_wash_full_node(node, index, len(nodes))
            budget = raw_budgets[index - 1]
            inc_hint = self.get_wash_full_node_increment_hint(node, node_type)
            compact = " / ".join(item.strip() for item in node.splitlines() if item.strip())
            compact = self.truncate_inline_text(compact, 260) if hasattr(self, "truncate_inline_text") else compact[:260]
            lines.append(
                f"{index}. 类型：{node_type}；预算：约 {budget} 字；增量：{inc_hint}；原稿节点：{compact}"
            )
        return "\n".join(lines)

    def build_wash_full_coverage_contract(self, source_text, original_opening, context):
        body_chars = self.count_wash_text_chars(source_text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(source_text or "")))
        opening_chars = self.count_wash_text_chars(original_opening) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(original_opening or "")))
        try:
            full_source_chars = int((context or {}).get("wash_full_source_chars") or 0)
        except (TypeError, ValueError):
            full_source_chars = 0
        if full_source_chars <= 0:
            full_source_chars = body_chars + opening_chars
        target_low, target_high = get_context_length_range(full_source_chars, context)
        preferred_chars = int((context or {}).get("target_chars") or target_low)
        target_increment_low = math.ceil(target_low * 0.20)
        target_increment_high = math.floor(target_high * 0.22)
        guard = str((context or {}).get("global_guard") or "").strip()
        guard_block = f"\n\n【剧情事实护栏】\n{guard}" if guard else ""
        density_contract = self.build_wash_full_density_contract(source_text, context)
        supplement_ending = bool((context or {}).get("supplement_ending"))
        independent_movie_ending = bool((context or {}).get("independent_movie_ending"))
        tv_ending = bool((context or {}).get("tv_ending"))
        complete_source_text = self.get_wash_full_complete_source_text(source_text, context)
        opening_min, opening_target, opening_max = resolve_opening_length_range(context, complete_source_text)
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
                "- 必须按原稿剧情顺序覆盖到最后结局：先写完正文剧情，再在全文最后 380-460 字完成电影专用结尾；结尾只能出现在全文最后，不能替代正文。"
            )
        else:
            ending_coverage_rule = (
                "- 必须按原稿剧情顺序覆盖到最后结局：结尾只按原稿原位重构，不新增电影专用结尾、豆瓣评分、祝福或二选一互动。"
            )
        length_gate_contract = (
            f"【字数硬闸门】{target_low}-{target_high} 字是本次交付硬区间，优先贴近 {preferred_chars} 字；"
            f"增量、对白承接、结尾都必须包含在这个总量里，不能额外加字。"
            f"如果内部粗估超过 {target_high} 字，必须先压缩重复复述、长增量、套话转场、背景解释和冗余情绪句，"
            f"压回 {target_low}-{target_high} 字后再输出；超过 {target_high} 字就是不合格。"
        )
        length_strategy = build_length_strategy_contract(context, full_source_chars)
        return f"""【全文覆盖硬规则】
- 这次输出必须是一篇从开头承接到片尾结局的完整口播稿，不是摘要、不是片段、不是结尾八步示范、不是影评总结。
- {length_gate_contract}
- 原稿有效字数约 {full_source_chars} 字；本次实际目标为 {target_low}-{target_high} 字，优先接近 {preferred_chars} 字；禁止低于 {target_low} 字，也禁止超过 {target_high} 字。
- 增量不是额外加字数：你必须在 {target_low}-{target_high} 字总量里完成洗稿、剧情完整和增量。按目标字数估算，语义增量约 {target_increment_low}-{target_increment_high} 字。
- 原稿已有增量必须先改写迁移；如果原稿增量本来就高，就减少、合并或压缩空泛增量，把最终语义增量压回 20%-22%，不能为了控比例压缩剧情复述。
- 输出前必须按中文字符粗估总字数；如果超过 {target_high} 字，先删除重复复述、长增量、套话转场和冗余情绪句，压回 {target_low}-{target_high} 字；剧情完整和增量最低线也必须在这个总量里完成。
{ending_coverage_rule}
- 剧情完整度、原文案对白占比一致、洗稿降重、语义增量占比 20%-22% 是同级交付硬目标，不能牺牲其中任何一项；只有结尾字数微调可以让位。
- 禁止提前收束：在写到原稿最后主要结局之前，不要出现“故事到这里就结束了”“最后我们再说”“这部片告诉我们”这类结尾句。
- 如果上方已拆出原声对白开头，下面的原始解说文案就是对白之后的完整剧情主体，不是摘要；必须从第一场正文一直洗到片尾。{density_contract}

{length_strategy}{guard_block}"""

    def build_wash_full_semantic_increment_contract(self):
        return """【语义增量硬规则】
- 增量占比按语义判断，不按标签数量机械判断；最终目标必须稳定在 20%-22%，最低不得低于 20%。
- 增量只由大模型按语义计算和统计，用户成稿正文里禁止出现 [增量]、[逻辑分析增量]、[人物心理增量]、加粗符号或任何“增量类型”标签。
- 剧情复述不算增量：角色做了什么、事件怎么推进、场景怎么切换、同义改写后的情节复述，都不算。
- 人物对白不算增量：任何 [角色名]台词 行、原片对白、对白含义复述，都不能计入增量。
- 结尾不算正文增量：故事结局交代、影评感悟、观后感、金句、豆瓣评分、现实升华、祝福和互动引导只算结尾结构，不能拿来凑正文语义增量。
- 真正增量只能是剧情复述之外的信息：人物心理、动机因果、关系变化、局势风险、潜台词、镜头/构图/表演/音乐、主题判断、现实映射、类型规律、选择代价。
- 增量必须伪装成正常解说里的判断句或因果句，直接贴着当前画面说人话；不要写成知识卡、影评段、论文句或“这体现了人性的复杂”这种空话。
- 每条增量必须从上一句普通解说里抓一个具体锚点，例如人物动作、表情、场景物件、关系变化、台词后的反应，再给出一句短判断。
- 可用写法示例：他低头不是认怂，是知道这个场子里谁先急谁先输。/ 这一下，洛哥丢的不是礼物，是脸面。/ 黄金越晃眼，越说明这个圈子烂得越深。
- 生成正文前必须在内部先判断原稿已有语义增量是“不足 / 达标 / 偏高”；这个判断只在内部使用，不能输出。
- 如果原稿增量偏高，最终成稿要减少、合并或压缩原有增量到 20%-22%，不能继续新增增量；剧情复述和关键拍点不能被牺牲。
- 压缩、合并或删除原有增量时，不能让上下文断掉：必须用一句普通剧情叙述、人物反应、因果承接或 8 字以内转场词补上连接，让上一句能自然接到下一句剧情。
- 被压掉的增量位置不能直接空过去；如果前后两段剧情原本靠这段增量连接，必须改成“发生了什么 / 人物怎么反应 / 于是转到哪里”的普通解说句。
- 如果原稿增量已经达标，只做洗稿迁移和表达优化，不主动新增知识卡。
- 如果原稿增量不足，只在安全区补缺口，不能把全文写长。
- 生成前必须在内部先判断哪些剧情节点适合精讲、哪些略讲、哪些节点适合插入语义增量；不要输出这个计划。
- 输出前必须在内部按“非剧情信息 / 全文有效内容”估算一次语义增量占比；如果低于 20% 或高于 22%，先自行改正文稿，再输出最终稿。
- 如果原稿已经有增量，必须优先改写、迁移和优化已有增量；不足时只补缺口，偏高时压缩空泛增量，禁止在原稿已有增量基础上盲目叠加。
- 增量不能作为额外段落无限追加；如果原稿增量不足，只在安全区补缺口；如果原稿增量偏高，只压缩或合并原有增量，不允许压缩剧情复述来凑比例。
- 增量必须自然穿插在解说之后，不能紧贴对白前后，不能集中堆在开头、结尾或某一段。
- 每条增量必须锚定上一句普通解说里的当前剧情事实，只能解释当前场景、当前人物、当前选择或当前风险；不能跨到上一场戏或下一场戏。
- 出现“另一边、与此同时、转眼、随后、镜头一转、到了”这类场景切换后，后面的增量只能分析新场景，不能再说上一场的台词或人物处境。
- 如果增量里出现“这句话、这几句、这段对白、这番话”，它前面必须先有一句普通解说明确概括这段对白的含义；不能把这类增量放在场景切换句之后。"""

    def build_wash_full_storybeat_contract(self):
        return f"""【剧情拍点锁定规则】
- 本次必须按原稿行序推进：不是把全文重组为剧情摘要，也不是先总结后补对白；一个动作变化、情绪变化、人物决定、场景切换、信息揭露或连续对白块，都算一个剧情拍点。
- 写作前必须在内部把原稿拆成剧情拍点；输出时必须按原稿顺序覆盖每个拍点，不要输出拍点清单、编号或分析过程。
- 自然口播一句一行必须保留：一行是一句能直接配音的完整自然句，可以比原文行数多或少，但不能把多个重要拍点压成一句，也不能把普通拍点扩成一大段。
- 普通拍点只写当前一两行的“发生了什么 + 这一步为什么推到下一步”；关键冲突拍点最多两到三句；对白块保持角色格式，不改成旁白解释，也不能先旁白复述对白再重复输出对白。
- 同一动作链里的碎短句可以合并成一句自然口播，但前因、后果、人物反应和关键转折不能丢。
- 相似度只作为成稿后的重复风险信号；不要为了降低风险值新增拍点、扩写背景、绕写情绪或把一句话说成三句话。
- 如果字数、相似度和增量发生冲突，优先级是：剧情拍点完整 > 当前目标字数区间 > 增量贴合度 > 相似度风险值；不要为了追求极低相似度牺牲剧情或硬凑字数。"""

    def build_wash_full_metrics_instruction(self):
        return f"""【软件内部统计块】
- 完整正文写完后，必须在最后追加一个软件内部统计块，用于界面直接显示语义指标。
- 统计块只能使用下面格式，不能加解释，不能写进正文语气里：
{METRICS_START}
{{"source_dialogue_ratio": 12.4, "increment_ratio": 21.0, "dialogue_ratio": 12.4, "causal_continuity_score": 86, "originality_score": 88, "retention_score": 84, "reveal_payoff_score": 85}}
{METRICS_END}
- source_dialogue_ratio 统计原文案里真实角色对白行的对白内容占原文案有效内容的比例。
- increment_ratio 只统计正文里的真正语义增量占全文有效内容的比例；剧情复述、动作描述、同义改写、所有角色对白和结尾八步结构都不算增量；正文里不能靠标签标记增量。
- dialogue_ratio 只统计所有真实角色对白行的对白内容占全文有效内容的比例；普通旁白复述对白含义不算对白。
- dialogue_ratio 必须对齐 source_dialogue_ratio；爆款洗稿不能为了增加增量而减少原片对白占比，也不能额外添加不存在的原片对白来抬高占比。
- 四项质量分均为 0-100：causal_continuity_score 检查相邻剧情拍点是否写清触发、选择和直接后果；originality_score 检查普通解说是否完成叙事角度和句子骨架重构，而非同义词替换；retention_score 检查中段是否持续有新动作、新信息或具体压力；reveal_payoff_score 检查悬念是否在证据出现的位置兑现且没有提前剧透。
- 四项分数必须按当前完整成稿逐项复核后如实填写，不能固定抄示例分数；低于目标时先在同一次回答里定点修正文稿，再输出最终正文和统计块。
- 不要统计字数，不要输出 word_count、chars、tokens；字数由软件本地计算。"""

    def build_wash_full_prompt(self, source_text, original_opening, context):
        original_note = original_opening or "无"
        complete_source_context = dict(context or {})
        complete_source_context["wash_original_opening"] = original_opening
        complete_source_text = self.get_wash_full_complete_source_text(source_text, complete_source_context)
        feedback_instruction = self.build_data_feedback_instruction(mode="wash")
        increment_strategy = self.get_wash_full_increment_strategy_text(context)
        increment_budget = self.build_wash_full_increment_budget_text(source_text, context, mode="generation")
        semantic_increment_contract = self.build_wash_full_semantic_increment_contract()
        storybeat_contract = self.build_wash_full_storybeat_contract()
        line_rewrite_contract = self.build_wash_full_line_rewrite_contract(source_text)
        metrics_instruction = self.build_wash_full_metrics_instruction()
        presenter_profile = context.get("presenter_profile") or context.get("presenter_name") or ""
        rating_instruction = self.format_movie_rating_context_for_prompt((context or {}).get("rating_context"))
        coverage_contract = self.build_wash_full_coverage_contract(source_text, original_opening, context)
        node_budget_pack = self.build_wash_full_dynamic_node_budget_pack(source_text, context)
        model_grid_contract = self.build_wash_full_model_grid_contract(context)
        originality_contract = build_originality_reconstruction_contract()
        account_stage_instruction = (
            self.build_account_stage_writing_instruction()
            if hasattr(self, "build_account_stage_writing_instruction")
            else ""
        )
        bridge_instruction = self.build_wash_full_story_bridge_instruction(source_text)
        ending_instruction = self.get_wash_full_ending_steps_text()
        supplement_opening = bool((context or {}).get("supplement_opening"))
        supplement_ending = bool((context or {}).get("supplement_ending"))
        locked_opening = str((context or {}).get("locked_opening_text") or "").strip()
        locked_story_intro = str((context or {}).get("locked_story_intro_text") or "").strip()
        independent_movie_ending = bool((context or {}).get("independent_movie_ending"))
        tv_ending = bool((context or {}).get("tv_ending"))
        opening_anchor_instruction = (
            self.build_wash_full_opening_anchor_instruction(complete_source_text, original_opening)
            if supplement_opening and not locked_opening
            else ""
        )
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
            opening_core_rule = (
                "8. 已勾选补开头，但开头已由独立子任务生成并锁定：本次只写剧情正文，不许重写开头、不许另起一个开头、不许重复固定桥。\n"
                "9. 正文第一句必须自然承接已锁定开头，进入原稿第一场正文；如果软件已提供固定起讲承接语，正文不得重复承接语，不要把正文写成新的开场白。"
            )
            opening_tail_rule = (
                "独立开头会由软件拼接到正文前面。当前只输出正文主体和软件内部统计块，不要重复锁定开头。"
            )
        elif supplement_opening:
            opening_hook_instruction = self.build_wash_full_opening_hook_instruction(
                complete_source_text,
                original_opening,
                (context or {}).get("opening_style") or "",
            )
            opening_core_rule = (
                "8. 已勾选补开头：本次仍然一次性生成完整独家成稿；必须先按用户提示词/软件任务单通读原稿全文，再学习对标稿/学习库的开头结构，最后用【补开头首场戏锚点】锁定第一镜和第一句落点。\n"
                f"9. 已勾选补开头：本次开头约 {opening_target} 字，控制在 {opening_min}-{opening_max} 字；第一句或前两句必须围绕原稿首场戏的具体动作、人物反应或现场误会提出问题并制造悬念，不能脱离首场戏空泛拔主题。\n"
                "10. 已勾选补开头：全篇主题只能作为隐性暗线，不能把后文主题、历史主线、人物最终选择、结局或答案提前搬到第一句，不能写成影评摘要、历史背景介绍或 AI 总结。\n"
                    "11. 已勾选补开头：开头不能先打招呼或先报片名；署名与片名需要出现时，在后半段自然带出一次并接回正文第一场戏，禁止强制套固定自我介绍句。"
            )
            opening_tail_rule = (
                "如果上面“原声对白开头”不是“无”，完整成稿必须原样放在最前面，后文不要重复它。\n"
                    "如果有原声对白开头，对白后必须紧接与本次整篇目标相称的独家解说承接段；先承接首场戏现场，再把主题作为暗线，并自然带出署名、片名后进入正文。\n"
                f"如果是“无”，请直接生成约 {opening_target} 字、控制在 {opening_min}-{opening_max} 字的解说开头；开头第一句必须从原稿首场戏锚点起笔，不要写“原声开头”字样，开头前禁止出现任何角色对白行，不能自动抽对白或把正文对白挪到开头。"
            )
        else:
            opening_hook_instruction = (
                "【开头处理规则】\n"
                "用户未勾选“补开头”：不要新增、重构、抽取、挪动或风格化开头；不要套开头钩子；"
                "不要把正文对白挪到最前面；只按原稿现有开头结构原位洗稿。"
            )
            opening_core_rule = (
                "8. 用户未勾选补开头：不要补写开头、不要选择开头风格、不要添加开头钩子，只把原稿开头按原位置洗稿。\n"
                "9. 用户未勾选补开头：如果原稿开头本来是解说就洗解说，如果本来是对白就按原位置保留对白格式，不能为了“开头效果”搬动内容。"
            )
            opening_tail_rule = (
                "用户未勾选补开头，本次不单独处理原声对白开头，不新增起讲承接语，不把正文对白抽到最前面；"
                "原稿开头是什么结构，就在原位置洗成什么结构。"
            )
        if independent_movie_ending:
            ending_core_rule = (
                "12. 已勾选补结尾，但电影专用结尾会在正文完成后由独立子任务生成：本次只写到原稿最后剧情结局，禁止写固定电影结尾。"
            )
            ending_instruction_block = (
                "【独立电影结尾规则】当前阶段不要执行结尾结构清单，不要写“故事到这里就结束了”、豆瓣评分、祝福、二选一互动或固定收尾；"
                "软件会在正文验收后单独生成并追加电影专用结尾。"
            )
        elif tv_ending:
            ending_core_rule = (
                "12. 已勾选电视剧专用结尾：本次正文必须写到原稿最后剧情状态，但禁止提前写电视剧总结、情绪升华、固定收尾或下一集钩子。"
            )
            ending_instruction_block = (
                "【独立电视剧结尾规则】当前阶段不要执行电影结尾结构清单；"
                "软件会在正文验收后根据当前完整成稿单独生成剧情总结与情绪升华结尾。"
            )
        elif supplement_ending:
            ending_core_rule = (
                "12. 结尾必须按后面的结尾规则完成，必须有祝福、二选一互动问题和固定收尾，但它只负责全文最后一段，不能挤占或替代正文剧情。"
            )
            ending_instruction_block = f"""内部结尾结构清单（只约束全文最后 380-460 字，不约束正文前中段）：
{ending_instruction}"""
        else:
            ending_core_rule = (
                "12. 用户未勾选补结尾：结尾只按原稿已有结尾原位洗稿；不要新增结尾八步法、豆瓣评分、祝福、二选一互动问题或固定收尾。"
            )
            ending_instruction_block = "【结尾处理规则】用户未勾选补结尾：本次不执行内部结尾结构清单。"
        manual_supplement_control = [
            "【最高优先级：精选/爆款手动补写开关】",
            "下面规则覆盖上方所有历史开头、结尾、风格化规则。",
        ]
        if supplement_opening:
            manual_supplement_control.append(
                "用户已勾选“补开头”：允许按开头风格下拉框生成或优化开头；开头风格为空时自动选择；但必须先服从用户提示词和原稿全文，再学习对标/学习库结构；【补开头首场戏锚点】只作为第一句落点硬约束，开头第一句不能提前写后文主题或结局。"
            )
        else:
            manual_supplement_control.append(
                "用户未勾选“补开头”：禁止新增、重构、抽取、挪动或风格化开头；禁止套开头钩子；禁止把正文对白挪到最前面；只按原稿开头原位洗稿。"
            )
        if independent_movie_ending:
            manual_supplement_control.append(
                "用户已勾选“补结尾”：电影专用结尾由软件在正文之后单独生成并验收；当前正文阶段禁止提前输出固定结尾、豆瓣评分、祝福或互动问题。"
            )
        elif supplement_ending:
            manual_supplement_control.append("用户已勾选“补结尾”：允许按结尾结构补写或优化结尾。")
        else:
            manual_supplement_control.append(
                "用户未勾选“补结尾”：禁止新增、重构或套固定结尾；禁止添加豆瓣评分、祝福、二选一互动问题或固定收尾；只按原稿结尾原位洗稿。"
            )
        manual_supplement_control = "\n".join(manual_supplement_control)
        return f"""请把下面这份影视解说原稿，一次性重构成“爆款洗稿（签约后）完整成稿”。

核心目标：
1. 这是一篇基于原稿逐行顺序升级的爆款完整成稿：必须按原稿从上到下推进，不是剧情摘要、不是先总结后补对白、不是审查报告。
2. 必须先在内部建立行级事实层：保留剧情顺序、人物关系、关键情节、对白证据和最后结局，再逐行 / 小拍点换表达骨架；不能把后面的剧情或对白提前搬到前面。
3. 相似度只作为成稿后的重复风险检查，不是写作目标；不要围绕百分比绕写、扩写或添加无关表达。完成事实重构后，非对白相似度应自然低于 {self.get_wash_full_similarity_limit():.0f}% 风险线。
4. 字数以【字数与剧情完整性硬合同】里的动态目标为准；用户未设置时才执行原稿增加 5%-6%，用户设置后必须执行自定义目标及完整剧情保底。
5. 增量占比严格控制在 20%-22%，最低不得低于 20%；剧情复述和人物对白都不算增量；增量要短、碎、轻，贴住当前剧情事实写原因、风险、动机、潜台词、关系变化、局势反差或选择代价。
5.1 增量必须包含在当前动态目标字数内，不能额外扩写；如果原稿已有增量偏高，应减少、合并或压缩增量，把它降到标准区间，剧情复述和关键拍点不能被牺牲。
5.2 每次减少或合并增量后，必须补一条普通解说承接句或自然转场，保证故事前后接得住；不能出现上一句还在分析，下一句突然跳到新场景的断裂感。
5.3 每条增量必须只解释紧挨着的当前剧情事实；如果前一句已经切到新人物或新场景，增量必须跟新人物新场景有关，不能回头解释上一段对白。
6. 先在内部统计原文案真实角色对白占比；爆款成稿的真实角色对白占比必须与原文案一致，不能因为爆款增量减少对白，也不能为了凑比例新增原片没有的对白。
7. 首稿就要有人味：像真人影视解说博主边讲边判断，有口播停顿、情绪反应和个人态度，但不要油腻、不要堆口头禅、不要套模板。
8. 所有人物对白统一写成方括号角色名后直接接台词内容，例如：[监狱长]如果你还有尊严的话；不要输出“台词/对白”两个字，不要加冒号，不要写成“角色名：台词”；增量不要紧贴对白。
8. 首稿必须在本次回答内部自检相似度、字数、增量、结尾、剧情完整度和用户提示词要求；软件最终出口还会做本地硬验收，不达标会拒收或自动修复，不能把缺剧情的摘要当成成稿。
{opening_core_rule}
10. 除 [角色名] 原声对白行外，正文数字尽量写成中文口播数字。
11. 增量必须隐性融入正文，成稿里不要输出 [增量]、增量类型标签或加粗符号；大模型必须在软件内部统计块里按语义上报 increment_ratio；增量不能贴着角色对白行。
{ending_core_rule}
13. 只输出完整成稿和软件内部统计块，不要输出标题、解释、写作过程、分区标题或质检报告。
14. 生成时先在内部规划完整剧情顺序，再一次性输出全文；自检只用于修正文稿，不能把全文压缩成摘要，不能只输出开头、结尾或观点总结。
15. 不要把“自检、达标、相似度、增量占比、质检”等过程词写进成稿；最终只给用户能直接口播的文案。
16. 排版必须按自然口播语义一句一行：一行是一句完整自然句，不能把一句话拆成几个短词组，也不能用顿号堆叠快节奏并列句。
17. 禁止三连标签句，例如“讲A、讲B、讲C”“有A、有B、有C”“不是A、不是B、而是C”；并列信息必须改成自然完整口语句。

{storybeat_contract}

{line_rewrite_contract}

{semantic_increment_contract}

{coverage_contract}

{metrics_instruction}

{node_budget_pack}

{model_grid_contract}

{originality_contract}

{account_stage_instruction}

{manual_supplement_control}

{opening_anchor_instruction}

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

{ending_instruction_block}

原声对白开头：
{original_note}

{opening_tail_rule}

片名 / 作品名：{context["movie_name"]}
个人 IP / 口吻参考：{presenter_profile}

{self.get_ai_script_compliance_rule()}

{feedback_instruction}

{rating_instruction}

需要升级的原始解说正文（如果上方有原声对白，这里就是对白之后的完整剧情主体，必须一直洗到片尾结局）：
{source_text}"""

    def call_wash_full_ai_step(self, api, stage, prompt, selected_model, source_text, rating_context=None, on_delta=None, context=None):
        opening_min, opening_target, opening_max = resolve_opening_length_range(context, source_text)
        selected_model = self.normalize_wash_model_name(selected_model)
        supplement_opening = bool((context or {}).get("supplement_opening")) if context is not None else False
        supplement_ending = bool((context or {}).get("supplement_ending")) if context is not None else False
        locked_opening = str((context or {}).get("locked_opening_text") or "").strip() if context is not None else ""
        locked_story_intro = str((context or {}).get("locked_story_intro_text") or "").strip() if context is not None else ""
        independent_movie_ending = bool((context or {}).get("independent_movie_ending")) if context is not None else False
        tv_ending = bool((context or {}).get("tv_ending")) if context is not None else False
        if independent_movie_ending:
            ending_system_rule = (
                "电影专用结尾由软件后置子任务独立生成；当前正文阶段禁止输出“故事到这里就结束了”、豆瓣评分、祝福、互动问题和固定收尾。"
            )
        elif tv_ending:
            ending_system_rule = (
                "电视剧专用结尾由软件后置子任务独立生成；当前正文阶段必须写到原稿最后剧情状态，禁止提前输出总结升华、固定收尾、下一集钩子或后续剧情。"
            )
        elif supplement_ending:
            ending_system_rule = "结尾结构清单只允许作为内部写作框架，禁止输出步骤名、任务词、方括号总结句。"
        else:
            ending_system_rule = "用户未勾选补结尾时，禁止新增结尾八步结构、豆瓣评分、祝福、互动问题和固定收尾，只按原稿结尾原位降重。"
        if locked_opening:
            locked_intro_rule = (
                f"软件会在锁定开头后固定拼接起讲承接语“{locked_story_intro}”；当前正文禁止重复这句或另写起讲承接语，第一句直接进入正文第一场戏。"
                if locked_story_intro
                else "第一句必须自然承接锁定开头，进入起讲承接语或正文第一场戏。"
            )
            opening_system_rule = (
                "补开头已由软件独立生成并锁定；当前只生成开头之后的剧情正文。"
                "禁止重写、复述、替换或再次输出锁定开头，禁止再写“前一秒/下一秒”“问题来了”“大家好，我是”“接下来让我们深度分析”。"
                f"{locked_intro_rule}"
            )
        elif supplement_opening:
            opening_system_rule = (
                "用户已勾选补开头，本次仍然一次性生成完整成稿。"
                "输出前必须先按用户/软件提示词通读原稿全文，学习对标稿或学习库的开头结构，再用用户提示词里的【补开头首场戏锚点】锁定第一镜和第一句。"
                "首场戏锚点只限制第一句落点，不替代原稿全文；禁止把正文后半段主题、历史背景、结局或其他未在首场出现的答案式主线提前写进第一句。"
                f"开头约{opening_target}字，控制在{opening_min}-{opening_max}字；第一句或前两句必须围绕首场戏提出具体问题并留下悬念，不能先报片名、不能先打招呼。"
                "开头后半段需要自然带出署名和片名并接回第一场戏，禁止强制套固定自我介绍或固定过渡句。"
                "过渡句后必须自然接入正文第一场戏。"
            )
        else:
            opening_system_rule = (
                "用户未勾选补开头时，禁止新增爆款开头、悬念问句、起讲承接语和对白前置；"
                "开头只按原稿第一处剧情原位降重。"
            )
        if supplement_opening and not locked_opening:
            opening_system_rule += "如果上文出现固定150-180字旧口径，本次忽略，以当前动态范围为准；字数修复和二次压缩也不能删除或替换首场戏开头。"
        system = (
            "你是资深影视解说爆款改写撰稿人。必须先在内部提取每一行的剧情事实与对白证据，再按原稿行序和小拍点生成完整成稿；不要输出中间计划。"
            "完整剧情覆盖是最高优先级，必须从原稿开头承接到片尾结局，不能只写摘要、开头、结尾或影评总结。"
            "正文主体必须按原稿行序逐行 / 小拍点推进，不能先概括剧情再补对白，不能把后文对白或决定提前讲完。"
            "除原片对白外，普通解说必须重写句子骨架和叙述角度，但对应的剧情信息必须停留在原稿同一位置附近，不能贴原文做同义词替换。"
            "最终输出必须使用中文正文，禁止输出英文分析、Looking at the original、Analysis、Reasoning、思考过程或审稿说明。"
            "相似度只用于成稿后的重复风险检查，不是写作目标；禁止为了追风险值扩写、绕写或新增无关表达。"
            "剧情完整度、原文案对白占比一致、洗稿降重、语义增量占比 20%-22% 是同级交付硬目标，增量最低不得低于 20%；剧情复述和人物对白都不算增量。"
            "增量必须短、碎、轻，作为隐性口播判断融进正文，禁止在成稿里输出 [增量]、增量类型标签或加粗符号，"
            f"不能紧贴任何角色对白行；对白格式为方括号角色名后直接接内容，不输出“台词/对白”两个字；对白不能计入增量占比。"
            "必须先在内部统计原文案真实角色对白占比，并让成稿真实对白占比与原文案一致，不能减少也不能额外增加不存在的原片对白。"
            "连续角色对白块必须整块原样连续输出，不能拆开、改写、插解释，也不能先用旁白复述台词内容再重复输出对白行。"
            f"{ending_system_rule}"
            f"{opening_system_rule}"
            "排版必须自然口播一句一行，不能短词组拆行，不能使用顿号堆叠和三连标签句。"
            "必须保留原稿叙事颗粒度，不能把多个镜头、动作拍点或情绪变化压成一句概述。"
            "文案必须在首稿里自带真人口播感，有判断、有停顿、有情绪反应，但不油、不端、不套模板；"
            "输出前必须在内部自检相似度、语义增量占比、结尾结构、剧情完整度和格式；自检增量时必须排除剧情复述和所有对白；如果内部判断不达标，先在同一次回答里修正文稿，再输出完整最终稿，不要输出自检过程。"
            "除 [角色名] 原声对白行外，解说文案不能出现阿拉伯数字，必须写成中文口播数字。"
            f"{self.get_ai_script_compliance_rule()}"
            "只输出可直接用于口播的完整正文，并在正文最后追加软件内部统计块。"
        )
        if context is not None:
            if not bool((context or {}).get("supplement_opening")) and not locked_opening:
                system += (
                    "最高优先级补充：用户未勾选补开头，本次禁止新增、重构、抽取、挪动或风格化开头，"
                    "禁止套开头钩子，禁止新增起讲承接语，只按原稿开头原位洗稿。"
                )
            if bool((context or {}).get("independent_movie_ending")):
                system += (
                    "最高优先级补充：用户已勾选补结尾，但电影专用结尾会在正文后由软件单独生成。"
                    "当前正文阶段禁止新增固定电影结尾、豆瓣评分、祝福、二选一互动或固定收尾。"
                )
            elif bool((context or {}).get("tv_ending")):
                system += (
                    "最高优先级补充：用户已勾选电视剧专用结尾，结尾会在正文后由软件单独生成。"
                    "当前正文阶段必须写到原稿最后剧情状态，禁止省略末段，禁止提前写电视剧总结、固定收尾或下一集钩子。"
                )
            elif not bool((context or {}).get("supplement_ending")):
                system += (
                    "最高优先级补充：用户未勾选补结尾，本次禁止新增、重构或套固定结尾，"
                    "禁止添加豆瓣评分、祝福、二选一互动问题或固定收尾，只按原稿结尾原位洗稿。"
                )
        system += "\n" + build_agent_task_contract_block(
            context or {},
            AgentComponent.WASH,
            user_instruction=prompt,
        )
        continuity_block = self.build_wash_project_continuity_block(source_text, context)
        if continuity_block:
            system += "\n" + continuity_block
        system += "\n" + build_agent_quality_protocol_block()
        if hasattr(self, "append_global_skill_to_system"):
            system = self.append_global_skill_to_system(system, mode="wash", user_text=prompt)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        call_kwargs = {
            "temperature": self.get_wash_full_temperature(stage, selected_model),
            "max_tokens": self.get_wash_full_max_tokens(stage, source_text, context=context),
            "model": selected_model,
        }
        if stage in {"full", "line_structure_repair"}:
            call_kwargs["task_kind"] = "wash_full"
        elif stage in {"similarity_repair", "length_repair"}:
            call_kwargs["task_kind"] = "wash_repair"
        if stage in {"full", "line_structure_repair", "similarity_repair", "length_repair"}:
            try:
                _source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
                target_chars = int((context or {}).get("target_chars") or round((target_min + target_max) / 2))
                length_contract = build_output_length_contract(
                    target_chars=target_chars,
                    min_chars=target_min,
                    max_chars=target_max,
                    task_kind=call_kwargs.get("task_kind") or "wash_repair",
                    source="wash",
                )
            except Exception:
                length_contract = None
            if length_contract:
                call_kwargs["output_length_contract"] = length_contract.to_dict()
        try:
            if on_delta:
                def stream_delta(_piece, full_text):
                    partial = strip_incomplete_script_metrics_block(self.clean_wash_ai_result(full_text))
                    if not partial:
                        return True
                    return on_delta(partial)

                try:
                    response = AIManager(api).chat_stream(
                        messages,
                        retries=1,
                        retry_delays=(2.0,),
                        on_delta=stream_delta,
                        **call_kwargs,
                    )
                except Exception as stream_error:
                    if hasattr(self, "append_backend_log"):
                        self.append_backend_log(
                            f"爆款洗稿实时瀑布流不可用，已切换普通返回：{str(stream_error)[:180]}",
                            level="WARN",
                        )
                    response = AIManager(api).chat(
                        messages,
                        retries=2,
                        retry_delays=(2.0, 5.0),
                        **call_kwargs,
                    )
            else:
                response = AIManager(api).chat(
                    messages,
                    retries=2,
                    retry_delays=(2.0, 5.0),
                    **call_kwargs,
                )
        except AITransientError as error:
            raise AITransientError(f"爆款洗稿 {stage} 阶段连接不稳定，已自动重试仍失败：{error}") from error
        result = self.clean_wash_ai_result(api.extract_text(response))
        result, metrics = split_script_metrics_block(result)
        if stage == "full":
            self.wash_full_last_metrics = dict(metrics or {})
        elif metrics and stage in {"line_structure_repair", "similarity_repair", "length_repair"}:
            merged_metrics = dict(getattr(self, "wash_full_last_metrics", {}) or {})
            merged_metrics.update(metrics)
            self.wash_full_last_metrics = merged_metrics
        result = self.normalize_wash_full_dialogue_format(result)
        result = self.normalize_wash_full_pseudo_dialogue_markers(result, source_text)
        result = self.normalize_movie_rating_claims(result, rating_context)
        result = self.normalize_increment_blocks_away_from_dialogue(
            self.normalize_wash_increment_line_breaks(result)
        )
        result = self.strip_increment_labels_for_display(result)
        result = self.repair_wash_full_dialogue_blocks_locally(source_text, result)
        result = self.repair_wash_full_dialogue_repetition_locally(source_text, result)
        if hasattr(self, "normalize_wash_natural_sentence_lines"):
            result = self.normalize_wash_natural_sentence_lines(result)
        if not result:
            raise RuntimeError("AI 接口有响应，但没有返回爆款洗稿成稿内容。")
        return result

    def run_wash_full_generation(self, api, task_id, rewritten_text, selected_model, context, original_opening):
        context["wash_selected_model"] = self.normalize_wash_model_name(selected_model)
        self.wash_full_last_metrics = {}
        prompt = self.build_wash_full_prompt(rewritten_text, original_opening, context)

        def full_delta(partial):
            if self.is_wash_task_cancelled(task_id):
                return False
            display_text = partial
            locked_opening = str((context or {}).get("locked_opening_text") or "").strip()
            locked_story_intro = str((context or {}).get("locked_story_intro_text") or "").strip()
            if locked_opening:
                display_text = compose_opening_body(
                    original_opening,
                    locked_opening,
                    partial,
                    intro_text=locked_story_intro,
                )
            self.after(
                0,
                lambda text=display_text, task_id=task_id: None
                if self.is_wash_task_cancelled(task_id)
                else self.publish_wash_partial_output(task_id, text),
            )
            return True

        result = self.call_wash_full_ai_step(
            api,
            "full",
            prompt,
            selected_model,
            rewritten_text,
            rating_context=context.get("rating_context"),
            on_delta=full_delta,
            context=context,
        )
        if self.wash_full_opening_has_unanchored_theme_leak(result, rewritten_text, context):
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    "爆款洗稿开头跑偏：检测到首场戏未出现的后文主线被提前写入开头，正在只重写补开头段。",
                    level="WARN",
                )
            result, _fixed_opening = self.repair_wash_full_opening_leak_if_needed(
                api,
                result,
                rewritten_text,
                context=context,
                selected_model=selected_model,
            )
        structure_issue = self.get_wash_full_line_structure_issue(rewritten_text, result)
        if structure_issue:
            if hasattr(self, "schedule_wash_stage_status"):
                self.schedule_wash_stage_status(task_id, "正文结构未通过，正在按逐行改写修复")
            result, _fixed_structure, _issue = self.repair_wash_full_line_structure_if_needed(
                api,
                result,
                rewritten_text,
                selected_model,
                context=context,
            )
        return result

    def get_wash_full_length_repair_action(self, text, context=None):
        _source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
        if target_min <= 0 or target_max <= 0:
            return "", 0, target_min, target_max
        current_chars = self.count_wash_text_chars(text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(text or "")))
        if current_chars < target_min:
            return "expand", current_chars, target_min, target_max
        if current_chars > target_max:
            return "shrink", current_chars, target_min, target_max
        return "", current_chars, target_min, target_max

    def get_wash_full_protected_dialogue_lines(self, text):
        clean, _metrics = split_script_metrics_block(str(text or ""))
        protected = []
        for raw_line in clean.splitlines():
            canonical = self.get_wash_full_canonical_dialogue_line(raw_line)
            if canonical:
                protected.append(canonical)
        return protected

    def get_wash_full_canonical_dialogue_line(self, line):
        blocked_prefixes = ("增量", "系统", "备注", "旁白", "解说", "作者", "博主", "主播")
        text = str(line or "").strip()
        match = re.match(r"^\[([^\]\r\n]{1,32})\]\s*(\S.*)$", text)
        if not match:
            return ""
        role, body = match.groups()
        if hasattr(self, "strip_dialogue_marker_word"):
            role = self.strip_dialogue_marker_word(role)
        else:
            role = str(role or "").strip()
        role_key = re.sub(r"\s+", "", str(role or ""))
        if not role_key or any(role_key.startswith(prefix) for prefix in blocked_prefixes):
            return ""
        return re.sub(r"\s+", "", f"[{role_key}]{body}")

    def get_wash_full_dialogue_body_key(self, canonical_line):
        body = re.sub(r"^\[[^\]\r\n]{1,32}\]", "", str(canonical_line or ""))
        body = re.sub(r"[^\w\u4e00-\u9fff]", "", body)
        return re.sub(r"\s+", "", body)

    def get_wash_full_protected_dialogue_blocks(self, text):
        clean, _metrics = split_script_metrics_block(str(text or ""))
        blocks = []
        current = []
        for raw_line in clean.splitlines():
            canonical = self.get_wash_full_canonical_dialogue_line(raw_line)
            if canonical:
                current.append(canonical)
                continue
            if current:
                blocks.append(current)
                current = []
        if current:
            blocks.append(current)
        return blocks

    def get_wash_full_protected_dialogue_raw_blocks(self, text):
        clean, _metrics = split_script_metrics_block(str(text or ""))
        blocks = []
        current = []
        for raw_line in clean.splitlines():
            line = str(raw_line or "").strip()
            canonical = self.get_wash_full_canonical_dialogue_line(line)
            if canonical:
                current.append(line)
                continue
            if current:
                blocks.append(current)
                current = []
        if current:
            blocks.append(current)
        return blocks

    def repair_wash_full_dialogue_blocks_locally(self, source_text, result_text):
        source_blocks = self.get_wash_full_protected_dialogue_raw_blocks(source_text)
        if not source_blocks:
            return str(result_text or "").strip()
        current = str(result_text or "").strip()
        if self.wash_full_dialogue_blocks_preserved(source_text, current):
            return current

        lines = [line for line in current.splitlines()]
        output = []
        cursor = 0
        source_index = 0
        while cursor < len(lines):
            line = lines[cursor]
            if not self.get_wash_full_canonical_dialogue_line(line):
                output.append(line)
                cursor += 1
                continue

            span_end = cursor + 1
            while span_end < len(lines) and self.get_wash_full_canonical_dialogue_line(lines[span_end]):
                span_end += 1
            if source_index < len(source_blocks):
                output.extend(source_blocks[source_index])
                source_index += 1
            cursor = span_end

        while source_index < len(source_blocks):
            if output and str(output[-1] or "").strip():
                output.append("")
            output.extend(source_blocks[source_index])
            source_index += 1

        repaired = "\n".join(line for line in output if str(line or "").strip()).strip()
        return repaired if self.wash_full_dialogue_blocks_preserved(source_text, repaired) else current

    def remove_wash_full_dialogue_phrase_from_narration(self, line, body):
        text = str(line or "").strip()
        body = str(body or "").strip()
        if not text or not body or body not in text:
            return text
        escaped = re.escape(body)
        replacements = (
            (rf"(?:连声|直接|开口|当场)?质问{escaped}", "质问"),
            (rf"(?:一脸认真地|直接|张口|转头|又)?问{escaped}", "问起这件事"),
            (rf"(?:又)?提出{escaped}", "提出这个要求"),
            (rf"(?:又)?说{escaped}", "开口"),
        )
        for pattern, replacement in replacements:
            text = re.sub(pattern, replacement, text)
        text = text.replace(body, "")
        text = re.sub(r"(问起这件事|提出这个要求|质问|开口)(?:[，,]\s*){2,}", r"\1，", text)
        text = re.sub(r"[，,]{2,}", "，", text)
        text = re.sub(r"([。！？!?；;])([，,])", r"\1", text)
        text = re.sub(r"([，,])([。！？!?；;])", r"\2", text)
        text = re.sub(r"\s+", "", text)
        return text.strip("，,、；; ")

    def repair_wash_full_dialogue_repetition_locally(self, source_text, result_text):
        current = str(result_text or "").strip()
        expected_blocks = self.get_wash_full_protected_dialogue_blocks(source_text)
        if not expected_blocks or not current:
            return current
        lines = [line for line in current.splitlines()]
        cursor = 0
        changed = False
        for block in expected_blocks:
            rows = [
                (index, str(line or "").strip(), self.get_wash_full_canonical_dialogue_line(line))
                for index, line in enumerate(lines)
                if str(line or "").strip()
            ]
            found = self.find_wash_full_dialogue_block_position(
                [(line, canonical) for _index, line, canonical in rows],
                block,
                cursor,
            )
            if found < 0:
                break
            source_line_index = rows[found][0]
            window_start = max(0, source_line_index - 4)
            bodies = [self.get_wash_full_dialogue_body_key(canonical) for canonical in block]
            for line_index in range(window_start, source_line_index):
                if self.get_wash_full_canonical_dialogue_line(lines[line_index]):
                    continue
                repaired_line = str(lines[line_index] or "")
                for body in bodies:
                    if len(body) >= 4:
                        repaired_line = self.remove_wash_full_dialogue_phrase_from_narration(repaired_line, body)
                if repaired_line.strip() != str(lines[line_index] or "").strip():
                    lines[line_index] = repaired_line
                    changed = True
            cursor = found + len(block)
        if not changed:
            return current
        repaired = "\n".join(line for line in lines if str(line or "").strip()).strip()
        return repaired if self.wash_full_dialogue_blocks_preserved(source_text, repaired) else current

    def get_wash_full_nonempty_line_canonicals(self, text):
        clean, _metrics = split_script_metrics_block(str(text or ""))
        rows = []
        for raw_line in clean.splitlines():
            line = str(raw_line or "").strip()
            if not line:
                continue
            rows.append((line, self.get_wash_full_canonical_dialogue_line(line)))
        return rows

    def find_wash_full_dialogue_block_position(self, rows, block, start=0):
        if not block:
            return -1
        limit = len(rows) - len(block) + 1
        for index in range(max(0, int(start or 0)), max(limit, 0)):
            matched = True
            for offset, expected in enumerate(block):
                if rows[index + offset][1] != expected:
                    matched = False
                    break
            if matched:
                return index
        return -1

    def wash_full_dialogue_blocks_preserved(self, before_text, after_text):
        expected_blocks = self.get_wash_full_protected_dialogue_blocks(before_text)
        if not expected_blocks:
            return True
        rows = self.get_wash_full_nonempty_line_canonicals(after_text)
        cursor = 0
        for block in expected_blocks:
            found = self.find_wash_full_dialogue_block_position(rows, block, cursor)
            if found < 0:
                return False
            cursor = found + len(block)
        return True

    def get_wash_full_dialogue_overflow_issue(self, source_text, result_text):
        expected = {}
        for line in self.get_wash_full_protected_dialogue_lines(source_text):
            expected[line] = expected.get(line, 0) + 1
        if not expected:
            return ""
        actual = {}
        for line in self.get_wash_full_protected_dialogue_lines(result_text):
            actual[line] = actual.get(line, 0) + 1
        extras = []
        for line, count in actual.items():
            allowed = expected.get(line, 0)
            if count > allowed:
                body = self.get_wash_full_dialogue_body_key(line) or line
                extras.append((body, count - allowed))
        if not extras:
            return ""
        body, extra_count = extras[0]
        if body:
            return f"真实对白重复输出或新增：{body} 多出 {extra_count} 次"
        return "真实对白重复输出或新增"

    def get_wash_full_dialogue_repetition_issue(self, source_text, result_text):
        expected_blocks = self.get_wash_full_protected_dialogue_blocks(source_text)
        if not expected_blocks:
            return ""
        rows = self.get_wash_full_nonempty_line_canonicals(result_text)
        cursor = 0
        for block in expected_blocks:
            found = self.find_wash_full_dialogue_block_position(rows, block, cursor)
            if found < 0:
                return "真实对白块缺失、被拆开或顺序被改动"
            window_start = max(0, found - 4)
            before_text = "".join(
                re.sub(r"[^\w\u4e00-\u9fff]", "", rows[index][0])
                for index in range(window_start, found)
                if not rows[index][1]
            )
            for canonical in block:
                body = self.get_wash_full_dialogue_body_key(canonical)
                if len(body) >= 4 and body in before_text:
                    return f"对白内容被旁白提前复述后又重复输出：{body}"
            cursor = found + len(block)
        return ""

    def get_wash_full_dialogue_ratio_issue(self, source_text, result_text, context=None):
        if not str(source_text or "").strip() or not str(result_text or "").strip():
            return ""
        if not self.wash_full_dialogue_blocks_preserved(source_text, result_text):
            return "真实对白块缺失、被拆开或顺序被改动"
        overflow_issue = self.get_wash_full_dialogue_overflow_issue(source_text, result_text)
        if overflow_issue:
            return overflow_issue
        repetition_issue = self.get_wash_full_dialogue_repetition_issue(source_text, result_text)
        if repetition_issue:
            return repetition_issue
        source_ratio = self.estimate_wash_dialogue_ratio_from_text(source_text) if hasattr(self, "estimate_wash_dialogue_ratio_from_text") else None
        result_ratio = self.estimate_wash_dialogue_ratio_from_text(result_text) if hasattr(self, "estimate_wash_dialogue_ratio_from_text") else None
        if source_ratio is None or result_ratio is None:
            return ""
        tolerance = self.get_wash_full_dialogue_ratio_tolerance(context)
        drift = abs(float(result_ratio) - float(source_ratio))
        if drift <= tolerance:
            return ""
        return (
            f"对白占比改变：原稿 {source_ratio:.1f}%，成稿正文 {result_ratio:.1f}%，"
            f"偏差 {drift:.1f} 个百分点，允许不超过 {tolerance:.1f} 个百分点；"
            "只能压缩或补足非对白解说，不得新增、改写或删除真实对白"
        )

    def get_wash_full_tail_after_last_dialogue_lines(self, text):
        rows = self.get_wash_full_nonempty_line_canonicals(text)
        last_dialogue_index = -1
        for index, (_line, canonical) in enumerate(rows):
            if canonical:
                last_dialogue_index = index
        if last_dialogue_index < 0:
            return []
        return [
            line
            for line, canonical in rows[last_dialogue_index + 1:]
            if line and not canonical
        ]

    def get_wash_full_tail_completion_issue(self, source_text, result_text):
        source_tail = self.get_wash_full_tail_after_last_dialogue_lines(source_text)
        if not source_tail:
            return ""
        source_tail_chars = self.count_wash_text_chars("".join(source_tail)) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", "".join(source_tail)))
        if source_tail_chars < 24:
            return ""
        result_tail = self.get_wash_full_tail_after_last_dialogue_lines(result_text)
        result_tail_chars = self.count_wash_text_chars("".join(result_tail)) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", "".join(result_tail)))
        min_tail_chars = max(18, int(source_tail_chars * 0.35))
        if result_tail_chars < min_tail_chars:
            return f"结尾剧情收束不足：最后对白后原稿还有约 {source_tail_chars} 字剧情，成稿只保留约 {result_tail_chars} 字"
        last_line = str(result_tail[-1] if result_tail else "").strip()
        if 0 < len(last_line) <= 12 and not re.search(r"(结束|收住|落幕|序幕|开始|完成|结束了|拉开)", last_line):
            return "结尾剧情收束不足：最后一句像半截句，没有把原稿结尾讲完整"
        return ""

    def replace_wash_full_tail_after_last_dialogue(self, text, new_tail):
        lines = [line for line in str(text or "").splitlines()]
        last_dialogue_index = -1
        for index, line in enumerate(lines):
            if self.get_wash_full_canonical_dialogue_line(line):
                last_dialogue_index = index
        tail = str(new_tail or "").strip()
        if last_dialogue_index < 0 or not tail:
            return str(text or "").strip()
        prefix = "\n".join(line for line in lines[:last_dialogue_index + 1] if str(line or "").strip()).strip()
        return f"{prefix}\n\n{tail}".strip()

    def build_wash_full_local_tail_from_source(self, source_text):
        source_tail = self.get_wash_full_tail_after_last_dialogue_lines(source_text)
        if not source_tail:
            return ""
        # Factual completeness beats local paraphrasing here. Reusing the
        # current project's own tail is safer than inventing a generic ending.
        return "\n".join(str(line or "").strip() for line in source_tail if str(line or "").strip()).strip()

    def build_wash_full_local_padding_lines(self, missing_chars, missing_lines=0, max_chars=None):
        # Never pad a movie script with project-agnostic semantic sentences.
        # Missing length remains a quality warning for the model/user to fix.
        return ""

    def repair_wash_full_local_completion_if_needed(self, source_text, result_text, context=None):
        current = str(result_text or "").strip()
        if not current:
            return current, False
        changed = False
        if self.get_wash_full_tail_completion_issue(source_text, current):
            tail = self.build_wash_full_local_tail_from_source(source_text)
            if tail:
                current = self.replace_wash_full_tail_after_last_dialogue(current, tail)
                changed = True

        _source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
        current_chars = self.count_wash_text_chars(current) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", current))
        min_lines = self.get_wash_full_min_output_lines(source_text)
        current_lines = self.count_wash_full_nonempty_lines(current)
        missing_chars = max(0, int(target_min or 0) - current_chars)
        missing_lines = max(0, int(min_lines or 0) - current_lines)
        if (missing_chars > 1 or missing_lines > 0) and (not target_max or current_chars < int(target_max)):
            max_padding_chars = 0
            if target_max:
                max_padding_chars = max(0, int(target_max) - current_chars)
            padding = self.build_wash_full_local_padding_lines(missing_chars, missing_lines, max_chars=max_padding_chars)
            if padding:
                current = f"{current.rstrip()}\n{padding}".strip()
                changed = True

        if hasattr(self, "normalize_wash_natural_sentence_lines"):
            current = self.normalize_wash_natural_sentence_lines(current)
        current = self.repair_wash_full_dialogue_blocks_locally(source_text, current)
        current = self.repair_wash_full_dialogue_repetition_locally(source_text, current)
        return current, changed

    def get_wash_full_line_structure_issue(self, source_text, result_text):
        if not self.wash_full_dialogue_blocks_preserved(source_text, result_text):
            return "真实对白块没有按原稿连续、原样、顺序保留"
        overflow_issue = self.get_wash_full_dialogue_overflow_issue(source_text, result_text)
        if overflow_issue:
            return overflow_issue
        repetition_issue = self.get_wash_full_dialogue_repetition_issue(source_text, result_text)
        if repetition_issue:
            return repetition_issue
        tail_issue = self.get_wash_full_tail_completion_issue(source_text, result_text)
        if tail_issue:
            return tail_issue
        density_issue = self.get_wash_full_density_issue(source_text, result_text)
        if density_issue:
            return density_issue
        return ""

    def build_wash_full_line_structure_repair_prompt(self, source_text, current_text, issue, context=None):
        line_contract = self.build_wash_full_line_rewrite_contract(source_text)
        metrics_instruction = self.build_wash_full_metrics_instruction()
        target_note = ""
        try:
            _source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
            if target_min and target_max:
                target_note = f"- 字数仍尽量落在 {target_min}-{target_max} 字；但不能为了控字数删对白、漏拍点或把剧情压成摘要。\n"
        except Exception:
            target_note = ""
        return f"""请只修复“正文结构问题”，输出完整修复后的爆款洗稿正文和软件内部统计块，不要输出解释、标题或清单。

当前被软件拒收的原因：
{issue}

修复目标：
- 按原稿从上到下逐行 / 小拍点改写，补回被压缩、跳过或提前概括的剧情拍点。
- 真实 [角色名]对白必须从原稿中原样复制，连续对白块必须整块连续出现，不能改字、不能拆开、不能插解说。
- 已经保留的对白不要再用旁白提前复述一遍；如果对白前的旁白写了台词原句，要删掉或改成动作/反应承接。
- 增量只解释当前普通解说句，不能吞掉下一行剧情，不能紧贴对白块前后。
{target_note}- 不新增原稿没有的人物、事件、台词、结局、评分或危险细节。
- 保持口播一句一行，像真人解说，不要写成分析报告。

{line_contract}

{metrics_instruction}

原始 TXT 原稿：
{source_text}

当前被拒收成稿：
{current_text}"""

    def repair_wash_full_line_structure_if_needed(self, api, result_text, source_text, selected_model, context=None):
        issue = self.get_wash_full_line_structure_issue(source_text, result_text)
        if not issue:
            return str(result_text or "").strip(), False, ""
        if hasattr(self, "append_backend_log"):
            self.append_backend_log(f"爆款洗稿正文结构拒收：{issue}，正在按逐行改写规则修复。", level="WARN")
        prompt = self.build_wash_full_line_structure_repair_prompt(source_text, result_text, issue, context)
        try:
            repaired = self.call_wash_full_ai_step(
                api,
                "line_structure_repair",
                prompt,
                selected_model,
                source_text,
                rating_context=(context or {}).get("rating_context"),
                context=context,
            )
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"爆款洗稿正文结构自动修复失败，保留首稿并提示检查：{redact_ai_secret(str(error))[:160]}",
                    level="WARN",
                )
            return str(result_text or "").strip(), False, issue
        repaired = str(repaired or "").strip()
        if not repaired:
            return str(result_text or "").strip(), False, issue
        repaired_issue = self.get_wash_full_line_structure_issue(source_text, repaired)
        if repaired_issue:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"爆款洗稿正文结构修复仍未通过，保留首稿并提示检查：{repaired_issue}",
                    level="WARN",
                )
            return str(result_text or "").strip(), False, issue
        return repaired, True, issue

    def get_wash_full_similarity_value(self, source_text, result_text):
        if not hasattr(self, "calculate_wash_similarity"):
            return None
        try:
            value = self.calculate_wash_similarity(source_text, result_text)
            if value is None:
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    def get_wash_full_similarity_issue(self, source_text, result_text):
        value = self.get_wash_full_similarity_value(source_text, result_text)
        if value is None:
            return ""
        limit = self.get_wash_full_similarity_limit()
        if value < limit:
            return ""
        healthy = self.get_wash_full_similarity_healthy_range_text()
        return f"相似度过高：当前 {value:.1f}%，标准必须低于 {limit:.1f}%，健康区 {healthy}"

    def get_wash_full_local_similarity_rewrite_rules(self):
        return []

    def repair_wash_full_local_similarity_hotspots_if_needed(self, source_text, result_text, context=None):
        current = str(result_text or "").strip()
        if not current or not self.get_wash_full_similarity_issue(source_text, current):
            return current, False
        original_similarity = self.get_wash_full_similarity_value(source_text, current)
        changed = False
        output = []
        for raw_line in current.splitlines():
            line = str(raw_line or "")
            if self.get_wash_full_canonical_dialogue_line(line):
                output.append(line)
                continue
            rewritten = line
            for before, after in self.get_wash_full_local_similarity_rewrite_rules():
                if before in rewritten:
                    rewritten = rewritten.replace(before, after)
            if rewritten != line:
                changed = True
            output.append(rewritten)
        if not changed:
            return current, False
        repaired = "\n".join(line for line in output if str(line or "").strip()).strip()
        if hasattr(self, "normalize_wash_natural_sentence_lines"):
            repaired = self.normalize_wash_natural_sentence_lines(repaired)
        repaired = self.repair_wash_full_dialogue_blocks_locally(source_text, repaired)
        repaired = self.repair_wash_full_dialogue_repetition_locally(source_text, repaired)
        if self.get_wash_full_line_structure_issue(source_text, repaired):
            return current, False
        if self.get_wash_full_length_issue(repaired, context):
            local_shrunk, did_shrink = self.repair_wash_full_local_overlength_if_needed(source_text, repaired, context)
            if did_shrink:
                repaired = local_shrunk
        if self.get_wash_full_final_quality_issue(source_text, repaired, context):
            return current, False
        repaired_similarity = self.get_wash_full_similarity_value(source_text, repaired)
        if original_similarity is not None and repaired_similarity is not None and repaired_similarity >= original_similarity:
            return current, False
        return repaired, True

    def get_wash_full_final_quality_issue(self, source_text, result_text, context=None):
        issues = []
        structure_issue = self.get_wash_full_line_structure_issue(source_text, result_text)
        if structure_issue:
            issues.append(structure_issue)
        length_issue = self.get_wash_full_length_issue(result_text, context)
        if length_issue:
            issues.append(length_issue)
        dialogue_issue = self.get_wash_full_dialogue_ratio_issue(source_text, result_text, context)
        if dialogue_issue:
            issues.append(dialogue_issue)
        similarity_issue = self.get_wash_full_similarity_issue(source_text, result_text)
        if similarity_issue:
            issues.append(similarity_issue)
        return "；".join(issue for issue in issues if issue)

    def build_wash_full_similarity_repair_prompt(self, source_text, current_text, context=None, issue="", attempt=1):
        source_lines = self.count_wash_full_nonempty_lines(source_text)
        current_lines = self.count_wash_full_nonempty_lines(current_text)
        min_lines = self.get_wash_full_min_output_lines(source_text)
        similarity = self.get_wash_full_similarity_value(source_text, current_text)
        similarity_text = f"{similarity:.1f}%" if similarity is not None else "未获取"
        line_contract = self.build_wash_full_line_rewrite_contract(source_text)
        storybeat_contract = self.build_wash_full_storybeat_contract()
        metrics_instruction = self.build_wash_full_metrics_instruction()
        hotspot_contract = self.build_wash_full_similarity_hotspot_contract(source_text, current_text)
        density_note = ""
        if min_lines > 0:
            density_note = (
                f"- 原稿非空行约 {source_lines} 行，当前成稿约 {current_lines} 行；"
                f"修复后非空行数至少接近 {min_lines} 行。可以自然合并碎拍点，但不能把后半段剧情剪掉或压成梗概。\n"
            )
        target_note = ""
        try:
            _source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
            if target_min and target_max:
                target_note = f"- 字数仍尽量落在 {target_min}-{target_max} 字；但剧情完整和对白保护优先于机械压字数。\n"
        except Exception:
            target_note = ""
        retry_note = ""
        if attempt > 1:
            retry_note = "- 上一次修复仍未完全过本地硬验收，这次必须逐行补齐缺失拍点，并进一步改掉普通解说的原文句式。\n"
        return f"""请只做“相似度 / 剧情完整度出口修复”，输出完整修复后的爆款洗稿正文和软件内部统计块，不要输出解释、标题或清单。

当前被软件拒收的原因：
{issue}

当前本地相似度：{similarity_text}
硬标准：相似度必须低于 {self.get_wash_full_similarity_limit():.1f}%，健康区 {self.get_wash_full_similarity_healthy_range_text()}。

修复硬规则：
- 不允许删剧情、不允许删后半段、不允许缩成剧情梗概；如果当前成稿漏了后面的剧情，必须按原稿顺序补回来。
- 降低相似度只能靠普通解说换句式、换表达骨架、换切入角度、换承接方式；不能靠删除拍点、删除对白、打乱顺序或把故事剪短。
- 真实 [角色名]对白必须从原稿中原样复制，连续对白块必须整块连续出现，不能改字、不能拆开、不能插解说。
- 普通解说要覆盖原稿每个关键动作、情绪变化、人物决定、场景切换、信息揭露和结局交代；每个拍点必须在相同位置附近有对应表达。
- 已经保留的对白不要再用旁白提前复述一遍；对白前后的普通解说只写动作、反应和局势变化。
- 增量只能轻量解释当前剧情事实，不能吞掉下一行剧情，不能集中堆在开头或结尾。
{density_note}{target_note}{retry_note}- 不新增原稿没有的人物、事件、台词、结局、评分或危险细节。
- 保持口播一句一行，像真人解说，不要写成分析报告。

{hotspot_contract}

{storybeat_contract}

{line_contract}

{metrics_instruction}

原始 TXT 原稿：
{source_text}

当前被拒收成稿：
{current_text}"""

    def repair_wash_full_similarity_if_needed(self, api, task_id, source_text, current_text, selected_model, context=None):
        original_text = str(current_text or "").strip()
        issue = self.get_wash_full_final_quality_issue(source_text, original_text, context)
        if not issue:
            return original_text, False, ""
        if hasattr(self, "schedule_wash_stage_status"):
            self.schedule_wash_stage_status(task_id, "相似度/剧情完整度未达标，正在自动修复普通解说")
        if hasattr(self, "append_backend_log"):
            self.append_backend_log(f"爆款洗稿最终出口拒收：{issue}，正在按剧情完整和普通解说降重规则修复。", level="WARN")

        best_text = original_text
        best_structure_issue = self.get_wash_full_line_structure_issue(source_text, best_text)
        best_similarity = self.get_wash_full_similarity_value(source_text, best_text)
        best_length_distance = self.get_wash_full_length_distance(best_text, context)
        original_issue = issue
        for attempt in (1, 2):
            prompt = self.build_wash_full_similarity_repair_prompt(
                source_text,
                best_text,
                context=context,
                issue=issue,
                attempt=attempt,
            )
            try:
                repaired = self.call_wash_full_ai_step(
                    api,
                    "similarity_repair",
                    prompt,
                    selected_model,
                    source_text,
                    rating_context=(context or {}).get("rating_context"),
                    context=context,
                )
            except Exception as error:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"爆款洗稿相似度/剧情完整度自动修复失败，保留当前预览：{redact_ai_secret(str(error))[:160]}",
                        level="WARN",
                    )
                break

            repaired = str(repaired or "").strip()
            if not repaired:
                continue
            repaired = self.restore_wash_full_supplement_opening(original_text, repaired, context)
            repaired = self.repair_wash_full_dialogue_blocks_locally(source_text, repaired)
            repaired = self.repair_wash_full_dialogue_repetition_locally(source_text, repaired)
            if hasattr(self, "normalize_wash_natural_sentence_lines"):
                repaired = self.normalize_wash_natural_sentence_lines(repaired)
            if not self.wash_full_dialogue_blocks_preserved(source_text, repaired):
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        "爆款洗稿相似度修复被拒收：AI 修改、删除或打散了受保护对白块。",
                        level="WARN",
                    )
                continue
            if bool((context or {}).get("supplement_opening")) and not self.wash_full_supplement_opening_preserved(
                original_text,
                repaired,
                context,
            ):
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        "爆款洗稿相似度修复被拒收：AI 删除或替换了受保护补开头。",
                        level="WARN",
                    )
                continue

            repaired_issue = self.get_wash_full_final_quality_issue(source_text, repaired, context)
            if not repaired_issue:
                return repaired, True, original_issue

            repaired_structure_issue = self.get_wash_full_line_structure_issue(source_text, repaired)
            repaired_similarity = self.get_wash_full_similarity_value(source_text, repaired)
            repaired_length_distance = self.get_wash_full_length_distance(repaired, context)
            better = False
            if repaired_length_distance > max(best_length_distance + 80, 120):
                better = False
            elif best_structure_issue and not repaired_structure_issue:
                better = True
            elif best_structure_issue and repaired_structure_issue:
                better = self.count_wash_full_nonempty_lines(repaired) > self.count_wash_full_nonempty_lines(best_text)
            elif repaired_length_distance < best_length_distance:
                better = True
            elif not repaired_structure_issue and best_similarity is not None and repaired_similarity is not None:
                better = repaired_similarity < best_similarity

            if better:
                best_text = repaired
                best_structure_issue = repaired_structure_issue
                best_similarity = repaired_similarity
                best_length_distance = repaired_length_distance
                issue = repaired_issue
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"爆款洗稿相似度/剧情完整度修复第 {attempt} 次仍未完全通过：{repaired_issue}",
                    level="WARN",
                )

        if best_text != original_text:
            if hasattr(self, "append_backend_log"):
                remaining = self.get_wash_full_final_quality_issue(source_text, best_text, context)
                self.append_backend_log(
                    f"爆款洗稿已采用更完整的修复稿，但仍保留质检提示：{remaining}",
                    level="WARN",
                )
            return best_text, True, original_issue
        local_repaired, did_local_repair = self.repair_wash_full_local_similarity_hotspots_if_needed(
            source_text,
            original_text,
            context,
        )
        if did_local_repair:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log("爆款洗稿已本地重写高相似普通解说热点，未改动受保护对白。", level="INFO")
            return local_repaired, True, original_issue
        return original_text, False, original_issue

    def wash_full_dialogue_lines_preserved(self, before_text, after_text):
        expected_lines = self.get_wash_full_protected_dialogue_lines(before_text)
        if not expected_lines:
            return True
        actual_lines = self.get_wash_full_protected_dialogue_lines(after_text)
        cursor = 0
        for expected in expected_lines:
            while cursor < len(actual_lines) and actual_lines[cursor] != expected:
                cursor += 1
            if cursor >= len(actual_lines):
                return False
            cursor += 1
        return True

    def build_wash_full_length_repair_prompt(self, source_text, current_text, context, action, current_chars, target_min, target_max):
        preferred_chars = int((context or {}).get("target_chars") or round((target_min + target_max) / 2))
        opening_repair_guard = ""
        if bool((context or {}).get("supplement_opening")):
            opening_anchor = self.extract_wash_full_opening_anchor(
                (context or {}).get("wash_original_opening") or source_text
            )
            opening_repair_guard = (
                "- 已勾选补开头：补开头是受保护段，字数修复不能删除、替换或改写开头第一句，"
                "第一句仍必须围绕原稿首场戏；不能为了压缩把开头改成后文主题、历史背景、结局或其他答案式主线。\n"
                "- 如果必须压缩，只压缩正文重复复述、空泛增量、套话转场、背景解释和冗余情绪；不要动补开头首场戏方向。\n"
            )
            if opening_anchor:
                opening_repair_guard += f"- 原稿首场戏锚点：\n{opening_anchor}\n"
        if action == "expand":
            direction = (
                f"当前只有 {current_chars} 字，低于下限 {target_min} 字。请把全文补到 {target_min}-{target_max} 字，"
                f"优先贴近 {preferred_chars} 字。新增内容只能补剧情因果、人物动机、关系压力、选择后果、场景承接和必要口播反应；"
                "必须分散补到原文对应剧情节点，不能堆在开头或结尾，不能加空泛影评、万能感慨、重复转场，也不能编造原稿没有的新剧情。"
            )
        else:
            direction = (
                f"当前有 {current_chars} 字，超过上限 {target_max} 字。请压回 {target_min}-{target_max} 字，"
                f"优先贴近 {preferred_chars} 字。只删重复复述、空泛增量、套话转场、冗余情绪和低信息解释；"
                "不要删主线事件、人物关系变化、关键决定、反转、对白证据和结局交代。"
            )
        metrics_contract = f"""软件内部统计块必须放在正文最后，供软件读取后隐藏；不要写进正文，也不要包成 Markdown 代码块。
只允许输出合法 JSON，比例写 0-100 的数字，不能照抄中文占位词；下面只是格式示例，数值必须替换为本次真实统计。
{METRICS_START}
{{"source_dialogue_ratio": 12.3, "increment_ratio": 21.0, "dialogue_ratio": 12.0, "word_count": {preferred_chars}, "word_count_status": "达标", "summary": "已按目标字数修正"}}
{METRICS_END}"""
        return f"""请只做一次“目标字数定点修正”，输出完整修正后的成稿，不要输出解释、标题或清单；但必须在正文最后追加软件内部统计块。

硬性目标：
- {direction}
- 字数修复只允许做局部增减，不允许重写整篇结构，不允许换开头主题。
{opening_repair_guard}
- 所有以 [角色名] 开头的真实原片对白行都是保护行，必须原样保留，不改写、不删减、不合并、不换顺序；不能为了达标压缩对白。
- 如果对白保护后仍然超过目标，只压缩非对白解说、重复复述、空泛增量和套话，压到可压空间的极限就停止，不要破坏对白。
- 扩写时不允许新增原片不存在的角色对白，只能补剧情因果、人物动机、场景承接和必要口播反应。
- 保持原来的口播风格、人物称呼、方括号对白格式和剧情顺序。
- 保留原稿关键事实，不要新增不存在的人物、死因、反转、评分或结局。
- 允许小范围浮动，但最终必须落在 {target_min}-{target_max} 字内。
{metrics_contract}

原始 TXT 原稿：
{source_text}

当前成稿：
{current_text}"""

    def repair_wash_full_length_if_needed(self, api, task_id, source_text, current_text, selected_model, context):
        action, current_chars, target_min, target_max = self.get_wash_full_length_repair_action(current_text, context)
        if not action:
            return current_text, False
        status = "字数低于目标，正在自动补足到目标区间" if action == "expand" else "字数超出目标，正在自动压缩到目标区间"
        if hasattr(self, "schedule_wash_stage_status"):
            self.schedule_wash_stage_status(task_id, status)
        prompt = self.build_wash_full_length_repair_prompt(
            source_text,
            current_text,
            context,
            action,
            current_chars,
            target_min,
            target_max,
        )
        try:
            repaired = self.call_wash_full_ai_step(
                api,
                "length_repair",
                prompt,
                selected_model,
                source_text,
                rating_context=(context or {}).get("rating_context"),
                context=context,
            )
        except Exception as error:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(f"爆款洗稿目标字数自动修正失败，保留当前成稿：{str(error)[:160]}", level="WARN")
            return current_text, False
        repaired = str(repaired or "").strip()
        if not repaired:
            return current_text, False
        repaired = self.restore_wash_full_supplement_opening(current_text, repaired, context)
        repaired = self.repair_wash_full_dialogue_blocks_locally(source_text, repaired)
        repaired = self.repair_wash_full_dialogue_repetition_locally(source_text, repaired)
        if hasattr(self, "normalize_wash_natural_sentence_lines"):
            repaired = self.normalize_wash_natural_sentence_lines(repaired)
        if action == "shrink" and not self.wash_full_dialogue_lines_preserved(current_text, repaired):
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    "爆款洗稿目标字数自动压缩被拒收：AI 修改或删除了受保护对白，已保留压缩前成稿。",
                    level="WARN",
                )
            return current_text, False
        structure_issue = self.get_wash_full_line_structure_issue(source_text, repaired)
        if structure_issue:
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"爆款洗稿目标字数自动修正被拒收：{structure_issue}，已保留修正前成稿。",
                    level="WARN",
                )
            return current_text, False
        if action == "shrink" and not self.wash_full_supplement_opening_preserved(current_text, repaired, context):
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    "爆款洗稿目标字数自动压缩被拒收：AI 删除或替换了补开头首场戏，已保留压缩前成稿。",
                    level="WARN",
                )
            return current_text, False
        repaired_chars = self.count_wash_text_chars(repaired) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", repaired))
        improved = (
            (action == "expand" and repaired_chars > current_chars)
            or (action == "shrink" and repaired_chars < current_chars)
        )
        if not improved:
            return current_text, False
        return repaired, True

    def get_wash_full_density_issue(self, source_text, result_text):
        min_lines = self.get_wash_full_min_output_lines(source_text)
        if min_lines <= 0:
            return ""
        source_lines = self.count_wash_full_nonempty_lines(source_text)
        result_lines = self.count_wash_full_nonempty_lines(result_text)
        if result_lines >= min_lines:
            return ""
        if source_lines >= 100 and min_lines >= 60:
            tolerance = 2
        else:
            tolerance = 1 if source_lines >= 80 and min_lines >= 50 else 0
        if tolerance and result_lines + tolerance >= min_lines:
            return ""
        return f"叙事密度不足：原稿 {source_lines} 行，成稿 {result_lines} 行，最低应接近 {min_lines} 行"

    def get_wash_full_length_targets(self, context=None):
        try:
            source_chars = int((context or {}).get("wash_full_source_chars") or 0)
        except (TypeError, ValueError):
            source_chars = 0
        if source_chars <= 0:
            return 0, 0, 0
        target_min, target_max = get_context_length_range(source_chars, context)
        return source_chars, target_min, target_max

    def get_wash_full_length_issue(self, text, context=None):
        source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
        if source_chars <= 0:
            return ""
        current_chars = self.count_wash_text_chars(text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(text or "")))
        tolerance = 1
        if target_min - tolerance <= current_chars <= target_max + tolerance:
            return ""
        if current_chars < target_min:
            return f"字数不足：原稿 {source_chars} 字，目标 {target_min}-{target_max} 字，当前 {current_chars} 字"
        if current_chars > target_max:
            return f"字数超出过多：原稿 {source_chars} 字，目标 {target_min}-{target_max} 字，当前 {current_chars} 字"
        return ""

    def repair_wash_full_local_overlength_if_needed(self, source_text, result_text, context=None):
        original = str(result_text or "").strip()
        current = self.repair_wash_full_dialogue_blocks_locally(source_text, original)
        current = self.repair_wash_full_dialogue_repetition_locally(source_text, current)
        changed = current != original
        _source_chars, _target_min, target_max = self.get_wash_full_length_targets(context)
        if target_max <= 0:
            return current, changed
        current_chars = self.count_wash_text_chars(current) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", current))
        over_chars = current_chars - int(target_max)
        if over_chars <= 0:
            if changed and not self.get_wash_full_line_structure_issue(source_text, current):
                return current, True
            return current, False
        if over_chars > 80:
            return current, False

        lines = current.splitlines()
        skip_prefix_lines = 5 if bool((context or {}).get("supplement_opening")) else 0
        filler_phrases = [
            "其实",
            "真正",
            "一下",
            "彻底",
            "已经",
            "反复",
            "务必",
            "马上",
            "立刻",
            "赶紧",
            "偏偏",
            "一脸",
            "整个人",
            "足以",
            "悄悄",
            "二话没说",
            "也能看出",
            "这一刻",
            "这时候",
        ]
        candidate_indexes = [
            index
            for index, line in enumerate(lines)
            if index >= skip_prefix_lines
            and str(line or "").strip()
            and not self.get_wash_full_canonical_dialogue_line(line)
        ]
        candidate_indexes.sort(
            key=lambda index: self.count_wash_text_chars(lines[index])
            if hasattr(self, "count_wash_text_chars")
            else len(re.sub(r"\s+", "", lines[index])),
            reverse=True,
        )
        for index in candidate_indexes:
            if over_chars <= 0:
                break
            line = str(lines[index] or "")
            for phrase in filler_phrases:
                if over_chars <= 0:
                    break
                if phrase not in line:
                    continue
                line = line.replace(phrase, "", 1)
                over_chars -= self.count_wash_text_chars(phrase) if hasattr(self, "count_wash_text_chars") else len(phrase)
                changed = True
            lines[index] = re.sub(r"[，,]{2,}", "，", line).strip("，, ")

        if not changed:
            return current, False
        repaired = "\n".join(line for line in lines if str(line or "").strip()).strip()
        if self.get_wash_full_length_issue(repaired, context):
            return current, False
        if self.get_wash_full_line_structure_issue(source_text, repaired):
            return current, False
        return repaired, True

    def get_wash_full_length_distance(self, text, context=None):
        _source_chars, target_min, target_max = self.get_wash_full_length_targets(context)
        if target_min <= 0 or target_max <= 0:
            return 0
        current_chars = self.count_wash_text_chars(text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(text or "")))
        if current_chars < target_min:
            return target_min - current_chars
        if current_chars > target_max:
            return current_chars - target_max
        return 0

    def split_wash_full_opening_for_increment_repair(self, text, context=None):
        clean = str(text or "").strip()
        if not clean:
            return "", ""

        original_opening = str((context or {}).get("wash_original_opening") or "").strip()
        original_chars = self.count_wash_text_chars(original_opening) if original_opening else 0
        min_chars = max(180, min(520, original_chars + 180))
        max_chars = max(min_chars + 80, 620)
        sentence_ends = [match.end() for match in re.finditer(r"[。！？!?][”’』」》]*", clean)]
        fallback_pos = 0
        for pos in sentence_ends:
            prefix = clean[:pos].strip()
            prefix_chars = self.count_wash_text_chars(prefix)
            if prefix_chars >= min_chars:
                return clean[:pos].rstrip(), clean[pos:].strip()
            if prefix_chars <= max_chars:
                fallback_pos = pos
        if fallback_pos:
            return clean[:fallback_pos].rstrip(), clean[fallback_pos:].strip()

        line_pos = 0
        for match in re.finditer(r"\n+", clean):
            prefix = clean[:match.end()].strip()
            prefix_chars = self.count_wash_text_chars(prefix)
            if prefix_chars >= min_chars:
                return clean[:match.end()].rstrip(), clean[match.end():].strip()
            line_pos = match.end()
        if line_pos:
            return clean[:line_pos].rstrip(), clean[line_pos:].strip()
        return "", clean

    def remove_existing_wash_full_intro_lines(self, text, context=None):
        lines = []
        for raw_line in str(text or "").splitlines():
            line = str(raw_line or "").strip()
            if line and hasattr(self, "is_wash_intro_line") and self.is_wash_intro_line(line, context or {}):
                continue
            lines.append(raw_line)
        return "\n".join(lines).strip()

    def split_wash_full_intro_position(self, text, context=None):
        clean = str(text or "").strip()
        if not clean:
            return "", ""

        opening, rest = self.split_wash_full_opening_for_increment_repair(clean, context)
        if opening.strip() and rest.strip():
            return opening.rstrip(), rest.strip()
        if opening.strip() and self.count_wash_text_chars(opening) < self.count_wash_text_chars(clean):
            return opening.rstrip(), ""

        min_chars = 120
        original_opening = str((context or {}).get("wash_original_opening") or "").strip()
        if original_opening and clean.startswith(original_opening):
            min_chars = min(max(self.count_wash_text_chars(original_opening) + 80, 160), 520)

        for match in re.finditer(r"\n\s*\n+", clean):
            prefix = clean[:match.end()].strip()
            if self.count_wash_text_chars(prefix) >= 60:
                return clean[:match.end()].rstrip(), clean[match.end():].strip()

        line_pos = 0
        for match in re.finditer(r"\n+", clean):
            prefix = clean[:match.end()].strip()
            if self.count_wash_text_chars(prefix) >= min_chars:
                return clean[:match.end()].rstrip(), clean[match.end():].strip()
            line_pos = match.end()
        if line_pos and self.count_wash_text_chars(clean[:line_pos]) >= 60:
            return clean[:line_pos].rstrip(), clean[line_pos:].strip()

        sentence_ends = [match.end() for match in re.finditer(r"[。！？!?][”’』」》]*", clean)]
        fallback_pos = 0
        for index, pos in enumerate(sentence_ends, start=1):
            prefix_chars = self.count_wash_text_chars(clean[:pos])
            if prefix_chars >= min_chars or index >= 4:
                return clean[:pos].rstrip(), clean[pos:].strip()
            fallback_pos = pos
        if fallback_pos and self.count_wash_text_chars(clean[:fallback_pos]) >= 60:
            return clean[:fallback_pos].rstrip(), clean[fallback_pos:].strip()

        target_chars = max(min_chars, 160)
        if self.count_wash_text_chars(clean) > target_chars + 40:
            return clean[:target_chars].rstrip(), clean[target_chars:].strip()
        return clean, ""

    def normalize_wash_full_post_intro_bridge(self, text, context=None):
        lines = str(text or "").splitlines()
        output = []
        replaced = False
        movie_name = str((context or {}).get("movie_name") or "").strip().strip("《》")
        title_pattern = rf"《?{re.escape(movie_name)}》?" if movie_name else r"《[^》]{1,40}》"
        bad_prefix_pattern = (
            rf"^(?:{title_pattern})?"
            r"(?:这场|这个|这段|这部|这一次|真正的)?"
            r"[^，。！？!?；;\n]{0,28}?"
            r"(?:天地对决|生死对决|正邪较量|命运齿轮|故事|真正的故事|开局|局|风波|麻烦)?"
            r"[，,：:]?"
            r"\s*(?P<verb>得从|还得从|要从|要先从|还要从|先从|开始于|起于)\s*"
            r"(?P<tail>[^。！？!?；;\n]{2,80}(?:说起|讲起|开始|发生|展开|聊起|看起)?[。！？!?]?)$"
        )
        for raw_line in lines:
            line = str(raw_line or "").strip()
            if not replaced and line:
                compact = re.sub(r"\s+", "", line)
                if re.search(r"^(?:《[^》]{1,40}》|这部电影|这部片|这场)", compact) or "天地对决" in compact or "正邪较量" in compact:
                    try:
                        match = re.match(bad_prefix_pattern, line)
                    except re.error:
                        match = None
                    if match:
                        tail = match.group("tail").strip()
                        tail = re.sub(r"^(?:那|这)?(?:一切|故事|事情)?", "", tail).strip()
                        if tail:
                            if not re.search(r"[。！？!?]$", tail):
                                tail += "。"
                            output.append(f"故事还得从{tail}")
                            replaced = True
                            continue
            output.append(raw_line)
        return "\n".join(output).strip()

    def ensure_wash_full_intro_between_opening_and_body(self, text, context=None):
        intro = ""
        if hasattr(self, "get_context_wash_intro_sentence"):
            intro = self.get_context_wash_intro_sentence(context or {})
        intro = str(intro or "").strip()
        clean = str(text or "").strip()
        if not intro or not clean:
            return clean
        clean = self.remove_existing_wash_full_intro_lines(clean, context)
        opening, rest = self.split_wash_full_intro_position(clean, context)
        rest = self.normalize_wash_full_post_intro_bridge(rest, context)
        if opening.strip() and rest.strip():
            return f"{opening.strip()}\n\n{intro}\n\n{rest.strip()}".strip()
        if opening.strip():
            return f"{opening.strip()}\n\n{intro}".strip()
        return f"{intro}\n\n{clean}".strip()

    def split_wash_full_text_for_ending_repair(self, text):
        clean = str(text or "").strip()
        if not clean:
            return "", ""
        fixed_start = clean.rfind("故事到这里就结束了")
        if fixed_start >= 0:
            return clean[:fixed_start].rstrip(), clean[fixed_start:].strip()
        blank_matches = list(re.finditer(r"\n\s*\n", clean))
        if blank_matches:
            last_break = blank_matches[-1]
            tail = clean[last_break.end():].strip()
            tail_chars = self.count_wash_text_chars(tail) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", tail))
            if 60 <= tail_chars <= 620:
                return clean[:last_break.start()].rstrip(), tail
        tail_length = min(len(clean), 360)
        return clean[:-tail_length].rstrip(), clean[-tail_length:].strip()

    def get_wash_full_final_sentence(self, text):
        clean = str(text or "").strip()
        if not clean:
            return ""
        parts = [item.strip() for item in re.split(r"(?<=[。！？!?])\s*", clean) if item.strip()]
        return parts[-1] if parts else clean.splitlines()[-1].strip()

    def normalize_wash_full_title_key(self, text):
        value = re.sub(r"\s+", "", str(text or ""))
        digit_map = str.maketrans({
            "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
            "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
            "零": "0", "〇": "0", "一": "1", "二": "2", "两": "2",
            "三": "3", "四": "4", "五": "5", "六": "6", "七": "7",
            "八": "8", "九": "9",
        })
        return value.translate(digit_map).strip("《》")

    def validate_wash_full_ending(self, text, context):
        clean = str(text or "").strip()
        if not clean:
            return False, "成稿为空，无法检查结尾。"
        _, ending = self.split_wash_full_text_for_ending_repair(clean)
        final_sentence = self.get_wash_full_final_sentence(ending or clean)
        ending_compact = re.sub(r"\s+", "", ending or clean)
        ending_chars = count_ending_chars(ending or clean)
        ending_contract = get_ending_contract("wash", "movie")
        ending_sentences = [item.strip() for item in re.split(r"(?<=[。！？!?])\s*", ending or clean) if item.strip()]
        movie_name = str((context or {}).get("movie_name") or "").strip().strip("《》")
        movie_key = self.normalize_wash_full_title_key(movie_name)
        ending_key = self.normalize_wash_full_title_key(ending_compact)
        presenter_name = str((context or {}).get("presenter_name") or (context or {}).get("presenter_profile") or "XX").strip()
        reasons = []
        if not ending_compact.startswith("故事到这里就结束了"):
            reasons.append("结尾没有以“故事到这里就结束了，”开头")
        if not ending_contract.min_chars <= ending_chars <= ending_contract.max_chars:
            reasons.append(
                f"结尾字数未达标，当前约 {ending_chars} 字，"
                f"要求 {ending_contract.min_chars}-{ending_contract.max_chars} 字"
            )
        if len(ending_sentences) < 8:
            reasons.append("结尾结构没有拆成足够自然短句")
        if not re.search(r"(结束|结局|最后|最终|真相|没能|留下|离开|下场|结尾|收场)", ending_compact):
            reasons.append("结尾没有交代故事结局")
        if not re.search(r"(后劲|难受|震动|上头|扎心|真正|好看|高级|压抑|沉重|残酷|感悟|余味)", ending_compact):
            reasons.append("结尾缺少影评感悟")
        if not re.search(r"(我看完|看完.*感觉|我的感觉|我觉着|我觉得)", ending_compact):
            reasons.append("结尾缺少观后感")
        if movie_key and movie_key != "这部作品" and movie_key not in ending_key:
            reasons.append("结尾没有带出《片名》")
        if re.search(r"(结尾八步法|八步法|片名点题|影评感悟|观后感|金句收尾|现实教育|情感升华|反面教材警示)", ending_compact):
            reasons.append("结尾出现内部提示词术语")
        if re.search(
            r"(《[^》]{1,40}》讲的(?:就是|是|正是)|这部(?:片|电影|作品)讲的是|这就是(?:这种|一个|一场)|这才是.{0,12}核心|表面上.{0,80}本质上)",
            re.sub(r"\s+", "", clean),
        ):
            reasons.append("成稿出现提示词公式化总结句")
        if "豆瓣" not in ending_compact or not re.search(r"(我觉着|我觉得)", ending_compact):
            reasons.append("结尾缺少豆瓣评分相关表达 + 我觉着")
        if not re.search(r"(现实|教育|情感|升华|反面教材|警示|提醒|告诉我们|生活里|现实里)", ending_compact):
            reasons.append("结尾缺少现实教育、情感升华或警示")
        if not re.search(r"(希望|愿)", ending_compact):
            reasons.append("结尾缺少“希望/愿”祝福")
        if not re.search(r"(如果是你|如果你是|换成你|你会选|你会|你更愿意|你愿意).*?(还是|或者).*?[？?]", ending_compact):
            reasons.append("结尾缺少二选一互动问题")
        fixed_close = f"好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是{presenter_name}。期待下一部电影里再次与你见面。"
        if fixed_close not in (ending or clean):
            reasons.append("结尾没有使用固定收尾")
        if final_sentence != "期待下一部电影里再次与你见面。":
            reasons.append("最后一句不是固定收尾的结尾句")
        return not reasons, "；".join(reasons)
