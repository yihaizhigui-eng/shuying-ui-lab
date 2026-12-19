# -*- coding: utf-8 -*-
"""Subtitle dialogue marker AI prompt, repair, parsing, and enforcement helpers."""

from __future__ import annotations

import concurrent.futures
import difflib
import json
import math
import re
import threading
import tkinter as tk
import urllib.parse
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox

BASE_DIR = Path(".")
AI_SETTINGS_PATH = None
_deps = {}



def configure_subtitle_dialogue_marker_ai_dependencies(**deps):
    global BASE_DIR, AI_SETTINGS_PATH
    _deps.update(deps)
    BASE_DIR = deps.get("BASE_DIR", BASE_DIR)
    AI_SETTINGS_PATH = deps.get("AI_SETTINGS_PATH", AI_SETTINGS_PATH)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"subtitle dialogue export dependency not configured: {name}")
    return value


def AggregateAIAPI(*args, **kwargs):
    return _dep("AggregateAIAPI")(*args, **kwargs)


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


class SubtitleDialogueMarkerAIMixin:
    def call_subtitle_dialogue_marker_ai(self, ai, lines, selected_model, role_context=None, audio_evidence=None):
        prompt = self.build_subtitle_dialogue_marker_prompt(lines, role_context, audio_evidence)
        response = ai.chat(
            [
                {"role": "system", "content": "你是影视字幕对白标记助手。只做对白角色标记，不改写字幕。"},
                {"role": "user", "content": prompt},
            ],
            retries=2,
            retry_delays=(2.0, 5.0),
            temperature=0.0,
            max_tokens=max(1200, min(5200, len("\n".join(lines)) * 2 + 900)),
            model=selected_model,
            task_kind="subtitle_dialogue",
        )
        raw = ai.api.extract_text(response)
        marked = self.parse_subtitle_dialogue_marker_result(raw, lines, role_context, audio_evidence)
        if self.should_repair_subtitle_dialogue_markers(marked, audio_evidence):
            marked = self.repair_subtitle_dialogue_markers_ai(ai, selected_model, lines, marked, role_context, audio_evidence)
        return marked

    def should_repair_subtitle_dialogue_markers(self, marked_lines, audio_evidence=None):
        if self.has_unmarked_likely_dialogue_lines(marked_lines, audio_evidence):
            return True
        quality_getter = getattr(self, "get_subtitle_dialogue_marker_quality", None)
        if not callable(quality_getter):
            return False
        try:
            quality = quality_getter("\n".join(str(line or "") for line in marked_lines or []))
        except Exception:
            return False
        line_count = int(quality.get("line_count", 0) or 0)
        marked_count = int(quality.get("marked_count", 0) or 0)
        coverage = float(quality.get("coverage", 0.0) or 0.0)
        return bool(line_count >= 8 and marked_count > 0 and coverage < 0.45)

    def has_unmarked_likely_dialogue_lines(self, marked_lines, audio_evidence=None):
        aggressive = not self.subtitle_audio_evidence_enabled(audio_evidence)
        for line in marked_lines or []:
            if self.is_subtitle_dialogue_marked_line(line):
                continue
            if self.is_likely_original_dialogue_line(line, aggressive=aggressive):
                return True
        return False

    def repair_subtitle_dialogue_markers_ai(self, ai, selected_model, original_lines, marked_lines, role_context=None, audio_evidence=None):
        numbered = []
        for index, (original, marked) in enumerate(zip(original_lines, marked_lines), 1):
            numbered.append(f"{index:03d}\t原字幕：{original}\t当前结果：{marked}")
        prompt = f"""请复核下面字幕标注结果，只修复漏标的电影人物原声对白。

{self.format_subtitle_role_context_for_prompt(role_context)}

{self.format_subtitle_audio_evidence_for_prompt(audio_evidence)}

规则：
1. 电影人物原声对白必须标成：[角色名或明确身份]原字幕。
2. 主要人物必须优先使用联网角色候选里的真实角色名。
3. 方括号后面直接接原字幕正文，禁止在方括号后输出“台词”或“对白”两个字。
4. 禁止输出 [原声]、[未知角色]、[配角1]、[男主]、[女主]、[路人] 这类模糊标记。
5. 当前结果里已经有可靠 [角色名] 的行必须原样保留，只补漏标行。
6. 本功能等同“字幕核对”的对白标注标准：必须逐行复核，不允许只标几条样例后跳过后续原片对白。
7. 解说、旁白、转场说明保持当前结果原样。
8. 音频证据只用于辅助判断“是否真实被说出来”和纠正 OCR 误识别，不能把所有音频文字都当成电影人物对白。
9. 如果音频对照和字幕语义都无法确认这是电影人物对白，保持当前未标记结果。
10. 不要改字，不要合并拆分，输出行数必须一致。
11. 连续追问、重复短句或同一轮对话中的承接短句，要结合上下文判断说话人；如果短句明显承接上一句同一人物的语气，沿用上一句角色。

待复核：
{chr(10).join(numbered)}

输出格式：
只输出代码块，每行保持“序号 + Tab + 修复后的字幕”。"""
        try:
            response = ai.chat(
                [
                    {"role": "system", "content": "你是影视字幕对白漏标复核助手。只补角色标记，不改写字幕。"},
                    {"role": "user", "content": prompt},
                ],
                retries=1,
                retry_delays=(2.0,),
                temperature=0.0,
                max_tokens=max(1200, min(3600, len("\n".join(original_lines)) * 2 + 900)),
                model=selected_model,
                task_kind="subtitle_dialogue",
            )
            raw = ai.api.extract_text(response)
            return self.parse_subtitle_dialogue_marker_result(raw, original_lines, role_context, audio_evidence)
        except Exception:
            return marked_lines

    def build_subtitle_dialogue_marker_prompt(self, lines, role_context=None, audio_evidence=None):
        numbered = "\n".join(f"{index:03d}\t{line}" for index, line in enumerate(lines, 1))
        movie_hint = ""
        try:
            movie_hint = self.get_movie_name()
        except Exception:
            movie_hint = ""
        movie_hint = str(movie_hint or "").strip()
        source_hint = Path(self.current_ocr_video or self.video_path.get() or "").stem
        context_hint = movie_hint or source_hint or "未填写"
        role_lookup = self.format_subtitle_role_context_for_prompt(role_context)
        return f"""请判断下面字幕每一行是“电影人物原声对白”还是“解说/旁白/说明”。

影片/文件信息：{context_hint}

{role_lookup}

{self.format_subtitle_audio_evidence_for_prompt(audio_evidence)}

处理目标：
1. 按“字幕核对”同等标准逐行判断，不允许只标注开头或少量样例。
2. 对每一行都判断它是“电影人物原声对白”还是“解说/旁白/说明”。
3. 是电影人物原声对白的行，必须输出 [角色名或明确身份]原字幕；不是对白的行保持原文。

处理规则：
1. 如果是电影人物原声对白，在原字幕前加：[角色名或明确身份]
   示例：阿伟已经死了 -> [阿伟]阿伟已经死了
2. 主角、反复出现的重要角色必须写电影里的人物名字。
3. 只有确认是无名临时人物，才可以用 [男人]、[女人]、[男子]、[女子]、[老人]、[小孩]、[警察] 这类明确身份。
4. 物体或设备发声可以用 [广播]、[电视]、[手机]、[音乐盒] 这类具体物体名。
5. 方括号后面直接接原字幕正文，禁止在方括号后输出“台词”或“对白”两个字。
6. 如果联网角色候选里有匹配人物，必须优先使用候选角色名；不要用“原声”代替角色名。
7. 禁止使用 [原声]、[未知角色]、[配角1]、[男主]、[女主]、[路人] 这类占位或模糊称呼，也不要临时编造名字。
8. 如果输入行已经带有可靠 [角色名]，必须原样保留这条标记，不要删掉或换成空标记。
9. 如果是解说、旁白、转场说明、作者讲解，必须保持原行完全不变，不要加任何标记。
10. 不要改错字，不要补标点，不要合并、拆分、删减任何一行。
11. 输出必须和输入行数一致。
12. 画面 OCR 是字幕来源；音频证据用于辅助判断“是否真实被说出来”和纠正 OCR 误识别，不能把所有音频文字都当成电影人物对白。
13. 叙述式句子、剧情概括、解说口吻不要标角色，例如“自从知道……后”“后来……”“没想到……”“原来……”“为了……”“此时……”。这类句子即使音频里有，也通常是解说/旁白。
14. 如果音频对照缺失、冲突或无法确认角色，保持原行不标记；不要为了凑标记而猜。
15. 如果连续多行都是原片人物对话，必须逐行补齐角色标记，不能只标第一句。
16. 连续追问、重复短句或同一轮对话中的承接短句，要结合上下文判断说话人；如果短句明显承接上一句同一人物的语气，沿用上一句角色，不要因为下一句出现另一个角色就随意换人。

输出格式：
只输出代码块。代码块内每行保持“序号 + Tab + 处理后的字幕”，序号必须和输入一致。

待处理字幕：
{numbered}
"""

    def parse_subtitle_dialogue_marker_result(self, raw, original_lines, role_context=None, audio_evidence=None):
        text = str(raw or "").strip()
        match = re.search(r"```(?:txt|text)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
        if match:
            text = match.group(1).strip()
        mapped = {}
        loose_lines = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            match = re.match(r"^(\d{1,4})\s*(?:\t|[|｜.、:：-])\s*(.+)$", line)
            if match:
                index = int(match.group(1))
                mapped[index] = match.group(2).strip()
            else:
                loose_lines.append(line)
        if mapped:
            result = [mapped.get(index, original_lines[index - 1]) for index in range(1, len(original_lines) + 1)]
            return self.enforce_subtitle_dialogue_markers(result, original_lines, role_context, audio_evidence)
        if len(loose_lines) == len(original_lines):
            return self.enforce_subtitle_dialogue_markers(loose_lines, original_lines, role_context, audio_evidence)
        return self.enforce_subtitle_dialogue_markers(list(original_lines), original_lines, role_context, audio_evidence)

    def is_subtitle_dialogue_marked_line(self, line):
        match = re.match(r"^\[([^\]\n]{1,40})\]\s*(.*)$", str(line or "").strip())
        if not match:
            return False
        role, content = match.groups()
        role = self.strip_dialogue_marker_word(role)
        content = content.lstrip()
        for word in ("台词", "对白"):
            if content.startswith(word):
                content = content[len(word) :].lstrip(" \t:：、，,.。—-")
                break
        return bool(role and content and not self.is_unknown_dialogue_role(role))

    def enforce_subtitle_dialogue_markers(self, marked_lines, original_lines, role_context=None, audio_evidence=None):
        original_lines = [self.clean_subtitle_ocr_text(line) or str(line or "").strip() for line in (original_lines or [])]
        marked_lines = list(marked_lines or [])
        ai_marked_count = sum(1 for line in marked_lines if self.is_subtitle_dialogue_marked_line(line))
        has_audio_evidence = self.subtitle_audio_evidence_enabled(audio_evidence)
        aggressive = ai_marked_count == 0 and not has_audio_evidence
        role_candidates = [
            self.strip_dialogue_marker_word(role)
            for role in (role_context or {}).get("roles", [])
            if role and not self.is_unknown_dialogue_role(role)
        ]
        result = []
        for index, original in enumerate(original_lines):
            raw_candidate = marked_lines[index] if index < len(marked_lines) else original
            had_unknown_marker = self.has_unknown_dialogue_marker(raw_candidate)
            candidate = self.normalize_subtitle_dialogue_marker_line(raw_candidate)
            original = self.clean_subtitle_ocr_text(original) or original
            if self.is_likely_narration_summary_line(original):
                result.append(original)
                continue
            if self.is_subtitle_dialogue_marked_line(candidate):
                result.append(candidate)
                continue
            if had_unknown_marker:
                role = self.match_role_candidate_in_subtitle_line(original, role_candidates)
                if role and self.subtitle_audio_supports_line(original, audio_evidence):
                    result.append(f"[{role}]{original}")
                else:
                    result.append(original)
                continue
            if self.is_likely_original_dialogue_line(original, aggressive=aggressive):
                role = self.match_role_candidate_in_subtitle_line(original, role_candidates)
                if role and self.subtitle_audio_supports_line(original, audio_evidence):
                    result.append(f"[{role}]{original}")
                else:
                    result.append(original)
            else:
                result.append(original)
        return result
