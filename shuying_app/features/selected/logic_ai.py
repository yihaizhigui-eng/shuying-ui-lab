# -*- coding: utf-8 -*-
"""Selected-script AI calls, chunking, and retry helpers."""

from __future__ import annotations

import re
import threading
import tkinter as tk
from tkinter import messagebox

from shuying_app.agent_runtime.contracts import AgentComponent
from shuying_app.agent_runtime.prompting import build_agent_quality_protocol_block, build_agent_task_contract_block
from shuying_app.features.ai_metrics import split_script_metrics_block, strip_incomplete_script_metrics_block
from shuying_app.features.script_workspace.length_target import get_context_length_range
from shuying_app.features.script_workspace.opening_contract import compose_opening_body, resolve_opening_length_range
from shuying_app.features.video_copywriting.project_continuity import (
    build_project_continuity_ledger,
    format_project_continuity_ledger,
)
from shuying_app.services.ai_models import is_gemini_pro_model, normalize_ai_model_alias
from shuying_app.services.output_length_control import build_output_length_contract

_deps = {}


def configure_selected_logic_ai_dependencies(**deps):
    _deps.update(deps)
    globals().update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"selected logic dependency not configured: {name}")
    return value


class SelectedLogicAIMixin:
    def build_selected_project_continuity_block(self, source_text, context=None):
        active_context = context if isinstance(context, dict) else {}
        try:
            source_chars, target_low, target_high = self.get_selected_length_target_range(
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

    def get_selected_similarity_limit(self):
        try:
            limit = float(WASH_SIMILARITY_LIMIT)
        except (TypeError, ValueError):
            return 45.0
        return limit * 100 if limit <= 1 else limit

    def normalize_selected_model_name(self, model):
        return normalize_ai_model_alias(model)

    def is_selected_gemini_pro_model(self, model):
        return is_gemini_pro_model(model)

    def get_selected_temperature(self, stage, model):
        if stage in ("body", "body_chunk", "full") and self.is_selected_gemini_pro_model(model):
            return 0.42
        return 0.58 if stage in ("body", "body_chunk", "full") else 0.68

    def get_selected_gemini_output_token_budget(self, target_high):
        try:
            target = max(int(target_high or 0), 1)
        except (TypeError, ValueError):
            target = 1
        return max(700, int(target * 0.22) + max(32, int(target * 0.006)))

    def get_selected_max_tokens(self, stage, source_text, context=None, model=None):
        chars = len(str(source_text or ""))
        if stage == "opening":
            return 1000
        if stage == "ending":
            return 1200
        if stage == "body_chunk":
            if chars > 1600:
                return 3600
            return 2600
        if stage in ("body", "full", "similarity_repair", "length_repair"):
            try:
                source_chars = int((context or {}).get("selected_full_source_chars") or 0)
            except (TypeError, ValueError):
                source_chars = 0
            if stage in {"full", "length_repair"} and source_chars > 0:
                _target_low, target_high = get_context_length_range(source_chars, context)
                if self.is_selected_gemini_pro_model(model):
                    return self.get_selected_gemini_output_token_budget(target_high)
                return min(max(int(target_high * 0.92) + 450, 3600), 18000)
            return min(max(int(chars * 1.45), 8000), 22000)
        return 5200

    def extract_selected_source_dialogue_roles(self, source_text):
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

    def normalize_selected_pseudo_dialogue_markers(self, text, source_text):
        source_roles = set(self.extract_selected_source_dialogue_roles(source_text))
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

    def call_selected_ai_step(self, api, stage, prompt, selected_model, source_text, rating_context=None, on_delta=None, context=None):
        opening_min, opening_target, opening_max = resolve_opening_length_range(context, source_text)
        selected_model = self.normalize_selected_model_name(selected_model)
        locked_opening = str((context or {}).get("locked_opening_text") or "").strip() if context is not None else ""
        locked_story_intro = str((context or {}).get("locked_story_intro_text") or "").strip() if context is not None else ""
        independent_movie_ending = bool((context or {}).get("independent_movie_ending")) if context is not None else False
        tv_ending = bool((context or {}).get("tv_ending")) if context is not None else False
        system = (
            "你是资深影视解说精选文案重构撰稿人。必须按用户给出的硬性指标写作，"
            "完整剧情覆盖是最高优先级，必须从原稿开头承接到片尾结局，不能只写摘要、开头、结尾或影评总结。"
            "必须先在内部提取每一行的场景、人物、动作、结果、关系变化、因果和对白证据，再按原稿行序和小拍点逐步改写；不能先概括剧情再补对白，也不能贴原文做同义词替换。"
            "相似度只用于成稿后的重复风险检查，不是写作目标；不要为了追风险值扩写、绕写或新增无关表达。"
            "角色对白统一写成方括号角色名后直接接台词内容，例如：[监狱长]如果你还有尊严的话；不要输出“台词/对白”两个字，字数和增量占比必须服从当前任务合同；"
            "必须先在内部统计原文案真实角色对白占比，并让精选成稿真实对白占比与原文案一致，不能减少也不能额外增加不存在的原片对白；增量必须短、碎、轻，贴当前镜头或普通解说段，"
            "并和前后句自然连读，不能为了凑比例硬插，"
            "优先写当前剧情背后的原因、风险、动机、潜台词、关系变化或局势反差，"
            "成稿里禁止输出 [增量]、增量类型、加粗符号或任何审阅标签，增量只能作为自然口播句存在，不能紧贴任何角色对白行，"
            "连续角色对白块必须整块原样连续输出，不能拆开、改写、插解释，也不能先用旁白复述台词内容再重复输出对白行，"
            "结尾结构清单只允许作为内部写作框架，禁止输出步骤名、任务词、方括号总结句，"
            "禁止使用“片名 + 讲的就是 / 讲的是 / 这就是”这类标题式公式句，"
            "开头是否补写、是否提问、是否允许对白前置，必须服从本次补开头开关和用户手动选择。"
            "排版必须自然口播一句一行，不能短词组拆行，不能使用顿号堆叠和三连标签句，"
            "文案必须在首稿里自带真人口播感：像有经验的影视解说博主在讲故事，"
            "有判断、有停顿、有情绪反应，但不油、不端、不套模板；"
            "不要等到生成后再二次修成人味，主生成阶段就要写出自然人味。"
            "输出前必须在内部自检重复风险、增量占比、目标字数、结尾结构、剧情完整度和格式；如果内部判断不达标，先在同一次回答里修正文稿，再输出完整最终稿，不要输出自检过程。"
            "除 [角色名] 原声对白行外，解说文案不能出现阿拉伯数字，必须写成中文口播数字，"
            f"{self.get_ai_script_compliance_rule()}"
            "不要写成长段分析，只输出可直接用于口播的正文，并在正文最后追加软件内部统计块。"
        )
        if context is not None:
            if locked_opening:
                locked_intro_rule = (
                    f"软件会在锁定开头后固定拼接起讲承接语“{locked_story_intro}”；当前正文禁止重复这句或另写起讲承接语，第一句直接进入正文第一场戏。"
                    if locked_story_intro
                    else "第一句必须自然承接锁定开头，进入起讲承接语或正文第一场戏。"
                )
                system += (
                    "最高优先级补充：补开头已由软件独立生成并锁定，当前只生成开头之后的剧情正文。"
                    "禁止重写、复述、替换或再次输出锁定开头，禁止再写“前一秒/下一秒”“问题来了”“大家好，我是”“接下来让我们深度分析”。"
                    f"{locked_intro_rule}"
                )
            elif bool((context or {}).get("supplement_opening")):
                system += (
                    "最高优先级补充：用户已勾选补开头，本次仍然一次性生成完整成稿。"
                    "输出前必须先在内部通读全篇，反推核心冲突、人物困境、结局带出的主题和正文第一场戏承接点。"
                    f"本次开头约{opening_target}字，控制在{opening_min}-{opening_max}字；第一句或前两句必须提出具体问题并留下悬念，不能先报片名、不能先打招呼。"
                    "如果上文出现固定150-180字旧口径，本次忽略，以当前动态范围为准。"
                    "开头后半段需要自然带出署名和片名并接回第一场戏，禁止强制套固定自我介绍或固定过渡句。"
                    "过渡句后必须自然接入正文第一场戏。"
                )
            if not bool((context or {}).get("supplement_opening")) and not locked_opening:
                system += (
                    "最高优先级补充：用户未勾选补开头，本次禁止新增、重构、抽取、挪动或风格化开头，"
                    "禁止套开头钩子，禁止新增起讲承接语，只按原稿开头原位洗稿。"
                )
            if independent_movie_ending:
                system += (
                    "最高优先级补充：用户已勾选补结尾，但电影专用结尾会在正文后由软件单独生成。"
                    "当前正文阶段禁止新增固定电影结尾、豆瓣评分、祝福、二选一互动或固定收尾。"
                )
            elif tv_ending:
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
            AgentComponent.SELECTED,
            user_instruction=prompt,
        )
        continuity_block = self.build_selected_project_continuity_block(source_text, context)
        if continuity_block:
            system += "\n" + continuity_block
        system += "\n" + build_agent_quality_protocol_block()
        if hasattr(self, "append_global_skill_to_system"):
            system = self.append_global_skill_to_system(system, mode="selected", user_text=prompt)
        temperature = self.get_selected_temperature(stage, selected_model)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        task_kind = "selected_full" if stage in ("body", "body_chunk", "full") else "selected_repair"
        length_contract = None
        if stage == "length_repair":
            try:
                source_chars = int((context or {}).get("selected_full_source_chars") or len(str(source_text or "")))
                target_low, target_high = get_context_length_range(source_chars, context)
                target_chars = int((context or {}).get("target_chars") or round((target_low + target_high) / 2))
                length_contract = build_output_length_contract(
                    target_chars=target_chars,
                    min_chars=target_low,
                    max_chars=target_high,
                    task_kind=task_kind,
                    source="selected",
                )
            except Exception:
                length_contract = None
        call_kwargs = {
            "temperature": temperature,
            "max_tokens": self.get_selected_max_tokens(stage, source_text, context=context, model=selected_model),
            "model": selected_model,
            "task_kind": task_kind,
        }
        if length_contract:
            call_kwargs["output_length_contract"] = length_contract.to_dict()
        try:
            if on_delta:
                def stream_delta(_piece, full_text):
                    partial = strip_incomplete_script_metrics_block(self.clean_wash_ai_result(full_text))
                    return on_delta(partial)

                try:
                    response = AIManager(api).chat_stream(
                        messages,
                        retries=1,
                        retry_delays=(2.0,),
                        on_delta=stream_delta,
                        **call_kwargs,
                    )
                except Exception:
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
            raise AITransientError(f"精选文案 {stage} 阶段连接不稳定，已自动重试 3 次仍失败：{error}") from error
        result = self.clean_wash_ai_result(api.extract_text(response))
        result, metrics = split_script_metrics_block(result)
        if stage == "full":
            self.selected_full_last_metrics = metrics
        result = self.normalize_selected_dialogue_format(result)
        result = self.normalize_selected_pseudo_dialogue_markers(result, source_text)
        result = self.normalize_movie_rating_claims(result, rating_context)
        if stage in ("body", "body_chunk", "full"):
            result = self.normalize_increment_blocks_away_from_dialogue(
                self.normalize_wash_increment_line_breaks(result)
            )
            result = self.strip_increment_labels_for_display(result)
        if not result:
            raise RuntimeError("AI 接口有响应，但没有返回文案内容。")
        return result

    def run_selected_full_generation(self, api, task_id, source_text, selected_model, context, original_opening):
        self.selected_full_last_metrics = {}
        context["selected_model"] = self.normalize_selected_model_name(selected_model)
        full_prompt = self.build_selected_full_prompt(source_text, original_opening, context)

        def full_delta(partial):
            if self.is_selected_task_cancelled(task_id):
                return False
            display_text = partial
            locked_opening = str((context or {}).get("locked_opening_text") or "").strip()
            locked_story_intro = str((context or {}).get("locked_story_intro_text") or "").strip()
            try:
                if locked_opening:
                    display_text = compose_opening_body(
                        original_opening,
                        locked_opening,
                        partial,
                        intro_text=locked_story_intro,
                    )
                elif bool((context or {}).get("supplement_opening")) and self.count_wash_text_chars(partial) >= 80:
                    display_text = self.ensure_selected_intro_between_opening_and_body(partial, context)
            except Exception:
                display_text = partial
            self.after(
                0,
                lambda text=display_text, task_id=task_id: None
                if self.is_selected_task_cancelled(task_id)
                else self.publish_selected_partial_output(task_id, text, "精选成稿：实时生成中"),
            )
            return True

        return self.call_selected_ai_step(
            api,
            "full",
            full_prompt,
            selected_model,
            source_text,
            rating_context=context.get("rating_context"),
            on_delta=full_delta,
            context=context,
        )

    def get_selected_length_repair_action(self, text, context=None, fallback_text=""):
        _source_chars, target_min, target_max = self.get_selected_length_target_range(context, fallback_text)
        if target_min <= 0 or target_max <= 0:
            return "", 0, target_min, target_max
        current_chars = self.count_wash_text_chars(text) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", str(text or "")))
        if current_chars < target_min:
            return "expand", current_chars, target_min, target_max
        if current_chars > target_max:
            return "shrink", current_chars, target_min, target_max
        return "", current_chars, target_min, target_max

    def build_selected_length_repair_prompt(
        self,
        source_text,
        current_text,
        context,
        action,
        current_chars,
        target_min,
        target_max,
        attempt=1,
    ):
        preferred_chars = int((context or {}).get("target_chars") or round((target_min + target_max) / 2))
        if action == "expand":
            gap = max(0, int(target_min or 0) - int(current_chars or 0))
            direction = (
                f"当前只有 {current_chars} 字，低于下限 {target_min} 字，距离下限还差约 {gap} 字。请把全文补到 {target_min}-{target_max} 字，"
                f"优先贴近 {preferred_chars} 字。新增内容只能补剧情因果、人物动机、关系压力、选择后果、场景承接和必要口播反应；"
                "必须分散补到原文对应剧情节点，每个关键剧情节点补一到两句具体因果或人物选择后果；"
                "不能堆在开头或结尾，不能加空泛影评、万能感慨、重复转场，也不能编造原稿没有的新剧情。"
            )
        else:
            excess = max(0, int(current_chars or 0) - int(target_max or 0))
            direction = (
                f"当前有 {current_chars} 字，超过上限 {target_max} 字，超出约 {excess} 字。请压回 {target_min}-{target_max} 字，"
                f"优先贴近 {preferred_chars} 字。只删重复复述、空泛增量、套话转场、冗余情绪和低信息解释；"
                "不要删主线事件、人物关系变化、关键决定、反转、对白证据和结局交代。"
            )
        return f"""请只做一次“目标字数定点修正”，输出完整修正后的精选成稿，不要输出解释、标题、清单或统计块。

硬性目标：
- 这是第 {max(1, int(attempt or 1))} 轮定点字数修正；必须基于当前成稿继续修，不要推倒重写，不要改人物和剧情顺序。
- {direction}
- 保持原来的口播风格、人物称呼、方括号对白格式和剧情顺序。
- 保留原稿关键事实，不要新增不存在的人物、死因、反转、评分或结局。
- 允许小范围浮动，但最终必须落在 {target_min}-{target_max} 字内。

原始 TXT 原稿：
{source_text}

当前成稿：
{current_text}"""

    def repair_selected_length_if_needed(self, api, task_id, source_text, current_text, selected_model, context):
        action, current_chars, target_min, target_max = self.get_selected_length_repair_action(current_text, context, source_text)
        if not action:
            return current_text, False
        try:
            max_attempts = int((context or {}).get("length_repair_attempts") or 3)
        except (TypeError, ValueError):
            max_attempts = 3
        max_attempts = max(1, min(3, max_attempts))
        best_text = str(current_text or "").strip()
        best_chars = int(current_chars or 0)
        changed = False
        for attempt in range(1, max_attempts + 1):
            status = (
                f"字数低于目标，正在自动补足到目标区间（{attempt}/{max_attempts}）。"
                if action == "expand"
                else f"字数超出目标，正在自动压缩到目标区间（{attempt}/{max_attempts}）。"
            )
            self.after(
                0,
                lambda task_id=task_id, status=status: None
                if self.is_selected_task_cancelled(task_id)
                else self.set_wash_status(status, "#ffd863"),
            )
            prompt = self.build_selected_length_repair_prompt(
                source_text,
                best_text,
                context,
                action,
                best_chars,
                target_min,
                target_max,
                attempt=attempt,
            )
            try:
                repaired = self.call_selected_ai_step(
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
                    self.append_backend_log(f"精选目标字数自动修正失败，保留当前最好成稿：{str(error)[:160]}", level="WARN")
                break
            repaired = str(repaired or "").strip()
            if not repaired:
                break
            repaired_chars = self.count_wash_text_chars(repaired) if hasattr(self, "count_wash_text_chars") else len(re.sub(r"\s+", "", repaired))
            improved = (
                (action == "expand" and repaired_chars > best_chars)
                or (action == "shrink" and repaired_chars < best_chars)
            )
            if not improved:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"精选目标字数第 {attempt} 轮修正未产生有效改进，保留当前最好成稿。",
                        level="WARN",
                    )
                break
            best_text = repaired
            best_chars = int(repaired_chars or best_chars)
            changed = True
            next_action, next_chars, target_min, target_max = self.get_selected_length_repair_action(best_text, context, source_text)
            if not next_action:
                return best_text, True
            action = next_action
            best_chars = int(next_chars or best_chars)
        return best_text, changed

    def split_selected_opening_for_increment_repair(self, text, context=None):
        clean = str(text or "").strip()
        if not clean:
            return "", ""

        original_opening = str((context or {}).get("selected_original_opening") or "").strip()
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

    def remove_existing_selected_intro_lines(self, text, context=None):
        lines = []
        for raw_line in str(text or "").splitlines():
            line = str(raw_line or "").strip()
            if line and hasattr(self, "is_wash_intro_line") and self.is_wash_intro_line(line, context or {}):
                continue
            lines.append(raw_line)
        return "\n".join(lines).strip()

    def split_selected_intro_position(self, text, context=None):
        clean = str(text or "").strip()
        if not clean:
            return "", ""

        opening, rest = self.split_selected_opening_for_increment_repair(clean, context)
        if opening.strip() and rest.strip():
            return opening.rstrip(), rest.strip()
        if opening.strip() and self.count_wash_text_chars(opening) < self.count_wash_text_chars(clean):
            return opening.rstrip(), ""

        min_chars = 120
        original_opening = str((context or {}).get("selected_original_opening") or "").strip()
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

    def normalize_selected_post_intro_bridge(self, text, context=None):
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

    def ensure_selected_intro_between_opening_and_body(self, text, context=None):
        intro = ""
        if hasattr(self, "get_context_wash_intro_sentence"):
            intro = self.get_context_wash_intro_sentence(context or {})
        intro = str(intro or "").strip()
        clean = str(text or "").strip()
        if not intro or not clean:
            return clean
        clean = self.remove_existing_selected_intro_lines(clean, context)
        opening, rest = self.split_selected_intro_position(clean, context)
        rest = self.normalize_selected_post_intro_bridge(rest, context)
        if opening.strip() and rest.strip():
            return f"{opening.strip()}\n\n{intro}\n\n{rest.strip()}".strip()
        if opening.strip():
            return f"{opening.strip()}\n\n{intro}".strip()
        return f"{intro}\n\n{clean}".strip()
