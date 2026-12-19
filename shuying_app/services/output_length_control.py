# -*- coding: utf-8 -*-
"""Pre-generation output length control for writing tasks."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import re
from typing import Any, Callable

from shuying_app.services.ai_models import (
    is_gemini_model,
    is_glm_openai_chat_model,
    is_gpt_model,
    is_openai_reasoning_model,
    normalize_video_copywriting_model_key,
)


OUTPUT_LENGTH_CONTRACT_OPTION_KEYS = (
    "output_length_contract",
    "_output_length_contract",
    "length_contract",
    "_length_contract",
)

SHUYING_LENGTH_STOP_SENTINEL = "<SHUYING_END>"
_SENTENCE_END_RE = re.compile(r"[。！？!?；;\n]$")
_JSON_TASK_MARKERS = ("review", "ratio", "dispatch", "marker", "correction", "fusion", "rating")
_RANGE_SEP = r"(?:-|~|—|到|至)"
_NUMBER_PATTERN = r"\d+(?:\.\d+)?|[零〇一二两三四五六七八九十百千万]+"


@dataclass(frozen=True)
class OutputLengthContract:
    target_chars: int = 0
    min_chars: int = 0
    max_chars: int = 0
    paragraph_count: int = 0
    paragraph_min_chars: int = 0
    paragraph_max_chars: int = 0
    hard_stop: bool = True
    end_sentinel: str = SHUYING_LENGTH_STOP_SENTINEL
    task_kind: str = ""
    source: str = ""
    count_mode: str = "visible_text"
    structured_json: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def enabled(self) -> bool:
        return self.target_chars > 0 and self.max_chars > 0

    @property
    def hard_max_chars(self) -> int:
        if self.max_chars <= 0:
            return 0
        return self.max_chars + max(60, min(160, int(self.max_chars * 0.04)))


def _int_or_zero(value: Any) -> int:
    try:
        return max(int(float(value or 0)), 0)
    except (TypeError, ValueError):
        return 0


def _normalize_range(target: int = 0, minimum: int = 0, maximum: int = 0) -> tuple[int, int, int]:
    target = _int_or_zero(target)
    minimum = _int_or_zero(minimum)
    maximum = _int_or_zero(maximum)
    if target <= 0 and minimum and maximum:
        target = int(round((minimum + maximum) / 2))
    if target > 0 and (minimum <= 0 or maximum <= 0):
        tolerance = max(80, int(round(target * 0.05)))
        minimum = target - tolerance if minimum <= 0 else minimum
        maximum = target + tolerance if maximum <= 0 else maximum
    if maximum and minimum > maximum:
        minimum, maximum = maximum, minimum
    if target <= 0:
        target = maximum or minimum
    if maximum:
        target = min(max(target, minimum or 1), maximum)
    return target, minimum, maximum


def _parse_count_number(value: Any) -> float:
    text = str(value or "").strip().replace(",", "").replace("，", "")
    if not text:
        return 0
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    digit_map = {
        "零": 0,
        "〇": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    if text in digit_map:
        return digit_map[text]
    total = 0
    section = 0
    number = 0
    for char in text:
        if char in digit_map:
            number = digit_map[char]
        elif char == "十":
            section += (number or 1) * 10
            number = 0
        elif char == "百":
            section += (number or 1) * 100
            number = 0
        elif char == "千":
            section += (number or 1) * 1000
            number = 0
        elif char == "万":
            total += (section + number or 1) * 10000
            section = 0
            number = 0
    return int(total + section + number)


def _apply_count_unit(value: int, unit: str = "", inherited_unit: str = "") -> int:
    unit = str(unit or inherited_unit or "").strip()
    try:
        value = float(value or 0)
    except (TypeError, ValueError):
        value = 0
    if unit == "万" and value < 10000:
        return int(round(value * 10000))
    if unit == "千" and value < 1000:
        return int(round(value * 1000))
    return int(round(value))


def parse_output_length_range_from_text(text: str) -> tuple[int, int, int]:
    current = str(text or "")
    range_pattern = re.compile(
        rf"(?P<left>{_NUMBER_PATTERN})\s*(?P<left_unit>万|千)?\s*{_RANGE_SEP}\s*"
        rf"(?P<right>{_NUMBER_PATTERN})\s*(?P<right_unit>万|千)?\s*(?:字|字符|中文字符)"
    )
    ranges = []
    for match in range_pattern.finditer(current):
        inherited_unit = match.group("right_unit") or match.group("left_unit")
        left = _apply_count_unit(_parse_count_number(match.group("left")), match.group("left_unit"), inherited_unit)
        right = _apply_count_unit(_parse_count_number(match.group("right")), match.group("right_unit"), inherited_unit)
        if left >= 100 and right >= 100:
            ranges.append(tuple(sorted((left, right))))
    if ranges:
        minimum, maximum = max(ranges, key=lambda item: item[1])
        return _normalize_range(int(round((minimum + maximum) / 2)), minimum, maximum)

    single_pattern = re.compile(
        rf"(?:写|生成|输出|全文|字数|篇幅|控制在|达到|大概|约|左右)?[^\n。！？!?]{{0,18}}?"
        rf"(?P<num>{_NUMBER_PATTERN})\s*(?P<unit>万|千)?\s*(?:字|字符|中文字符)"
    )
    singles = []
    for match in single_pattern.finditer(current):
        value = _apply_count_unit(_parse_count_number(match.group("num")), match.group("unit"))
        if 100 <= value <= 50000:
            singles.append(value)
    if singles:
        target = max(singles)
        return _normalize_range(target)
    return 0, 0, 0


def infer_output_length_contract_from_messages(
    messages: list[dict[str, Any]] | None,
    *,
    task_kind: str = "",
    source: str = "message_inference",
) -> OutputLengthContract | None:
    parts = []
    for message in messages or []:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "").strip().lower()
        if role != "user":
            continue
        content = message.get("content")
        if isinstance(content, list):
            text = " ".join(str(item.get("text") or item.get("content") or "") for item in content if isinstance(item, dict))
        else:
            text = str(content or "")
        if text:
            parts.append(text)
    if not parts:
        return None
    target, minimum, maximum = parse_output_length_range_from_text("\n".join(parts))
    if target <= 0 or maximum <= 0:
        return None
    return build_output_length_contract(
        target_chars=target,
        min_chars=minimum,
        max_chars=maximum,
        task_kind=task_kind,
        source=source,
    )


def _paragraph_count_for_target(target: int) -> int:
    if target <= 0:
        return 0
    if target <= 900:
        return 3
    if target <= 1400:
        return 5
    return max(4, min(32, int(round(target / 250.0))))


def build_output_length_contract(
    *,
    target_chars: int = 0,
    min_chars: int = 0,
    max_chars: int = 0,
    target_info: dict[str, Any] | None = None,
    paragraph_count: int = 0,
    task_kind: str = "",
    source: str = "",
    hard_stop: bool = True,
    structured_json: bool = False,
) -> OutputLengthContract | None:
    info = target_info if isinstance(target_info, dict) else {}
    target = target_chars or _int_or_zero(info.get("target"))
    minimum = min_chars or _int_or_zero(info.get("min"))
    maximum = max_chars or _int_or_zero(info.get("max"))
    target, minimum, maximum = _normalize_range(target, minimum, maximum)
    if target <= 0 or maximum <= 0:
        return None
    paragraphs = paragraph_count or _paragraph_count_for_target(target)
    if paragraphs:
        paragraph_min = max(1, int(math.floor((minimum or target) / paragraphs)))
        paragraph_max = max(paragraph_min, int(math.ceil(maximum / paragraphs)))
    else:
        paragraph_min = paragraph_max = 0
    return OutputLengthContract(
        target_chars=target,
        min_chars=minimum,
        max_chars=maximum,
        paragraph_count=paragraphs,
        paragraph_min_chars=paragraph_min,
        paragraph_max_chars=paragraph_max,
        hard_stop=bool(hard_stop),
        task_kind=str(task_kind or ""),
        source=str(source or ""),
        structured_json=bool(structured_json),
    )


def coerce_output_length_contract(value: Any, *, task_kind: str = "") -> OutputLengthContract | None:
    if isinstance(value, OutputLengthContract):
        contract = value
    elif isinstance(value, dict):
        try:
            contract = OutputLengthContract(**{k: v for k, v in value.items() if k in OutputLengthContract.__dataclass_fields__})
        except TypeError:
            return None
    else:
        return None
    if task_kind and not contract.task_kind:
        contract = OutputLengthContract(**{**contract.to_dict(), "task_kind": task_kind})
    return contract if contract.enabled else None


def strip_output_length_control_sentinel(text: str) -> str:
    current = str(text or "")
    for marker in (SHUYING_LENGTH_STOP_SENTINEL, "</SHUYING_END>", "<<<SHUYING_END>>>"):
        if marker in current:
            current = current.split(marker, 1)[0]
    return current.rstrip()


def count_visible_output_chars(text: str) -> int:
    current = strip_output_length_control_sentinel(text)
    current = re.sub(r"<[^>\n]{1,40}>", "", current)
    return len(re.sub(r"\s+", "", current))


def should_hard_stop_stream(text: str, contract: OutputLengthContract | None) -> bool:
    contract = coerce_output_length_contract(contract) if not isinstance(contract, OutputLengthContract) else contract
    if not contract or not contract.hard_stop:
        return False
    current = strip_output_length_control_sentinel(str(text or ""))
    if contract.end_sentinel and contract.end_sentinel in str(text or ""):
        return True
    chars = count_visible_output_chars(current)
    if chars < contract.max_chars:
        return False
    if chars >= contract.hard_max_chars:
        return True
    tail = current.rstrip()[-3:]
    return bool(_SENTENCE_END_RE.search(tail))


def make_length_guarded_on_delta(
    on_delta: Callable[[str, str], Any] | None,
    contract: OutputLengthContract | None,
) -> Callable[[str, str], Any] | None:
    contract = coerce_output_length_contract(contract) if not isinstance(contract, OutputLengthContract) else contract
    if not contract or not contract.hard_stop:
        return on_delta

    def guarded(piece: str, full_text: str):
        clean_full = strip_output_length_control_sentinel(full_text)
        keep_running = True
        if on_delta:
            keep_running = on_delta(piece, clean_full) is not False
        if should_hard_stop_stream(full_text, contract):
            return False
        return keep_running

    return guarded


def _provider_family(model: str, provider: dict[str, Any] | None = None) -> str:
    provider = provider if isinstance(provider, dict) else {}
    model_key = normalize_video_copywriting_model_key(model)
    base_url = str(provider.get("base_url") or "").lower()
    name = str(provider.get("name") or provider.get("label") or "").lower()
    haystack = " ".join([model_key, base_url, name])
    if is_gemini_model(model):
        return "gemini"
    if is_glm_openai_chat_model(model) or "zhipu" in haystack or "bigmodel" in haystack or "glm" in model_key:
        return "glm"
    if "kimi" in haystack or "moonshot" in haystack:
        return "kimi"
    if "deepseek" in haystack:
        return "deepseek"
    if "qwen" in haystack or "dashscope" in haystack or "aliyun" in haystack or "bailian" in haystack:
        return "qwen"
    if "claude" in haystack or "anthropic" in haystack:
        return "claude"
    if "doubao" in haystack or "volc" in haystack or "ark" in haystack:
        return "doubao"
    if "baidu" in haystack or "qianfan" in haystack or "ernie" in haystack:
        return "baidu"
    if is_gpt_model(model) or is_openai_reasoning_model(model) or "openai" in haystack:
        return "openai"
    return "generic"


def _uses_reasoning_completion_budget(model: str, family: str = "") -> bool:
    normalized = normalize_video_copywriting_model_key(model)
    if is_openai_reasoning_model(model):
        return True
    markers = (
        "reasoning",
        "thinking",
        "deepseek-r1",
        "ernie-x1",
        "qvq",
    )
    return any(marker in normalized for marker in markers) or (
        str(family or "") in {"deepseek", "baidu", "qwen"} and "-r1" in f"-{normalized}-"
    )


def estimate_output_token_cap(contract: OutputLengthContract, model: str = "", provider: dict[str, Any] | None = None) -> int:
    family = _provider_family(model, provider)
    max_chars = max(contract.max_chars, contract.target_chars)
    factors = {
        "glm": (0.55, 260),
        "gemini": (0.90, 520),
        "kimi": (1.18, 420),
        "deepseek": (1.16, 420),
        "qwen": (1.12, 420),
        "claude": (1.18, 420),
        "doubao": (1.12, 420),
        "baidu": (1.10, 460),
        "openai": (1.18, 420),
        "generic": (1.20, 520),
    }
    factor, reserve = factors.get(family, factors["generic"])
    cap = int(max_chars * factor) + reserve
    if _uses_reasoning_completion_budget(model, family):
        cap = max(cap, int(max_chars * 1.80) + 1200)
    return max(700, min(50000, cap))


def estimate_output_token_floor(contract: OutputLengthContract, model: str = "", provider: dict[str, Any] | None = None) -> int:
    if contract.min_chars <= 0:
        return 0
    family = _provider_family(model, provider)
    factor = 0.56 if family == "glm" else 0.70 if family == "gemini" else 0.82
    floor = int(contract.min_chars * factor)
    if _uses_reasoning_completion_budget(model, family):
        floor = max(floor, int(contract.min_chars * 1.25) + 900)
    return max(500, floor)


def _clamp_existing_token_limit(existing: Any, cap: int, floor: int = 0) -> int:
    current = _int_or_zero(existing)
    if current <= 0:
        return cap
    if current > cap:
        return cap
    if floor and current < floor:
        return min(cap, floor)
    return current


def build_length_contract_prompt_block(contract: OutputLengthContract) -> str:
    paragraph_line = ""
    if contract.paragraph_count > 0:
        paragraph_line = (
            f"- 先在内部按 {contract.paragraph_count} 段规划，每段约 "
            f"{contract.paragraph_min_chars}-{contract.paragraph_max_chars} 个中文字符；"
            "段落预算只用于控制长度，最终不要输出预算表。\n"
        )
    json_line = ""
    if contract.structured_json:
        json_line = "- 内部可以先按 JSON 段落对象组织，但交付给用户时只输出拼接后的正文。\n"
    return (
        "【述影输出长度控制合同】\n"
        f"- 目标正文长度：{contract.target_chars} 个中文字符；可接受范围：{contract.min_chars}-{contract.max_chars} 个中文字符。\n"
        "- 这里的字符数按软件可见正文统计，不靠空格、换行、标题、清单符号或重复标点凑数。\n"
        f"{paragraph_line}"
        f"{json_line}"
        "- 接近上限时立刻收束，只保留主线事实、关键因果、真实对白和用户指定结尾；删除重复解释、空泛影评和低信息转场。\n"
        f"- 硬性禁止超过 {contract.max_chars} 个可见正文字符；宁可压缩表达，也不要触发 max_tokens 截断。\n"
        f"- 正文完成后单独输出 {contract.end_sentinel} 作为停止标记；不要解释规则，不要输出合同、预算、自检过程或统计说明。"
    )


def inject_length_contract_messages(messages: list[dict[str, Any]], contract: OutputLengthContract) -> list[dict[str, Any]]:
    block = build_length_contract_prompt_block(contract)
    current = list(messages or [])
    if current and isinstance(current[0], dict) and current[0].get("role") == "system":
        first = dict(current[0])
        first["content"] = str(first.get("content") or "").rstrip() + "\n\n" + block
        return [first] + current[1:]
    return [{"role": "system", "content": block}] + current


def _append_stop(payload: dict[str, Any], sentinel: str) -> None:
    if not sentinel:
        return
    stop = payload.get("stop")
    if isinstance(stop, list):
        if sentinel not in stop:
            stop.append(sentinel)
        payload["stop"] = stop
    elif isinstance(stop, str) and stop:
        payload["stop"] = [stop, sentinel] if stop != sentinel else [stop]
    else:
        payload["stop"] = [sentinel]


def _is_json_like_task(task_kind: str) -> bool:
    task_text = str(task_kind or "").strip().lower()
    if not task_text:
        return False
    tokens = [part for part in re.split(r"[^a-z0-9]+", task_text) if part]
    return any(marker in tokens for marker in _JSON_TASK_MARKERS)


def apply_output_length_contract_to_payload(
    payload: dict[str, Any],
    *,
    provider: dict[str, Any] | None = None,
    task_kind: str = "",
    contract: OutputLengthContract | dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract = coerce_output_length_contract(contract, task_kind=task_kind)
    if not contract:
        return payload
    task_text = str(task_kind or contract.task_kind or "").lower()
    if _is_json_like_task(task_text):
        return payload
    result = dict(payload or {})
    result["messages"] = inject_length_contract_messages(list(result.get("messages") or []), contract)
    cap = estimate_output_token_cap(contract, result.get("model", ""), provider)
    floor = estimate_output_token_floor(contract, result.get("model", ""), provider)
    family = _provider_family(result.get("model", ""), provider)
    if family == "kimi":
        existing = result.get("max_completion_tokens", result.get("max_tokens"))
        result["max_completion_tokens"] = _clamp_existing_token_limit(existing, cap, floor)
        result.pop("max_tokens", None)
    elif family == "openai":
        existing = result.get("max_completion_tokens", result.get("max_tokens"))
        token_limit = _clamp_existing_token_limit(existing, cap, floor)
        result["max_completion_tokens"] = token_limit
        result.pop("max_tokens", None)
    elif family == "baidu":
        existing = result.get("max_completion_tokens", result.get("max_tokens"))
        token_limit = _clamp_existing_token_limit(existing, cap, floor)
        result["max_completion_tokens"] = token_limit
        result["max_tokens"] = token_limit
    else:
        result["max_tokens"] = _clamp_existing_token_limit(result.get("max_tokens"), cap, floor)
        if "max_completion_tokens" in result:
            result["max_completion_tokens"] = _clamp_existing_token_limit(
                result.get("max_completion_tokens"),
                result["max_tokens"],
                floor,
            )
    _append_stop(result, contract.end_sentinel)
    return result


def apply_output_length_contract_to_responses_payload(
    payload: dict[str, Any],
    *,
    provider: dict[str, Any] | None = None,
    task_kind: str = "",
    contract: OutputLengthContract | dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract = coerce_output_length_contract(contract, task_kind=task_kind)
    if not contract or _is_json_like_task(str(task_kind or contract.task_kind or "").lower()):
        return payload
    result = dict(payload or {})
    block = build_length_contract_prompt_block(contract)
    instructions = str(result.get("instructions") or "").strip()
    result["instructions"] = f"{instructions}\n\n{block}".strip() if instructions else block
    cap = estimate_output_token_cap(contract, result.get("model", ""), provider)
    floor = estimate_output_token_floor(contract, result.get("model", ""), provider)
    existing = result.get("max_output_tokens", result.get("max_tokens"))
    result["max_output_tokens"] = _clamp_existing_token_limit(existing, cap, floor)
    result.pop("max_tokens", None)
    return result
