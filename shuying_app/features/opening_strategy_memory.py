# -*- coding: utf-8 -*-
"""Opening strategy library, fatigue memory, and prompt helpers.

This module is intentionally independent from video recognition. It only guides
script-writing prompts for selected scripts and hot wash scripts.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from shuying_app.config import paths as runtime_paths


MEMORY_DIR = runtime_paths.runtime_state_dir() / "opening_strategy_memory"
MEMORY_PATH = MEMORY_DIR / "opening_history.json"
MAX_RECORDS = 80


OPENING_STRATEGIES: tuple[tuple[str, str], ...] = (
    ("对白开头", "只在用户手动选择时使用真实 [角色名] 台词开头；对白后接一段与整篇长度相称的解说承接，提出问题并留下悬念。"),
    ("高能事件式", "直接把最有冲击的事件放在前面，但要让观众知道反常点，并用问题收住。"),
    ("反差式", "先写人物身份、处境或行为的强反差，再提出这个反差为什么会发生的问题。"),
    ("悬念式", "先抛一个贴剧情的具体问题，让观众想知道原因，不能问空泛问题。"),
    ("代入式", "把观众放进角色身份或具体情境里，用两难选择制造问题，但不能每次都套同一句。"),
    ("冲突式", "一开头就摆出双方矛盾，并追问这场冲突为什么收不住。"),
    ("结果倒推式", "先给一个后果或结局画面，再追问它为什么会发生，不要提前解释透。"),
    ("金句观点式", "先给一句有态度的短判断，但必须马上落回人物问题，不能写成主题总结。"),
    ("人物标签式", "先给主角一个鲜明处境标签，再提出他为什么会被推到这个局面。"),
    ("新闻播报式", "像真实事件通报一样开场，但必须追问事件背后的反常原因。"),
    ("情绪痛点式", "从观众能共情的损失、亲情、背叛或失控切入，再抛出人物怎么选的问题。"),
    ("名场面式", "直接选影片里最有记忆点的画面作为开头，并把画面背后的悬念留给正文。"),
    ("宿命感开头", "适合兄弟反目、复仇、悲剧、命运错位类故事，但必须提出旧账为何爆发的问题。"),
    ("疑问钩子式", "用一个具体到人物选择的问题制造停留，问题必须贴剧情且不能马上回答。"),
    ("爽点开头", "先写主角强势反击、公开宣战或局势翻盘的爽点，再追问爽点背后的代价。"),
    ("黑化开头", "适合主角从克制走向极端、从正常生活滑向失控的故事，要追问他为什么变成这样。"),
    ("人情世故式", "从人物关系、潜台词、恩怨和面子里切入，但必须抛出这笔账怎么收场的问题。"),
)

STRATEGY_NAMES = tuple(name for name, _desc in OPENING_STRATEGIES)

MOJIBAKE_STYLE_ALIASES = {
    "�԰׿�ͷ": "对白开头",
    "����ͷ": "对白开头",
    "�Զ�ѡ��": "",
    "自动选择": "",
}


def normalize_opening_style_name(style: str) -> str:
    style = str(style or "").strip()
    if not style:
        return ""
    if style in MOJIBAKE_STYLE_ALIASES:
        return MOJIBAKE_STYLE_ALIASES[style]
    if style in STRATEGY_NAMES:
        return style
    for name in STRATEGY_NAMES:
        if name in style:
            return name
    if "对白" in style or "台词" in style:
        return "对白开头"
    return style


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", str(text or ""))


def _clean_reference_line(text: str) -> str:
    value = str(text or "").strip()
    if not value:
        return ""
    if "�" not in value and "ѧϰ" not in value:
        return value
    tail = value.split("：")[-1].strip()
    tail = tail if tail and tail != value else ""
    if not tail or "�" in tail:
        return ""
    return f"- 学习库开头结构参考：只学习信息组织方式，不复用句子：{tail}"


def _read_memory() -> list[dict]:
    try:
        data = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = data.get("records") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return []
    return [item for item in rows if isinstance(item, dict)]


def _write_memory(records: list[dict]) -> None:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "records": records[-MAX_RECORDS:]}
    MEMORY_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def classify_opening_strategy(opening: str) -> str:
    text = _compact(opening)
    if not text:
        return "人物标签式"
    first_line = next((line.strip() for line in str(opening or "").splitlines() if line.strip()), "")
    if re.match(r"^\[[^\]\r\n]{1,16}\]\s*\S+", first_line):
        return "对白开头"
    if re.search(r"(如果你是|假如你是|要是你是|换成你|试想一下|想象一下|你试着想)", text):
        return "代入式"
    if re.search(r"(一个男人|一个女人|一个父亲|一个母亲|一个孩子|这个男人|这个女人)", text):
        return "人物标签式"
    if re.search(r"(新闻|警方|全城|震动|公开|悬赏|通报|报道|一则)", text):
        return "新闻播报式"
    if re.search(r"(最后|最终|结局|多年后|回到|倒回|这一切都要从)", text):
        return "结果倒推式"
    if re.search(r"(兄弟|仇人|命运|宿命|多年旧账|旧账)", text):
        return "宿命感开头"
    if re.search(r"(白天|晚上|表面|背地|看起来|实际上|却|反差)", text):
        return "反差式"
    if re.search(r"(为什么|到底|谁能想到|没人想到|可没人想过)", text):
        return "悬念式"
    if re.search(r"(对上|反目|开枪|追着|撕破脸|矛盾|冲突)", text):
        return "冲突式"
    if re.search(r"(悬赏|宣战|砸出|反击|翻盘|不忍了)", text):
        return "爽点开头"
    if re.search(r"(疯了|黑化|失控|极端|彻底变了)", text):
        return "黑化开头"
    if re.search(r"(关系|面子|恩情|兄弟情|潜台词|人情)", text):
        return "人情世故式"
    if re.search(r"(最|真正|有些人|不是.+而是|这件事)", text):
        return "金句观点式"
    if re.search(r"(雨夜|出租屋|走廊|病房|地铁|赛车场|房间|门口|电话)", text):
        return "名场面式"
    if re.search(r"(突然|开局|这天|刚一|冲进|赶到|电话)", text):
        return "高能事件式"
    return "人物标签式"


def classify_opening_pattern_family(opening: str) -> str:
    text = _compact(opening)
    if re.search(r"(如果你是|假如你是|要是你是|换成你)", text):
        return "如果你是结构"
    if re.search(r"(试想一下|想象一下|你试着想|想一想)", text):
        return "试想一下结构"
    if re.search(r"(一个男人|一个女人|一个父亲|一个母亲|一个孩子)", text):
        return "一个人结构"
    return classify_opening_strategy(opening)


def infer_opening_strategy_candidates(source_text: str, original_opening: str = "") -> list[str]:
    text = _compact(source_text)
    candidates: list[str] = []
    if str(original_opening or "").strip():
        candidates.extend(["对白开头", "名场面式"])
    checks: tuple[tuple[str, str], ...] = (
        ("新闻播报式", r"(警方|警察|犯罪|悬赏|毒贩|富豪|全城|公开|调查|案件|通报)"),
        ("冲突式", r"(兄弟|仇人|反目|对峙|开枪|追着|背叛|矛盾|争吵)"),
        ("宿命感开头", r"(二十年|多年|命运|宿命|复仇|兄弟|父亲|儿子|妻子)"),
        ("名场面式", r"(雨夜|出租屋|赛车场|地铁|病房|走廊|房间|电话|车窗)"),
        ("结果倒推式", r"(最后|结局|最终|真相|坠楼|丧命|下场|代价)"),
        ("反差式", r"(白天|晚上|富豪|慈善|洗白|上岸|表面|背地|却|竟然)"),
        ("代入式", r"(你是|如果|假如|换成你|试想|想象|选择|怎么办|该不该|救谁)"),
        ("情绪痛点式", r"(父亲|母亲|孩子|妻子|爱人|崩溃|失望|绝望|痛苦)"),
        ("爽点开头", r"(悬赏|宣战|反击|砸出|翻盘|报复|追着)"),
        ("黑化开头", r"(疯|失控|极端|黑化|崩溃|逼上绝路)"),
        ("人情世故式", r"(叔叔|兄弟情|恩情|面子|社团|江湖|关系|潜台词)"),
        ("疑问钩子式", r"(为什么|怎么办|选择|到底|谁|真相)"),
    )
    for name, pattern in checks:
        if re.search(pattern, text):
            candidates.append(name)
    if not candidates:
        candidates.extend(["高能事件式", "人物标签式", "悬念式", "反差式"])
    unique: list[str] = []
    for item in candidates:
        if item not in unique:
            unique.append(item)
    for fallback in ("高能事件式", "悬念式", "人物标签式", "金句观点式", "名场面式"):
        if len(unique) >= 6:
            break
        if fallback not in unique:
            unique.append(fallback)
    return unique[:6]


def _recent_records(mode: str = "", limit: int = 10) -> list[dict]:
    records = _read_memory()
    if mode:
        records = [row for row in records if row.get("mode") == mode]
    return records[-limit:]


def build_fatigue_instruction(mode: str = "", limit: int = 8) -> str:
    recent = _recent_records(mode, limit=limit)
    if not recent:
        return "最近暂无稳定开头策略记忆：本次按当前剧情选择最贴合的开头结构。"
    families = [str(row.get("pattern_family") or row.get("strategy") or "").strip() for row in recent]
    families = [item for item in families if item]
    counts = Counter(families)
    tired = [name for name, count in counts.items() if count >= 2]
    last = families[-1] if families else ""
    if last and last not in tired:
        tired.append(last)
    recent_text = "、".join(families[-5:])
    if not tired:
        return f"最近开头结构记录：{recent_text}。本次不要机械复刻上一稿句式。"
    tired_text = "、".join(tired[:4])
    return (
        f"最近开头结构记录：{recent_text}。\n"
        f"疲劳降权：{tired_text} 最近使用较多或刚刚用过，它们不是禁用项；"
        "如果用户明确要求或当前影片特别适合，可以继续用，但默认优先换成其他同样贴剧情的结构。"
    )


def build_opening_strategy_instruction(
    source_text: str,
    original_opening: str = "",
    *,
    mode: str = "",
    length_instruction: str = "",
    reference_lines: Iterable[str] | None = None,
    preferred_style: str = "",
) -> str:
    candidates = infer_opening_strategy_candidates(source_text, original_opening)
    preferred_style = normalize_opening_style_name(preferred_style)
    if preferred_style and preferred_style in STRATEGY_NAMES:
        candidates = [preferred_style] + [item for item in candidates if item != preferred_style]
    library = "\n".join(f"- {name}：{desc}" for name, desc in OPENING_STRATEGIES)
    candidate_lines = "\n".join(
        f"- {name}：{dict(OPENING_STRATEGIES).get(name, '按剧情事实选择具体入口。')}"
        for name in candidates
    )
    refs = [_clean_reference_line(item) for item in (reference_lines or [])]
    refs = [item for item in refs if item]
    if not refs:
        refs = ["- 学习库样稿结构参考：只学习如何从画面、人物压力和剧情矛盾切入，不复用样稿句子。"]
    fatigue = build_fatigue_instruction(mode)
    if preferred_style and preferred_style in STRATEGY_NAMES:
        preferred_instruction = (
            f"用户已手动选择开头风格：{preferred_style}。本次优先按这个结构写；"
            "除非用户提示词里另有更明确的开头要求，才以用户提示词为准。"
        )
    else:
        preferred_instruction = (
            "用户未手动选择开头风格：本次按剧情自动选择，并结合最近使用记录做疲劳降权。"
            "未手动选择“对白开头”时，开头禁止出现任何 [角色名] 台词行，不自动抽对白，不编台词，不把正文对白挪到开头。"
        )
    dialogue_rule = ""
    if preferred_style == "对白开头":
        if str(original_opening or "").strip():
            dialogue_rule = (
                "\n对白开头专门规则：软件已经拆出原稿最前面的真实原声对白开头，必须原样使用这组开场连续对白。"
                "不要从后文另挑对白提前搬到开头，不能拼接不同时间线的台词，不能编造原片没有的台词。"
                "对白结束后必须接一段与整篇长度相称的解说承接开头，再进入正文。"
            )
        else:
            dialogue_rule = (
                "\n对白开头专门规则：只能使用原稿或识别证据里真实存在的 [角色名] 台词。"
                "没有软件拆出的原声开头时，才从全篇真实对白里选择最有冲突、最有记忆点、最能立住人物关系的一组。"
                "只能选同一场连续对白，不能拼接不同时间线的台词，不能编造原片没有的台词，不能提前泄露结局答案。"
                "对白结束后必须接一段与整篇长度相称的解说承接开头，再进入正文。"
            )
    return (
        "【开头钩子写作逻辑】\n"
        "先读用户提示词：如果用户明确指定开头风格、句式或结构，用户要求优先；下面策略只做底层写作选择，不覆盖用户。\n"
        f"{preferred_instruction}{dialogue_rule}\n"
        "底层硬规则：补开头不是单独写标题，而是完整成稿里的高级感深度解说开头。\n"
        "输出前必须先在内部通读原稿全篇，反推出全篇核心冲突、人物困境、结局带出的主题、正文第一场戏承接点，再写开头。\n"
        "开头长度按当前整篇文案的实际目标动态确定；如果前面有真实对白开头，只计算对白后的解说承接段，不计算对白本身。\n"
        "第一句或前两句必须提出一个观众能立刻听懂的具体问题，并留下悬念；问题要贴人物选择、剧情冲突或结局反差，不能空泛。\n"
        "开头可以提炼主题方向，但不能提前说透答案，不能提前剧透结局，也不能写成影评摘要或 AI 总结。\n"
        "禁止先报片名、先打招呼、先寒暄；不要一开头写“大家好我是”“今天讲”“恭喜你又刷到”等开场白。\n"
        "署名和片名需要出现时，在开头后半段自然带出一次，再顺滑接入正文第一场戏；不要强制每篇使用同一句自我介绍或固定过渡句。\n"
        "正文第一句不能突然跳人、跳场、跳时间；如果开头提出的是全篇主题，正文开头要先回到原稿第一场戏，用一两句把观众带进故事。\n"
        "不要写“下面进入正文”“接下来开始剧情”这种机械提示；过渡衔接要像真人口播自然滑入剧情。\n"
        "开头断句必须适合配音：一行是一句完整自然口播句，不要把完整句拆成多个短词组，也不要用顿号堆叠快节奏并列句。\n"
        "禁止三连标签句，例如“讲A、讲B、讲C”“有A、有B、有C”“不是A、不是B、而是C”；并列信息要改成自然完整口语句。\n"
        "开头涉及犯罪、悬赏、毒品、冲突时必须克制表达，避免刺激词，改成可口播说法。\n"
        "必须根据当前影片的真实开场、核心冲突、人物关系和名场面，从策略库里暗中选一个最合适结构；成稿里不要写策略名。\n"
        f"当前可优先考虑的结构：{'、'.join(candidates)}。\n"
        f"当前候选结构说明：\n{candidate_lines}\n"
        f"完整策略库：\n{library}\n"
        f"{length_instruction}\n"
        "开头必须有具体角色、具体场景、具体动作、具体压力和继续听下去的理由，不能像 AI 影评导语。\n"
        "避免把同一个开头壳子反复套用；同一部作品多次生成，也要在不违背剧情的前提下换入口、句式和承接方式。\n"
        f"{fatigue}\n"
        + "\n".join(refs)
    )


def record_opening_strategy(mode: str, text: str, *, movie_name: str = "", presenter_name: str = "") -> None:
    opening = extract_opening_excerpt(text)
    if not opening:
        return
    record = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "mode": str(mode or "").strip(),
        "movie_name": str(movie_name or "").strip(),
        "presenter_name": str(presenter_name or "").strip(),
        "strategy": classify_opening_strategy(opening),
        "pattern_family": classify_opening_pattern_family(opening),
        "opening": opening[:360],
    }
    records = _read_memory()
    records.append(record)
    _write_memory(records)


def extract_opening_excerpt(text: str, char_limit: int = 260) -> str:
    lines: list[str] = []
    char_count = 0
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line:
            if lines:
                break
            continue
        if re.fullmatch(r"\d{1,5}", line):
            continue
        if line.startswith("[增量") or line.startswith("【"):
            continue
        lines.append(line)
        char_count += len(_compact(line))
        if char_count >= char_limit:
            break
        if len(lines) >= 5 and not re.match(r"^\[[^\]\r\n]{1,16}\]\s*\S+", line):
            break
    return "\n".join(lines).strip()
