# -*- coding: utf-8 -*-
"""Independent opening generation and validation for script workspace tasks."""

from __future__ import annotations

import re


OPENING_MIN_CHARS = 150
OPENING_TARGET_CHARS = 165
OPENING_MAX_CHARS = 180

_CODE_FENCE_RE = re.compile(r"^```(?:text|txt|markdown)?\s*|\s*```$", flags=re.IGNORECASE)
_LABEL_RE = re.compile(r"^(?:#+\s*)?(?:开头|爆款开头|深度开头|补开头|独立开头|opening)\s*[：:]?\s*", re.I)
_STORY_INTRO_LABEL_RE = re.compile(r"^(?:#+\s*)?(?:故事引入|起讲承接语|承接语|故事承接|正文引入)\s*[：:]?\s*", re.I)
_SENTENCE_RE = re.compile(r"[^。！？!?]+[。！？!?]?", re.S)
_OPENING_RISK_TERMS = (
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
_ANCHOR_STOP_FRAGMENTS = {
    "一个",
    "前一",
    "一秒",
    "下一",
    "问题",
    "到底",
    "还是",
    "大家",
    "我是",
    "接下",
    "我们",
    "深度",
    "分析",
    "背后",
    "这个",
    "这场",
    "时候",
    "什么",
}


def count_opening_chars(text) -> int:
    return len(re.sub(r"\s+", "", str(text or "")))


def resolve_opening_length_range(context=None, source_text="") -> tuple[int, int, int]:
    """Scale the opening to this task instead of imposing one global length."""
    context = context if isinstance(context, dict) else {}

    def positive_int(*keys):
        for key in keys:
            try:
                value = int(context.get(key) or 0)
            except (TypeError, ValueError):
                continue
            if value > 0:
                return value
        return 0

    explicit_min = positive_int("opening_word_min", "opening_min_chars")
    explicit_target = positive_int("opening_word_target", "opening_target_chars")
    explicit_max = positive_int("opening_word_max", "opening_max_chars")
    if explicit_min or explicit_target or explicit_max:
        target = explicit_target or explicit_min or explicit_max
        low = explicit_min or max(40, int(target * 0.85))
        high = explicit_max or max(low, int(target * 1.15))
        return low, max(low, target), max(high, target)

    script_target = positive_int("requested_target_chars", "target_chars", "word_exact", "word_max")
    basis = script_target or count_opening_chars(source_text)
    if basis and basis <= 700:
        return 55, 70, 90
    if basis and basis <= 1500:
        return 75, 95, 120
    if basis and basis <= 3000:
        return 100, 125, 150
    return 130, 155, 180


def _title_key(text) -> str:
    return re.sub(r"\s+", "", str(text or "").strip().strip("《》"))


def _compact_text(text) -> str:
    return re.sub(r"\s+", "", str(text or ""))


def clean_opening_text(text) -> str:
    clean = str(text or "").strip().lstrip("\ufeff")
    clean = _CODE_FENCE_RE.sub("", clean).strip()
    clean = clean.replace("**", "").replace("__", "").replace("`", "").strip()
    clean = _LABEL_RE.sub("", clean, count=1).strip()
    lines = []
    for raw_line in clean.splitlines():
        line = str(raw_line or "").strip()
        if not line:
            continue
        line = re.sub(r"^\s*(?:[-*•]|\d+[.、)])\s*", "", line).strip()
        line = _LABEL_RE.sub("", line, count=1).strip()
        if line:
            lines.append(line)
    clean = "\n".join(lines).strip()
    if not clean:
        return ""
    sentences = [match.group(0).strip() for match in _SENTENCE_RE.finditer(clean) if match.group(0).strip()]
    if len(sentences) >= 3:
        return "\n".join(sentences).strip()
    return clean


def clean_story_intro_text(text) -> str:
    clean = str(text or "").strip().lstrip("\ufeff")
    clean = _CODE_FENCE_RE.sub("", clean).strip()
    clean = clean.replace("**", "").replace("__", "").replace("`", "").strip()
    clean = _STORY_INTRO_LABEL_RE.sub("", clean, count=1).strip()
    if not clean:
        return ""
    lines = []
    for raw_line in clean.splitlines():
        line = str(raw_line or "").strip()
        if not line:
            continue
        line = re.sub(r"^\s*(?:[-*•]|\d+[.、)])\s*", "", line).strip()
        line = _STORY_INTRO_LABEL_RE.sub("", line, count=1).strip()
        if line:
            lines.append(line)
    clean = " ".join(lines).strip()
    if not clean:
        return ""
    if re.search(r"(大家好|我是|接下来让我们|深度分析|好了今天就聊到这里)", clean):
        return ""
    sentence = next((match.group(0).strip() for match in _SENTENCE_RE.finditer(clean) if match.group(0).strip()), "")
    sentence = sentence or clean
    sentence = re.sub(r"\s+", "", sentence).strip("，,；;：: ")
    if not sentence:
        return ""
    if not re.search(r"[。！？!?]$", sentence):
        sentence += "。"
    return sentence


def _dialogue_role_from_line(line) -> str:
    match = re.match(r"^\[([^\]\r\n]{1,24})\]\s*\S+", str(line or "").strip())
    return match.group(1).strip() if match else ""


def _normalize_scene_hint(text) -> str:
    hint = str(text or "").strip()
    hint = re.sub(r"^\[[^\]\r\n]{1,24}\]\s*", "", hint).strip()
    hint = re.sub(r"^(?:镜头|画面|时间|故事线)\s*(?:来到|转到|切到|回到|倒回|拉回|拨回)\s*", "", hint).strip()
    hint = re.sub(r"^(?:故事|事情|这事|这一切)\s*(?:要从|得从|还得从|要先从|先从)\s*", "", hint).strip()
    hint = re.sub(r"(?:说起|讲起|开始|展开)[。！？!?；;]*$", "", hint).strip()
    hint = re.split(r"[。！？!?；;\n]", hint, maxsplit=1)[0].strip("，,：:；;。！？!? ")
    hint = re.sub(r"\s+", "", hint)
    if len(hint) > 36:
        hint = hint[:36].rstrip("，,：:；;、")
    return hint


def build_fallback_story_intro(
    source_text,
    opening_style="",
    is_dialogue_line=None,
    is_opening_label_line=None,
) -> str:
    roles = []
    metadata_pattern = re.compile(r"^\s*(?:电影名|片名|署名|作者|标题|原稿|文案|修改前|修改后|文件名)\s*[:：]", re.I)
    for raw_line in str(source_text or "").splitlines()[:24]:
        line = str(raw_line or "").strip()
        if not line:
            continue
        if metadata_pattern.match(line):
            continue
        if callable(is_opening_label_line) and is_opening_label_line(line):
            continue
        if line.startswith("[增量") or line.startswith("【"):
            continue
        if callable(is_dialogue_line) and is_dialogue_line(line):
            role = _dialogue_role_from_line(line)
            if role and role not in roles:
                roles.append(role)
            continue
        if re.match(r"^\[[^\]\r\n]{1,24}\]", line):
            continue
        hint = _normalize_scene_hint(line)
        if 4 <= len(hint) <= 36:
            style = str(opening_style or "")
            if "镜头" in style or "事件" in style:
                return clean_story_intro_text(f"镜头先落到{hint}。")
            if "如果" in style or "试想" in style:
                return clean_story_intro_text(f"要看懂这场选择，得先从{hint}说起。")
            return clean_story_intro_text(f"故事先从{hint}说起。")
    if len(roles) >= 2:
        return clean_story_intro_text(f"故事先从{roles[0]}和{roles[1]}这场对话说起。")
    if len(roles) == 1:
        return clean_story_intro_text(f"故事先从{roles[0]}出场这一刻说起。")
    return "故事先从开场这一幕说起。"


def _source_initial_scene_excerpt(source_text, max_lines=8, char_limit=260) -> str:
    lines = []
    chars = 0
    metadata_pattern = re.compile(r"^\s*(?:电影名|片名|署名|作者|标题|原稿|文案|修改前|修改后|文件名)\s*[:：]", re.I)
    for raw_line in str(source_text or "").splitlines():
        line = str(raw_line or "").strip()
        if not line or metadata_pattern.match(line):
            continue
        lines.append(line)
        chars += len(_compact_text(line))
        if len(lines) >= max_lines or chars >= char_limit:
            break
    return "\n".join(lines).strip()


def _source_anchor_fragments(source_text) -> list[str]:
    anchor = _source_initial_scene_excerpt(source_text)
    compact = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", anchor)
    fragments = []
    for size in (4, 3, 2):
        for index in range(0, max(len(compact) - size + 1, 0)):
            fragment = compact[index : index + size]
            if fragment in _ANCHOR_STOP_FRAGMENTS:
                continue
            if any(token in fragment for token in ("台词", "对白", "原稿")):
                continue
            if fragment not in fragments:
                fragments.append(fragment)
        if len(fragments) >= 18:
            break
    return fragments[:24]


def get_opening_source_grounding_issue(opening_text, source_text, context=None) -> str:
    opening = clean_opening_text(opening_text)
    if not opening or not str(source_text or "").strip():
        return ""
    opening_compact = _compact_text(opening)
    source_compact = _compact_text(source_text)
    missing_terms = [
        term
        for term in _OPENING_RISK_TERMS
        if term in opening_compact and term not in source_compact
    ]
    if missing_terms:
        return "开头出现原稿未提供的信息：" + "、".join(missing_terms[:4])

    first_sentence = next(
        (match.group(0).strip() for match in _SENTENCE_RE.finditer(opening) if match.group(0).strip()),
        "",
    )
    first_compact = _compact_text(first_sentence[:120])
    fragments = _source_anchor_fragments(source_text)
    if fragments and not any(fragment in first_compact for fragment in fragments):
        return "开头第一句没有落在原稿开场人物、动作或现场冲突上"
    return ""


def validate_opening_text(text, context=None, source_text=None):
    opening = clean_opening_text(text)
    if not opening:
        raise RuntimeError("独立开头为空。")
    compact = re.sub(r"\s+", "", opening)
    char_count = count_opening_chars(opening)
    reasons = []
    opening_min, _opening_target, opening_max = resolve_opening_length_range(context, source_text or "")
    if not opening_min <= char_count <= opening_max:
        reasons.append(f"开头字数未达标，当前约 {char_count} 字，本次要求 {opening_min}-{opening_max} 字")
    if compact.startswith("大家好"):
        reasons.append("开头不能先打招呼，必须先给冲突钩子")
    tension_markers = ("？", "?", "为什么", "怎么", "却", "偏偏", "没想到", "麻烦", "风险", "代价", "真相", "选择")
    if not any(marker in compact for marker in tension_markers):
        reasons.append("开头没有建立具体冲突、异常或待回答的问题")
    legacy_markers = ("前一秒", "下一秒", "问题来了", "到底是", "还是", "当信任被", "接下来让我们深度分析")
    if sum(marker in compact for marker in legacy_markers) >= 5:
        reasons.append("开头仍在套用旧版固定四句模板")
    movie_name = _title_key((context or {}).get("movie_name") or "")
    if movie_name and movie_name != "这部作品" and f"《{movie_name}》" not in compact:
        reasons.append(f"没有带出片名《{movie_name}》")
    presenter_name = str((context or {}).get("presenter_name") or (context or {}).get("presenter_profile") or "").strip()
    if presenter_name and presenter_name not in compact:
        reasons.append(f"没有自然带出署名“{presenter_name}”")
    if re.search(r"(首先|其次|最后|综上|本文|本片主要讲述|以下是|开头如下|标题)", compact):
        reasons.append("开头出现书面化或过程化表达")
    if re.search(r"^\[[^\]\r\n]{1,24}\]", opening):
        reasons.append("独立开头不能输出角色对白行")
    grounding_issue = get_opening_source_grounding_issue(opening, source_text, context=context)
    if grounding_issue:
        reasons.append(grounding_issue)
    if reasons:
        raise RuntimeError("；".join(reasons))
    return opening


def _source_excerpt(source_text, limit=4200) -> str:
    lines = [line.strip() for line in str(source_text or "").splitlines() if line.strip()]
    text = "\n".join(lines)
    if len(text) <= limit:
        return text.strip()
    part = max(limit // 3, 800)
    middle_start = max((len(text) - part) // 2, part)
    return "\n".join(
        [
            text[:part].strip(),
            "……【原稿中段】……",
            text[middle_start : middle_start + part].strip(),
            "……【原稿结尾】……",
            text[-part:].strip(),
        ]
    ).strip()


def build_opening_messages(source_text, component, context=None, original_opening=""):
    context = dict(context or {})
    movie_name = str(context.get("movie_name") or "这部作品").strip().strip("《》") or "这部作品"
    presenter_name = str(context.get("presenter_name") or context.get("presenter_profile") or "述影").strip() or "述影"
    opening_style = str(context.get("opening_style") or "自动选择").strip() or "自动选择"
    reference_link = str(context.get("reference_link") or "").strip()
    component_label = "爆款洗稿" if str(component).lower() == "wash" else "精选作品"
    original_block = str(original_opening or "").strip()
    original_note = f"\n【原声对白开头，必须理解但不要改写】\n{original_block}\n" if original_block else ""
    initial_scene = _source_initial_scene_excerpt(source_text)
    opening_min, opening_target, opening_max = resolve_opening_length_range(context, source_text)
    system = (
        "你是述影影视解说的专职开头撰稿人。"
        "本任务只生成开头，不生成正文、不生成结尾、不输出解释。"
        "开头必须像短视频口播，不要写成影评摘要、标题、报告或过程说明。"
        "所有人物、事件、悬念和主题判断只能来自用户给的原稿，不允许用片名、历史常识或外部资料补剧情。"
    )
    user = f"""请为{component_label}单独生成一个可锁定的解说开头。

写作任务：
一、第一句落在原稿首场戏的具体人物、动作或异常结果上，让观众立刻进入现场。
二、从这场戏自然建立一个具体问题、风险或关系压力，但不要提前给出后文真相。
三、用新的叙述角度和口播节奏组织三到六个自然句，不照搬原稿句式，也不套固定四句模板。
四、署名“{presenter_name}”和片名《{movie_name}》需要自然出现一次，并顺滑接回正文第一场戏；不强制使用固定自我介绍或“深度分析”句式。

验收要求：
- 只输出开头正文。本次根据整篇文案实际目标，开头约 {opening_target} 字，允许 {opening_min}-{opening_max} 字。
- 第一行不能先打招呼或先报片名；直接写当前影片首场戏的具体异常、冲突或人物压力。
- 禁止机械套用“前一秒/下一秒、问题来了、到底是/还是、当……被……、接下来让我们深度分析”的整组旧模板。
- 片名、人物、事件、主题必须来自原稿或用户上下文；不要编造原稿没有的死因、结局、人物关系或极端行为。
- 第一句必须贴住【原稿开场锚点】里的具体人物、动作或现场冲突；可以做悬念，但不要把后文历史主线、结局答案或外部常识提前写成第一句。
- 真凶、幕后、真实身份、死亡、替身、叛徒、卧底和最终结局等答案式信息，只有原稿已经在对应位置明确揭示时才允许写。
- 如果原稿首场只给出局部误会、动作或试探，悬念就围绕当前现场写，不要自动升级成后文主线或宏大结论。
- 不要输出标题、编号、Markdown、解释、字数统计、角色对白行。
- 开头结束后正文会由软件单独生成，你不要继续往下写。

片名：{movie_name}
署名/IP：{presenter_name}
开头风格：{opening_style}
对标链接：{reference_link or "未填写"}
{original_note}
【原稿开场锚点】
{initial_scene}

【原稿/剧情上下文】
{_source_excerpt(source_text)}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_opening_retry_messages(source_text, component, previous_opening, reason, context=None, original_opening=""):
    messages = build_opening_messages(source_text, component, context=context, original_opening=original_opening)
    messages.extend(
        [
            {"role": "assistant", "content": str(previous_opening or "").strip()},
            {
                "role": "user",
                "content": (
                    f"上一版开头验收未通过：{str(reason or '').strip()}。\n"
                    "请只重写开头，不要解释。保留首场戏事实，换一个自然钩子结构，并按本次动态字数范围输出。"
                ),
            },
        ]
    )
    return messages


def _first_source_role(source_text) -> str:
    roles = []
    for raw_line in str(source_text or "").splitlines():
        role = _dialogue_role_from_line(raw_line)
        if role and role not in roles:
            roles.append(role)
    return roles[0] if roles else "这个人"


def _fallback_scene_lines(source_text) -> tuple[str, str]:
    lines = []
    for raw_line in _source_initial_scene_excerpt(source_text).splitlines():
        line = re.sub(r"^\[[^\]\r\n]{1,24}\]\s*", "", str(raw_line or "").strip())
        line = line.strip("，,。！？!?；;：: ")
        if line and line not in lines:
            lines.append(line)
        if len(lines) >= 2:
            break
    first = lines[0] if lines else "眼前的局面还没稳住"
    second = lines[1] if len(lines) > 1 else "现场气氛突然变得不对劲"
    return first, second


def build_fallback_opening(context=None, source_text=""):
    context = dict(context or {})
    movie_name = str(context.get("movie_name") or "这部作品").strip().strip("《》") or "这部作品"
    presenter_name = str(context.get("presenter_name") or context.get("presenter_profile") or "述影").strip() or "述影"
    opening_min, _opening_target, opening_max = resolve_opening_length_range(context, source_text)
    if str(source_text or "").strip():
        role = _first_source_role(source_text)
        first, second = _fallback_scene_lines(source_text)
        short = (
            f"{first}，{second}。\n"
            f"{role}接下来怎么回应，才是这场局面真正的悬念。\n"
            f"我是{presenter_name}，这次从《{movie_name}》的这个现场讲起。"
        )
        if opening_max <= 120:
            return short
        if opening_max <= 150:
            return (
                f"{first}，{second}，现场最反常的地方就在这里。\n"
                f"{role}为什么会在这个时候作出回应，答案只能跟着后面的局势继续看。\n"
                f"我是{presenter_name}，这次从《{movie_name}》的这场戏讲起，看眼前的压力如何推着人物走向下一步。"
            )
        return (
            f"{first}，{second}，现场最反常的地方就在这里。\n"
            f"{role}看似只是在应付眼前局面，可他的下一步选择，会直接改变身边人的判断。\n"
            "观众此刻知道的还不够多，但这场压力已经把人物关系推向了新的方向。\n"
            f"我是{presenter_name}，这次就从《{movie_name}》的这场戏讲起，看{role}如何把眼前的麻烦一步步推成更难收场的局面。"
        )
    fallback = f"眼前的局面突然失去控制，人物接下来的选择会带来什么代价？我是{presenter_name}，这次从《{movie_name}》的开场讲起。"
    if len(_compact_text(fallback)) < opening_min:
        fallback += "先看他如何回应眼前的压力，再看这一步为什么会改变后面的关系。"
    return fallback


def generate_contract_opening(
    api,
    ai_manager_factory,
    model,
    source_text,
    component,
    context=None,
    original_opening="",
):
    manager = ai_manager_factory(api)
    previous = ""
    last_error = ""
    for attempt in range(3):
        if attempt == 0:
            messages = build_opening_messages(source_text, component, context=context, original_opening=original_opening)
        else:
            messages = build_opening_retry_messages(
                source_text,
                component,
                previous,
                last_error,
                context=context,
                original_opening=original_opening,
            )
        response = manager.chat(
            messages,
            model=str(model or "").strip(),
            temperature=0.25,
            max_tokens=700,
            retries=0,
            retry_delays=(),
            task_kind=f"{str(component or '').strip().lower() or 'script'}_opening",
        )
        opening = clean_opening_text(api.extract_text(response))
        previous = opening
        try:
            return validate_opening_text(opening, context=context, source_text=source_text)
        except RuntimeError as error:
            last_error = str(error)
    fallback = build_fallback_opening(context, source_text=source_text)
    return validate_opening_text(fallback, context=context, source_text=source_text)


def _compact_prefix_end_index(text, compact_prefix):
    if not compact_prefix:
        return None
    matched = []
    for index, char in enumerate(str(text or "")):
        if char.isspace():
            continue
        matched.append(char)
        current = "".join(matched)
        if current != compact_prefix[: len(current)]:
            return None
        if len(current) >= len(compact_prefix):
            return index + 1
    return None


def strip_locked_opening_from_body(body_text, opening_text):
    body = str(body_text or "").strip()
    opening = str(opening_text or "").strip()
    if not body or not opening:
        return body
    body_compact = re.sub(r"\s+", "", body)
    opening_compact = re.sub(r"\s+", "", opening)
    if opening_compact and body_compact.startswith(opening_compact):
        end_index = _compact_prefix_end_index(body, opening_compact)
        if end_index is not None:
            return body[end_index:].lstrip()
    first_sentence = re.match(r"^(.{12,120}?[。！？!?])", opening, re.S)
    if first_sentence:
        prefix = re.sub(r"\s+", "", first_sentence.group(1))
        if prefix and body_compact.startswith(prefix):
            end_index = _compact_prefix_end_index(body, prefix)
            if end_index is not None:
                return body[end_index:].lstrip()
    return body


def strip_story_intro_from_body(body_text, intro_text):
    body = str(body_text or "").strip()
    intro = str(intro_text or "").strip()
    if not body or not intro:
        return body
    body_compact = re.sub(r"\s+", "", body)
    intro_compact = re.sub(r"\s+", "", intro)
    if intro_compact and body_compact.startswith(intro_compact):
        end_index = _compact_prefix_end_index(body, intro_compact)
        if end_index is not None:
            return body[end_index:].lstrip()
    first_sentence = next((match.group(0).strip() for match in _SENTENCE_RE.finditer(intro) if match.group(0).strip()), "")
    prefix = re.sub(r"\s+", "", first_sentence)
    if prefix and body_compact.startswith(prefix):
        end_index = _compact_prefix_end_index(body, prefix)
        if end_index is not None:
            return body[end_index:].lstrip()
    return body


def compose_opening_body(original_opening="", opening_text="", body_text="", intro_text=""):
    parts = []
    original = str(original_opening or "").strip()
    opening = str(opening_text or "").strip()
    intro = clean_story_intro_text(intro_text)
    body = strip_story_intro_from_body(strip_locked_opening_from_body(body_text, opening), intro)
    if original:
        parts.append(original)
    if opening:
        parts.append(opening)
    if intro:
        body_compact = re.sub(r"\s+", "", body)
        intro_compact = re.sub(r"\s+", "", intro)
        if intro_compact and not body_compact.startswith(intro_compact):
            parts.append(intro)
    if body:
        parts.append(body)
    return "\n\n".join(part for part in parts if part).strip()


def strip_independent_opening_from_delivery(text, original_opening="", opening_text="", intro_text=""):
    body = str(text or "").strip()
    body = strip_locked_opening_from_body(body, original_opening)
    body = strip_locked_opening_from_body(body, opening_text)
    body = strip_story_intro_from_body(body, intro_text)
    return body.strip()


def build_reserved_body_context(context=None, reserved_chars=0):
    body_context = dict(context or {})
    try:
        reserved = max(int(reserved_chars or 0), 0)
    except (TypeError, ValueError):
        reserved = 0
    body_context["reserved_section_chars"] = reserved
    if reserved <= 0:
        return body_context
    for key in ("word_min", "word_max", "target_chars"):
        try:
            value = int(body_context.get(key) or 0)
        except (TypeError, ValueError):
            value = 0
        if value > 0:
            body_context[key] = max(1, value - reserved)
    try:
        word_min = int(body_context.get("word_min") or 0)
        word_max = int(body_context.get("word_max") or 0)
    except (TypeError, ValueError):
        return body_context
    if word_min and word_max and word_min > word_max:
        body_context["word_min"] = word_max
    return body_context
