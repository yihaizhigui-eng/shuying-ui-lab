# -*- coding: utf-8 -*-
"""Dedicated post-generation movie ending for script workspace tasks."""

from __future__ import annotations

import re

from shuying_app.features.script_workspace.ending_contract import count_ending_chars, get_ending_contract

_CODE_FENCE_RE = re.compile(r"^```(?:text|txt|markdown)?\s*|\s*```$", flags=re.IGNORECASE)
_OUTPUT_LABEL_RE = re.compile(
    r"^(?:#+\s*)?(?:电影专用结尾|结尾升华|固定结尾|补结尾|结尾|总结)\s*[：:]?\s*",
    flags=re.IGNORECASE,
)


def _title_key(text) -> str:
    value = re.sub(r"\s+", "", str(text or ""))
    digit_map = str.maketrans({
        "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
        "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
        "零": "0", "〇": "0", "一": "1", "二": "2", "两": "2",
        "三": "3", "四": "4", "五": "5", "六": "6", "七": "7",
        "八": "8", "九": "9",
    })
    return value.translate(digit_map).strip("《》")


def get_movie_ending_spec(component):
    contract = get_ending_contract(component, "movie")
    return {
        "component": contract.component,
        "label": contract.label,
        "target_chars": contract.target_chars,
        "min_chars": contract.min_chars,
        "max_chars": contract.max_chars,
        "range_text": contract.range_text,
        "task_kind": f"{contract.component}_movie_ending",
        "max_tokens": 1100,
    }


def clean_movie_ending_text(text):
    clean = str(text or "").strip().lstrip("\ufeff")
    clean = _CODE_FENCE_RE.sub("", clean).strip()
    clean = clean.replace("**", "").replace("__", "").replace("`", "").strip()
    clean = _OUTPUT_LABEL_RE.sub("", clean, count=1).strip()
    lines = []
    for raw_line in clean.splitlines():
        line = str(raw_line or "").strip()
        if not line:
            continue
        line = re.sub(r"^\s*(?:[-*•]|\d+[.、)])\s*", "", line).strip()
        line = _OUTPUT_LABEL_RE.sub("", line, count=1).strip()
        if line:
            lines.append(line)
    return "\n".join(lines).strip()


def compose_movie_ending(body_text, ending_text):
    body = str(body_text or "").strip()
    ending = str(ending_text or "").strip()
    if not body:
        return ending
    if not ending:
        return body
    fixed_start = body.rfind("故事到这里就结束了")
    if fixed_start >= 0:
        body = body[:fixed_start].rstrip()
    return f"{body}\n\n{ending}".strip()


def validate_movie_ending_text(text, component, context=None):
    ending = clean_movie_ending_text(text)
    if not ending:
        raise RuntimeError("电影专用结尾为空。")
    spec = get_movie_ending_spec(component)
    compact = re.sub(r"\s+", "", ending)
    ending_chars = count_ending_chars(ending)
    sentences = [item.strip() for item in re.split(r"(?<=[。！？!?])\s*", ending) if item.strip()]
    movie_name = str((context or {}).get("movie_name") or "").strip().strip("《》")
    movie_key = _title_key(movie_name)
    ending_key = _title_key(compact)
    presenter_name = str((context or {}).get("presenter_name") or (context or {}).get("presenter_profile") or "XX").strip()
    fixed_close = f"好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是{presenter_name}。期待下一部电影里再次与你见面。"
    final_sentence = sentences[-1] if sentences else ""

    reasons = []
    if not compact.startswith("故事到这里就结束了"):
        reasons.append("结尾没有以“故事到这里就结束了，”开头")
    if not spec["min_chars"] <= ending_chars <= spec["max_chars"]:
        reasons.append(f"结尾字数未达标，当前约 {ending_chars} 字，要求 {spec['min_chars']}-{spec['max_chars']} 字")
    if len(sentences) < 8:
        reasons.append("结尾没有拆成足够自然短句")
    if movie_key and movie_key != "这部作品" and movie_key not in ending_key:
        reasons.append("结尾没有带出《片名》")
    if not re.search(r"(结束|结局|最后|最终|真相|没能|留下|离开|下场|收场)", compact):
        reasons.append("结尾没有交代故事结局")
    if not re.search(r"(后劲|难受|震动|上头|扎心|真正|好看|高级|压抑|沉重|残酷|感悟|余味)", compact):
        reasons.append("结尾缺少影评感悟")
    if not re.search(r"(我看完|看完.*感觉|我的感觉|我觉着|我觉得)", compact):
        reasons.append("结尾缺少观后感")
    if "豆瓣" not in compact or not re.search(r"(我觉着|我觉得)", compact):
        reasons.append("结尾缺少豆瓣评分相关表达 + 我觉着")
    if not re.search(r"(现实|教育|情感|升华|反面教材|警示|提醒|告诉我们|生活里|现实里)", compact):
        reasons.append("结尾缺少现实教育、情感升华或警示")
    if not re.search(r"(希望|愿)", compact):
        reasons.append("结尾缺少“希望/愿”祝福")
    if not re.search(r"(如果是你|如果你是|换成你|你会选|你会|你更愿意|你愿意).*?(还是|或者).*?[？?]", compact):
        reasons.append("结尾缺少二选一互动问题")
    if fixed_close not in ending:
        reasons.append("结尾没有使用固定收尾")
    if final_sentence != "期待下一部电影里再次与你见面。":
        reasons.append("最后一句不是固定收尾的结尾句")
    if re.search(r"(结尾八步法|八步法|片名点题|影评感悟|观后感|金句收尾|现实教育|情感升华|反面教材警示)", compact):
        reasons.append("结尾出现内部提示词术语")
    if re.search(
        r"(《[^》]{1,40}》讲的(?:就是|是|正是)|这部(?:片|电影|作品)讲的是|这就是(?:这种|一个|一场)|这才是.{0,12}核心|表面上.{0,80}本质上)",
        compact,
    ):
        reasons.append("成稿出现提示词公式化总结句")
    if reasons:
        raise RuntimeError("；".join(reasons))
    return ending


def build_movie_ending_messages(script_text, component, context=None):
    script = str(script_text or "").strip()
    if not script:
        raise ValueError("当前正文为空，无法生成电影专用结尾。")
    spec = get_movie_ending_spec(component)
    context = dict(context or {})
    movie_name = str(context.get("movie_name") or "这部作品").strip().strip("《》") or "这部作品"
    presenter_name = str(context.get("presenter_name") or context.get("presenter_profile") or "XX").strip() or "XX"
    rating_context = context.get("rating_context") or {}
    selected_rating = rating_context.get("selected") if isinstance(rating_context, dict) else None
    rating_text = ""
    if isinstance(selected_rating, dict) and selected_rating.get("score"):
        rating_text = f"可靠豆瓣评分：{selected_rating.get('score')}"
    else:
        rating_text = "没有可靠豆瓣评分时，不允许编造具体分数，只能写“豆瓣评分暂时没有稳定参考，但只按我的观感来讲，我觉着……”。"
    system = (
        "你是影视解说文案的专职电影结尾撰稿人。"
        "本任务只负责给已完成的剧情正文追加电影专用结尾。"
        "必须完整阅读正文，只使用正文已经出现的事实、人物关系、选择后果和情绪结果。"
        "不要补写正文，不要改写正文，不要输出标题、解释、Markdown、审稿过程或字数说明。"
    )
    user = f"""请单独生成{spec['label']}，目标约 {spec['target_chars']} 个汉字，必须控制在 {spec['min_chars']}-{spec['max_chars']} 字。

内部写作顺序：
- 必须以“故事到这里就结束了，”开头。
- 先收住正文最后的剧情结果，交代关键人物最后落到哪里，主要问题怎么收场。
- 接一句真实判断，点出这部片让人难受、震动、上头或后劲大的地方，必须贴正文具体剧情。
- 用“我看完最直接的感觉是……”或类似口播句，说出博主自己的真实感受。
- 写一句短、有记忆点的判断压住情绪，但不要鸡汤化。
- 自然出现一次《{movie_name}》，不能写成“《片名》讲的是……”这种公式总结。
- {rating_text}
- 把电影落到现实/生活经验里，说它提醒了什么，语气像聊天。
- 先用“希望 / 愿”做情绪祝福，再抛出一个和电影关键取舍相关的二选一问题。
- 最后必须原样使用固定收尾：好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是{presenter_name}。期待下一部电影里再次与你见面。

硬性要求：
- 只输出新增结尾正文，不要重复正文。
- 不要编造正文没有的结局、人物关系、死因、评分或反转。
- 不要输出“结尾八步法、片名点题、影评感悟、观后感、金句收尾”等内部词。
- 不要使用“《片名》讲的就是/讲的是/这就是/这才是/表面上本质上”这类公式句。

片名：{movie_name}
署名/IP：{presenter_name}

【当前已完成正文】
{script}
"""
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_movie_ending_retry_messages(script_text, component, previous_ending, reason, context=None):
    spec = get_movie_ending_spec(component)
    messages = build_movie_ending_messages(script_text, component, context=context)
    previous = str(previous_ending or "").strip()
    messages.extend(
        [
            {"role": "assistant", "content": previous},
            {
                "role": "user",
                "content": (
                    f"上一版电影结尾验收未通过：{str(reason or '').strip()}。\n"
                    f"请只重写结尾，必须落在 {spec['min_chars']}-{spec['max_chars']} 字，"
                    "必须以“故事到这里就结束了，”开头，并保留固定收尾。不要解释。"
                ),
            },
        ]
    )
    return messages


def generate_movie_ending(api, ai_manager_factory, model, script_text, component, context=None):
    spec = get_movie_ending_spec(component)
    manager = ai_manager_factory(api)
    previous = ""
    last_error = ""
    for attempt in range(3):
        if attempt == 0:
            messages = build_movie_ending_messages(script_text, component, context=context)
        else:
            messages = build_movie_ending_retry_messages(script_text, component, previous, last_error, context=context)
        response = manager.chat(
            messages,
            model=str(model or "").strip(),
            temperature=0.22,
            max_tokens=spec["max_tokens"],
            retries=0,
            retry_delays=(),
            task_kind=spec["task_kind"],
        )
        ending = clean_movie_ending_text(api.extract_text(response))
        previous = ending
        try:
            return validate_movie_ending_text(ending, component, context=context)
        except RuntimeError as error:
            last_error = str(error)
    raise RuntimeError(f"电影专用结尾自动定点重写两次后仍未达标：{last_error}")
