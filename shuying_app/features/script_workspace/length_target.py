# -*- coding: utf-8 -*-
"""Shared script length targeting for selected and wash workflows."""

from __future__ import annotations

import math
import re
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox

from shuying_app.features.script_workspace.ending_contract import resolve_ending_contract
from shuying_app.ui.components.widgets import RoundedTextButton


DEFAULT_LENGTH_MIN_RATIO = 1.05
DEFAULT_LENGTH_MAX_RATIO = 1.06
DEFAULT_AUTO_STORY_MAX_RATIO = 1.35
CUSTOM_LENGTH_TOLERANCE_RATIO = 0.015
CUSTOM_LENGTH_TOLERANCE_MIN = 12
CUSTOM_LENGTH_TOLERANCE_MAX = 80
STORY_COVERAGE_MIN_RATIO = 0.55
NARRATION_CHARS_PER_MINUTE = 240

_DIALOGUE_LINE_RE = re.compile(r"^\s*\[[^\]\r\n]{1,24}\]\s*\S")


@dataclass(frozen=True)
class ScriptLengthTarget:
    source_chars: int
    mode: str
    requested_target_chars: int | None
    target_chars: int
    word_min: int
    word_max: int
    story_floor_chars: int
    adjusted_for_story: bool

    def as_context(self) -> dict:
        return {
            "target_length_mode": self.mode,
            "custom_target_chars": self.requested_target_chars if self.mode == "custom" else None,
            "requested_target_chars": self.requested_target_chars,
            "target_chars": self.target_chars,
            "word_min": self.word_min,
            "word_max": self.word_max,
            "story_floor_chars": self.story_floor_chars,
            "target_adjusted_for_story": self.adjusted_for_story,
            "target_capped_for_default": bool(
                self.mode == "default"
                and self.adjusted_for_story
                and self.story_floor_chars > self.target_chars
            ),
        }


def count_script_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", str(text or "")))


def parse_custom_target(value) -> int | None:
    text = str(value or "").strip().replace(",", "").replace("，", "")
    if not text or not re.fullmatch(r"\d+", text):
        return None
    try:
        parsed = int(text)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def estimate_story_floor(source_text: str, source_chars: int | None = None) -> int:
    source_chars = int(source_chars or count_script_chars(source_text) or 0)
    if source_chars <= 0:
        return 0

    lines = [line.strip() for line in str(source_text or "").splitlines() if line.strip()]
    line_count = len(lines)
    dialogue_lines = [line for line in lines if _DIALOGUE_LINE_RE.match(line)]
    dialogue_chars = sum(count_script_chars(line) for line in dialogue_lines)
    narration_lines = line_count - len(dialogue_lines)
    avg_line_chars = source_chars / max(line_count, 1)
    narration_line_floor = 10
    if line_count >= 80 and avg_line_chars < 14:
        narration_line_floor = 14
    elif line_count >= 50 and avg_line_chars < 18:
        narration_line_floor = 12
    event_floor = dialogue_chars + narration_lines * narration_line_floor
    ratio_floor = math.ceil(source_chars * STORY_COVERAGE_MIN_RATIO)
    absolute_floor = 160 if source_chars >= 160 else source_chars
    dense_line_floor = 0
    if line_count >= 30:
        if avg_line_chars < 12:
            preserved_lines = math.ceil(line_count * 0.80)
        elif avg_line_chars < 20:
            preserved_lines = math.ceil(line_count * 0.86)
        else:
            preserved_lines = math.ceil(line_count * 0.90)
        dense_line_floor = preserved_lines * max(narration_line_floor, 12)
    return max(absolute_floor, ratio_floor, event_floor, dense_line_floor)


def resolve_script_length_target(
    source_text: str,
    mode: str = "default",
    custom_target_chars: int | None = None,
    *,
    source_chars: int | None = None,
    minimum_output_chars: int | None = None,
) -> ScriptLengthTarget:
    source_chars = int(source_chars or count_script_chars(source_text) or 0)
    story_floor = max(estimate_story_floor(source_text, source_chars), int(minimum_output_chars or 0))
    requested = parse_custom_target(custom_target_chars)
    normalized_mode = "custom" if mode == "custom" and requested is not None else "default"

    if source_chars <= 0:
        return ScriptLengthTarget(0, "default", None, 0, 0, 0, 0, False)

    if normalized_mode == "default":
        word_min = math.ceil(source_chars * DEFAULT_LENGTH_MIN_RATIO)
        word_max = max(math.floor(source_chars * DEFAULT_LENGTH_MAX_RATIO), word_min)
        default_story_ceiling = max(
            math.ceil(source_chars * DEFAULT_AUTO_STORY_MAX_RATIO),
            int(minimum_output_chars or 0),
        )
        default_story_target = min(story_floor, default_story_ceiling) if story_floor > 0 else 0
        adjusted_for_story = word_min < default_story_target
        if adjusted_for_story:
            tolerance = max(
                CUSTOM_LENGTH_TOLERANCE_MIN,
                min(CUSTOM_LENGTH_TOLERANCE_MAX, round(default_story_target * CUSTOM_LENGTH_TOLERANCE_RATIO)),
            )
            word_min = default_story_target
            word_max = max(word_max, default_story_target + tolerance)
        target_chars = round((word_min + word_max) / 2)
        return ScriptLengthTarget(
            source_chars,
            "default",
            None,
            target_chars,
            word_min,
            word_max,
            story_floor,
            adjusted_for_story,
        )

    adjusted_for_story = bool(requested < story_floor)
    target_chars = requested
    tolerance = max(
        CUSTOM_LENGTH_TOLERANCE_MIN,
        min(CUSTOM_LENGTH_TOLERANCE_MAX, round(target_chars * CUSTOM_LENGTH_TOLERANCE_RATIO)),
    )
    word_min = max(1, target_chars - tolerance)
    word_max = target_chars + tolerance

    return ScriptLengthTarget(
        source_chars,
        "custom",
        requested,
        target_chars,
        word_min,
        word_max,
        story_floor,
        adjusted_for_story,
    )


def _component_minimum_output_chars(host, component: str, source_text: str, source_chars: int) -> int:
    story_floor = estimate_story_floor(source_text, source_chars)
    prefix = "selected" if component == "selected" else "wash"
    supplement_var = getattr(host, f"{prefix}_supplement_ending_var", None)
    try:
        supplement_ending = bool(supplement_var.get()) if supplement_var is not None else False
    except Exception:
        supplement_ending = False
    tv_ending_var = getattr(host, f"{prefix}_tv_ending_var", None)
    try:
        tv_ending = bool(tv_ending_var.get()) if tv_ending_var is not None else False
    except Exception:
        tv_ending = False
    ending_contract = resolve_ending_contract(
        prefix,
        supplement_ending=supplement_ending,
        tv_ending=tv_ending,
    )
    if not ending_contract:
        return story_floor
    return story_floor + int(ending_contract.min_chars)


def resolve_length_target_context(
    component: str,
    source_text: str,
    *,
    mode: str = "default",
    custom_target_chars: int | None = None,
    supplement_ending: bool = False,
    tv_ending: bool = False,
    source_chars: int | None = None,
) -> dict:
    prefix = "selected" if component == "selected" else "wash"
    source_chars = int(source_chars or count_script_chars(source_text) or 0)
    minimum_output_chars = estimate_story_floor(source_text, source_chars)
    ending_contract = resolve_ending_contract(
        prefix,
        supplement_ending=supplement_ending,
        tv_ending=tv_ending,
    )
    if ending_contract:
        minimum_output_chars += int(ending_contract.min_chars)
    return resolve_script_length_target(
        source_text,
        mode,
        custom_target_chars,
        source_chars=source_chars,
        minimum_output_chars=minimum_output_chars,
    ).as_context()


def build_length_target_context(host, component: str, source_text: str) -> dict:
    prefix = "selected" if component == "selected" else "wash"
    mode = str(getattr(host, f"{prefix}_length_target_mode", "default") or "default").strip().lower()
    custom_target = getattr(host, f"{prefix}_custom_target_chars", None)
    counter = getattr(host, "count_wash_text_chars", None)
    source_chars = counter(source_text) if callable(counter) else count_script_chars(source_text)
    supplement_var = getattr(host, f"{prefix}_supplement_ending_var", None)
    try:
        supplement_ending = bool(supplement_var.get()) if supplement_var is not None else False
    except Exception:
        supplement_ending = False
    tv_ending_var = getattr(host, f"{prefix}_tv_ending_var", None)
    try:
        tv_ending = bool(tv_ending_var.get()) if tv_ending_var is not None else False
    except Exception:
        tv_ending = False
    return resolve_length_target_context(
        prefix,
        source_text,
        mode=mode,
        custom_target_chars=custom_target,
        supplement_ending=supplement_ending,
        tv_ending=tv_ending,
        source_chars=source_chars,
    )


def get_context_length_range(source_chars: int, context: dict | None = None) -> tuple[int, int]:
    context = context or {}
    try:
        word_min = int(context.get("word_min") or 0)
    except (TypeError, ValueError):
        word_min = 0
    try:
        word_max = int(context.get("word_max") or 0)
    except (TypeError, ValueError):
        word_max = 0
    if word_min > 0 or word_max > 0:
        word_min = word_min or word_max
        word_max = max(word_max or word_min, word_min)
        return word_min, word_max
    if source_chars <= 0:
        return 0, 0
    word_min = math.ceil(source_chars * DEFAULT_LENGTH_MIN_RATIO)
    word_max = max(math.floor(source_chars * DEFAULT_LENGTH_MAX_RATIO), word_min)
    return word_min, word_max


def build_length_strategy_contract(context: dict | None, source_chars: int) -> str:
    context = context or {}
    word_min, word_max = get_context_length_range(source_chars, context)
    target_chars = int(context.get("target_chars") or word_min or 0)
    requested = parse_custom_target(context.get("requested_target_chars"))
    adjusted = bool(context.get("target_adjusted_for_story"))
    mode = str(context.get("target_length_mode") or "default")

    if mode == "custom":
        target_line = f"用户自定义目标约 {requested or target_chars} 字，本次本地验收区间为 {word_min}-{word_max} 字。"
    else:
        target_line = f"用户没有自定义字数，沿用默认规则：原稿增加 5%-6%，本次本地验收区间为 {word_min}-{word_max} 字。"

    if adjusted:
        if mode == "custom":
            adjusted_reason = (
                f"用户输入的目标低于完整剧情保底容量，系统不会擅自抬高目标；"
                f"仍按用户目标约 {requested or target_chars} 字执行。"
            )
            direction = (
                adjusted_reason
                + "必须进入目标字数内的主线压缩改写：电影真实对白原样锁定，不能改字、删减、合并或调序；"
                + "只能压缩对白以外的解说层，合并低价值动作、转场、环境铺陈和重复情绪，主线、人物关系、关键决定、反转和结局不能消失。"
            )
        else:
            capped = bool(context.get("target_capped_for_default"))
            if capped:
                adjusted_reason = (
                    f"默认增幅不足以容纳完整剧情，系统启用智能默认目标约 {target_chars} 字，"
                    "但不会无限扩写。"
                )
            else:
                adjusted_reason = f"默认增幅不足以同时容纳完整剧情与已启用的结尾结构，系统启用智能默认目标约 {target_chars} 字。"
            direction = (
                adjusted_reason
                + "字数调整只允许发生在对白以外的解说层；电影真实对白原样锁定，不能改字、删减、合并或调序。"
                + "如果容量仍紧，只能压缩低价值动作细节、环境铺陈、重复情绪、重复转场和不影响因果的支线表达；主线、人物关系、关键决定、反转和结局不能消失。"
            )
    elif target_chars > source_chars:
        direction = (
            "新增字数必须按这个顺序使用：先补原稿遗漏的剧情事实和必要因果桥，再补锚定具体场景的硬深度，最后才做口语节奏润色。"
            "禁止用重复复述、万能影评、情绪套话或同义句拉长；电影真实对白原样锁定，不能为了增字改对白。"
        )
    elif target_chars < source_chars:
        direction = (
            "这是全片分散精简任务，不是删剧情任务。只简化低价值动作细节、环境铺陈、重复情绪、重复转场和不影响因果的支线表达；"
            "主线事件、人物关系变化、关键决定、前因后果、反转、对白证据和结局必须完整保留，结尾不能被集中压缩；电影真实对白原样锁定，不能改字、删减、合并或调序。"
        )
    else:
        direction = "保持剧情颗粒度，只重组表达和提升硬深度，不靠删事件或加空话调整字数；电影真实对白原样锁定，只能调整解说层。"

    return f"""【字数与剧情完整性硬合同】
- {target_line}
- {direction}
- 字数控制的是解说层详略，不是对白层；对白层是原声证据，必须原样保留。
- 字数只是容量预算，不是删除剧情的命令；剧情完整度永远高于贴数字。
- “硬深度”只能写当前场景可验证的原因、代价、潜台词或关系变化，每条必须能指回具体动作、物件、表情、台词或局势；任何能套到别的电影上的空泛判断都删掉。
- 调整长度必须分散到全片，不能在开头一次加完或减完，也不能牺牲最后的结局交代。
- 软件会在本地重新计数；低于 {word_min} 字或高于 {word_max} 字时，只定点补写缺口或压缩低信息句，不得整篇重写。"""


def build_originality_reconstruction_contract() -> str:
    return """【原创重构硬合同】
- 不按原稿逐行、逐句、一一对应改写，也不做同义词替换。先在内部提取事实层：场景、人物、动作、结果、关系变化、因果、对白证据和未交代的衔接。
- 再按连续事件簇重新组织讲述：可以合并同一动作链，也可以拆开关键冲突，但必须保持时间顺序和事实完整。
- 重新决定每段从谁的处境切入、先讲原因还是结果、在哪里停顿、哪里插入判断；不能沿用原稿连续多句的主谓宾顺序、转场位置和情绪落点。
- 相似度只用于成稿后的重复风险检查，不是写作目标。禁止为了追低相似度扩写无关内容、绕写事实或制造新剧情。
- 深度必须“长在戏上”：只写这个场景独有的原因、代价、潜台词或关系变化；删掉“人性复杂、命运弄人、事情没那么简单”这类换片也成立的软分析。"""


def format_estimated_duration(chars: int) -> str:
    seconds = max(0, round(int(chars or 0) * 60 / NARRATION_CHARS_PER_MINUTE))
    minutes, seconds = divmod(seconds, 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def _center_dialog(host, dialog, width: int, height: int) -> None:
    if hasattr(host, "center_dialog"):
        host.center_dialog(dialog, width, height)
        return
    dialog.update_idletasks()
    x = max(0, (dialog.winfo_screenwidth() - width) // 2)
    y = max(0, (dialog.winfo_screenheight() - height) // 2)
    dialog.geometry(f"{width}x{height}+{x}+{y}")


def open_script_length_target_dialog(host, component: str) -> None:
    prefix = "selected" if component == "selected" else "wash"
    if bool(getattr(host, "selected_running" if prefix == "selected" else "wash_running", False)):
        return
    source_text = str(host.get_script() if hasattr(host, "get_script") else "").strip()
    if not source_text:
        messagebox.showinfo("提示", "请先导入或粘贴文案，再设置目标字数。")
        return

    dialog_attr = f"{prefix}_length_target_dialog"
    existing = getattr(host, dialog_attr, None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        existing.focus_force()
        return

    counter = getattr(host, "count_wash_text_chars", None)
    source_chars = counter(source_text) if callable(counter) else count_script_chars(source_text)
    current_mode = str(getattr(host, f"{prefix}_length_target_mode", "default") or "default")
    current_custom = getattr(host, f"{prefix}_custom_target_chars", None)
    minimum_output_chars = _component_minimum_output_chars(host, prefix, source_text, source_chars)
    default_spec = resolve_script_length_target(
        source_text,
        "default",
        source_chars=source_chars,
        minimum_output_chars=minimum_output_chars,
    )
    current_spec = resolve_script_length_target(
        source_text,
        current_mode,
        current_custom,
        source_chars=source_chars,
        minimum_output_chars=minimum_output_chars,
    )

    dialog = tk.Toplevel(host)
    setattr(host, dialog_attr, dialog)
    dialog.title("设置字数")
    dialog.configure(bg="#08101d")
    dialog.transient(host)
    dialog.grab_set()
    dialog.resizable(False, False)
    _center_dialog(host, dialog, 500, 390)
    if hasattr(host, "install_window_manager_app_close"):
        host.install_window_manager_app_close(dialog, dialog.destroy)
    else:
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
    dialog.bind("<Escape>", lambda _event: dialog.destroy())

    colors = getattr(host, "colors", {})
    text_color = colors.get("text", "#f4f7fb")
    muted = colors.get("muted", "#8391a6")
    cyan = colors.get("cyan", "#21d7f3")
    green = colors.get("green", "#17b86a")
    red = colors.get("red", "#f05270")

    shell = tk.Frame(dialog, bg="#08101d", highlightthickness=1, highlightbackground="#22304a")
    shell.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
    shell.columnconfigure(1, weight=1)

    tk.Label(
        shell,
        text="目标字数",
        bg="#08101d",
        fg=text_color,
        font=("Microsoft YaHei UI", 14, "bold"),
        anchor="w",
    ).grid(row=0, column=0, columnspan=3, sticky="ew", padx=20, pady=(18, 4))
    tk.Label(
        shell,
        text="不设置时保持原有规则；自定义只改变本次成稿容量，不会牺牲故事完整性。",
        bg="#08101d",
        fg=muted,
        font=("Microsoft YaHei UI", 9),
        anchor="w",
    ).grid(row=1, column=0, columnspan=3, sticky="ew", padx=20, pady=(0, 16))

    mode_var = tk.StringVar(value=current_spec.mode)
    custom_var = tk.StringVar(value=str(current_custom or ""))
    default_radio = tk.Radiobutton(
        shell,
        text="默认生成",
        value="default",
        variable=mode_var,
        bg="#08101d",
        fg=text_color,
        activebackground="#08101d",
        activeforeground=text_color,
        selectcolor="#111b2b",
        highlightthickness=0,
        font=("Microsoft YaHei UI", 10, "bold"),
        cursor="hand2",
    )
    default_radio.grid(row=2, column=0, sticky="w", padx=(20, 10))
    tk.Label(
        shell,
        text=f"原稿约 {source_chars} 字，预计生成 {default_spec.word_min}-{default_spec.word_max} 字",
        bg="#08101d",
        fg="#a9b8cc",
        font=("Microsoft YaHei UI", 9),
        anchor="w",
    ).grid(row=2, column=1, columnspan=2, sticky="ew", padx=(0, 20))

    custom_radio = tk.Radiobutton(
        shell,
        text="自定义目标",
        value="custom",
        variable=mode_var,
        bg="#08101d",
        fg=text_color,
        activebackground="#08101d",
        activeforeground=text_color,
        selectcolor="#111b2b",
        highlightthickness=0,
        font=("Microsoft YaHei UI", 10, "bold"),
        cursor="hand2",
    )
    custom_radio.grid(row=3, column=0, sticky="w", padx=(20, 10), pady=(14, 0))
    entry = tk.Entry(
        shell,
        textvariable=custom_var,
        bg="#0d1728",
        fg=text_color,
        disabledbackground="#0b1320",
        disabledforeground="#5f6c80",
        insertbackground=cyan,
        relief=tk.FLAT,
        justify=tk.RIGHT,
        font=("Microsoft YaHei UI", 12, "bold"),
        width=12,
    )
    entry.grid(row=3, column=1, sticky="w", ipady=7, pady=(14, 0))
    tk.Label(
        shell,
        text="字",
        bg="#08101d",
        fg=muted,
        font=("Microsoft YaHei UI", 10, "bold"),
    ).grid(row=3, column=2, sticky="w", padx=(8, 20), pady=(14, 0))

    preview = tk.Label(
        shell,
        text="",
        bg="#08101d",
        fg="#ffd863",
        font=("Microsoft YaHei UI", 9),
        anchor="w",
        justify=tk.LEFT,
        wraplength=430,
    )
    preview.grid(row=4, column=0, columnspan=3, sticky="ew", padx=20, pady=(16, 0))
    error_label = tk.Label(
        shell,
        text="",
        bg="#08101d",
        fg=red,
        font=("Microsoft YaHei UI", 9),
        anchor="w",
    )
    error_label.grid(row=5, column=0, columnspan=3, sticky="ew", padx=20, pady=(8, 0))

    def refresh_preview(*_args):
        custom_enabled = mode_var.get() == "custom"
        entry.configure(state=tk.NORMAL if custom_enabled else tk.DISABLED)
        if not custom_enabled:
            error_label.configure(text="")
            if default_spec.adjusted_for_story:
                preview.configure(
                    text=(
                        f"默认增幅装不下完整剧情，智能按 {default_spec.word_min}-{default_spec.word_max} 字执行；"
                        "超出时只压缩解说层，不动原声对白；"
                        f"预计配音时长约 {format_estimated_duration(default_spec.target_chars)}。"
                    ),
                    fg="#ffd863",
                )
                return
            preview.configure(
                text=(
                    f"本次目标 {default_spec.word_min}-{default_spec.word_max} 字，预计配音时长约 "
                    f"{format_estimated_duration(default_spec.target_chars)}。"
                ),
                fg="#9fb2c9",
            )
            return

        requested = parse_custom_target(custom_var.get())
        if requested is None:
            error_label.configure(text="留空或输入无效时，将自动使用默认生成。")
            preview.configure(text="请输入希望生成的目标字数。", fg="#9fb2c9")
            return
        error_label.configure(text="")
        spec = resolve_script_length_target(
            source_text,
            "custom",
            requested,
            source_chars=source_chars,
            minimum_output_chars=minimum_output_chars,
        )
        if spec.adjusted_for_story:
            preview.configure(
                text=(
                    f"目标偏紧，仍按 {spec.word_min}-{spec.word_max} 字验收，不自动抬高；"
                    f"只压缩解说层，原声对白不改不删；预计配音时长约 {format_estimated_duration(spec.target_chars)}。"
                ),
                fg="#ffd863",
            )
        elif requested < source_chars:
            preview.configure(
                text=(
                    f"本次按 {spec.word_min}-{spec.word_max} 字验收，全片均匀精简低价值细节，"
                    f"主线、转折和结局保持完整；预计配音时长约 {format_estimated_duration(spec.target_chars)}。"
                ),
                fg="#ffd863",
            )
        else:
            preview.configure(
                text=(
                    f"本次按 {spec.word_min}-{spec.word_max} 字验收，先补剧情缺口，再补场景硬深度；"
                    f"预计配音时长约 {format_estimated_duration(spec.target_chars)}。"
                ),
                fg="#9fd9bc",
            )

    mode_var.trace_add("write", refresh_preview)
    custom_var.trace_add("write", refresh_preview)
    refresh_preview()

    def confirm():
        selected_mode = mode_var.get()
        custom_target = parse_custom_target(custom_var.get()) if selected_mode == "custom" else None
        if selected_mode == "custom" and custom_target is None:
            selected_mode = "default"
        setattr(host, f"{prefix}_length_target_mode", selected_mode)
        setattr(host, f"{prefix}_custom_target_chars", custom_target if selected_mode == "custom" else None)
        dialog.destroy()

    actions = tk.Frame(shell, bg="#08101d")
    actions.grid(row=6, column=0, columnspan=3, sticky="e", padx=20, pady=(22, 18))
    RoundedTextButton(actions, "取消", dialog.destroy, "#273149", width=78, height=34).pack(side=tk.LEFT, padx=(0, 10))
    RoundedTextButton(actions, "确定", confirm, green, width=86, height=34).pack(side=tk.LEFT)
    dialog.bind("<Return>", lambda _event: confirm())
    if current_spec.mode == "custom":
        entry.focus_set()
        entry.select_range(0, tk.END)
