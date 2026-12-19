# -*- coding: utf-8 -*-
"""Dialogue check AI call orchestration."""

from __future__ import annotations

import concurrent.futures
import difflib
import os
import re
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

_deps = {}
AI_SETTINGS_PATH = Path("ai_settings.json")


def configure_dialogue_ai_review_runner_dependencies(**deps):
    global AI_SETTINGS_PATH
    _deps.update(deps)
    AI_SETTINGS_PATH = deps.get("AI_SETTINGS_PATH", AI_SETTINGS_PATH)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"dialogue check AI review dependency not configured: {name}")
    return value


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def AggregateAIAPI(*args, **kwargs):
    return _dep("AggregateAIAPI")(*args, **kwargs)


def is_retryable_ai_error(*args, **kwargs):
    return _dep("is_retryable_ai_error")(*args, **kwargs)


class DialogueCheckAIReviewRunnerMixin:
    def call_dialogue_ai_pair(self, ai_manager, video_path, txt_path, ocr_info, pair, audio_info, selected_model, task_id=None, depth=0):
        prompt = self.build_dialogue_chunk_prompt(video_path, txt_path, ocr_info, pair, audio_info)
        messages = [
            {"role": "system", "content": "你是专业的影视字幕核对助手。请只处理用户给你的当前分段，不要编造未提供的前后文。"},
            {"role": "user", "content": prompt},
        ]
        overrides = {"temperature": 0.1, "max_tokens": 1200 if depth == 0 else 900, "task_kind": "dialogue_review"}
        if selected_model:
            overrides["model"] = selected_model
        try:
            response = ai_manager.chat(messages, retries=2, **overrides)
            result = ai_manager.api.extract_text(response).strip()
            corrected = self.extract_corrected_txt_from_ai_result(result)
            if not corrected:
                raise RuntimeError("AI 没有返回修正文本。")
            return self.sanitize_dialogue_ai_correction(pair, corrected)
        except Exception as error:
            if depth >= 2 or not is_retryable_ai_error(error):
                raise
            retry_limit = 700 if depth == 0 else 420
            split_pairs = self.split_dialogue_pair_for_retry(pair, char_limit=retry_limit)
            if len(split_pairs) <= 1:
                raise
            retry_parts = []
            for sub_pair in split_pairs:
                if self.is_dialogue_task_cancelled(task_id):
                    raise RuntimeError("用户已终止核对。")
                self.after(
                    0,
                    lambda sub_index=sub_pair["index"], sub_total=sub_pair["total"], task_id=task_id: None
                    if self.is_dialogue_task_cancelled(task_id)
                    else (
                        self.set_dialogue_status(f"AI 自动拆小重试 {sub_index}/{sub_total}", "#ffd863"),
                        self.set_dialogue_task_step(3, "AI 自动拆小重试", f"正在处理小段 {sub_index}/{sub_total}。"),
                    ),
                )
                retry_parts.append(
                    self.call_dialogue_ai_pair(
                        ai_manager,
                        video_path,
                        txt_path,
                        ocr_info,
                        sub_pair,
                        audio_info,
                        selected_model,
                        task_id=task_id,
                        depth=depth + 1,
                    )
                )
            return "\n".join(part.strip() for part in retry_parts if part.strip())

    def run_dialogue_chunked_ai_check(self, video_path, txt_path, video_text, txt_text, ocr_info, selected_model, audio_text="", audio_info=None, task_id=None):
        audio_info = audio_info or {"enabled": False, "status": "未启用"}
        pairs = self.build_dialogue_chunk_pairs(video_text, txt_text, audio_text)
        total = max(len(pairs), 1)
        corrected_parts = [None] * total

        def get_workers():
            env_value = os.environ.get("SHUYING_DIALOGUE_AI_WORKERS", "").strip()
            if env_value:
                try:
                    return max(1, min(int(env_value), 6, total))
                except (TypeError, ValueError):
                    pass
            return max(1, min(3, total))

        def run_pair(pair):
            if self.is_dialogue_task_cancelled(task_id):
                raise RuntimeError("用户已终止核对。")
            return self.call_dialogue_ai_pair(
                AIManager(AggregateAIAPI(AI_SETTINGS_PATH)),
                video_path,
                txt_path,
                ocr_info,
                pair,
                audio_info,
                selected_model,
                task_id=task_id,
            )

        workers = get_workers()
        completed = 0
        self.after(
            0,
            lambda workers=workers, total=total, task_id=task_id: None
            if self.is_dialogue_task_cancelled(task_id)
            else (
                self.set_dialogue_status(f"AI 分段并发核对中 0/{total}", "#ffd863"),
                self.set_dialogue_task_step(3, "AI 分段并发核对", f"已开启 {workers} 路并发。"),
                self.set_dialogue_progress(0.74, "AI 分段并发核对", indeterminate=True, running=True),
            ),
        )
        if workers <= 1 or total <= 1:
            for pair in pairs:
                if self.is_dialogue_task_cancelled(task_id):
                    raise RuntimeError("用户已终止核对。")
                index = int(pair["index"])
                corrected = run_pair(pair)
                if not corrected:
                    raise RuntimeError(f"第 {index}/{total} 段 AI 没有返回修正文本。")
                corrected_parts[index - 1] = corrected
                completed += 1
                self.after(
                    0,
                    lambda completed=completed, total=total, task_id=task_id: None
                    if self.is_dialogue_task_cancelled(task_id)
                    else (
                        self.set_dialogue_status(f"AI 分段核对中 {completed}/{total}", "#ffd863"),
                        self.set_dialogue_task_step(3, "AI 分段核对", f"已完成 {completed}/{total} 段。"),
                        self.set_dialogue_progress(0.74 + 0.22 * (completed / total), f"AI 分段核对 {completed}/{total}", indeterminate=True, running=True),
                    ),
                )
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                future_map = {executor.submit(run_pair, pair): pair for pair in pairs}
                for future in concurrent.futures.as_completed(future_map):
                    if self.is_dialogue_task_cancelled(task_id):
                        for pending in future_map:
                            pending.cancel()
                        raise RuntimeError("用户已终止核对。")
                    pair = future_map[future]
                    index = int(pair["index"])
                    corrected = future.result()
                    if not corrected:
                        raise RuntimeError(f"第 {index}/{total} 段 AI 没有返回修正文本。")
                    corrected_parts[index - 1] = corrected
                    completed += 1
                    self.after(
                        0,
                        lambda completed=completed, total=total, workers=workers, task_id=task_id: None
                        if self.is_dialogue_task_cancelled(task_id)
                        else (
                            self.set_dialogue_status(f"AI 分段并发核对中 {completed}/{total}", "#ffd863"),
                            self.set_dialogue_task_step(3, "AI 分段并发核对", f"{workers} 路并发，已完成 {completed}/{total} 段。"),
                            self.set_dialogue_progress(0.74 + 0.22 * (completed / total), f"AI 分段并发核对 {completed}/{total}", indeterminate=True, running=True),
                        ),
                    )

        reports = [
            f"第 {pair['index']}/{total} 段：视频 OCR 行 {pair['video']['start']}-{pair['video']['end']}，"
            f"音频 ASR 行 {pair['audio']['start']}-{pair['audio']['end']}，"
            f"TXT 行 {pair['txt']['start']}-{pair['txt']['end']}"
            for pair in pairs
        ]

        combined_text = self.normalize_dialogue_marker_format("\n".join(part.strip() for part in corrected_parts if part.strip()))
        return (
            "核对结论：分段核对完成\n"
            f"分段数量：{total}\n"
            f"并发数量：{workers}\n"
            "主要问题：请参考各段核对后的修正文案。\n"
            f"增强证据：{audio_info.get('status', '未启用')}\n"
            "原声对白标记说明：已综合画面 OCR、音频 ASR 和用户 TXT 分段核对，并按要求补充或保留 [角色名] 标记，方括号后直接接对白内容。\n\n"
            "修正后的完整 TXT：\n"
            "```txt\n"
            f"{combined_text}\n"
            "```\n\n"
            "分段记录：\n"
            + "\n".join(reports)
        )
