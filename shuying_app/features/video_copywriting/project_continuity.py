# -*- coding: utf-8 -*-
"""Deterministic project continuity planning for movie-commentary scripts."""

from __future__ import annotations

import math
import re
from typing import Any


CONTINUITY_LEDGER_VERSION = "2026-07-23-v2"
DEFAULT_SECTION_TARGET_CHARS = 4500
DEFAULT_PLAIN_BEAT_CHARS = 320
MAX_PLAIN_STORY_BEATS = 160

_METADATA_MARKERS = (
    "讲法",
    "对白理解线索",
    "声音/对白线索",
    "可用原声",
    "可插原声",
    "画面锚点",
    "剪辑锚点",
    "剪辑参考",
    "场面锚点",
    "文字锚点",
    "文字/字幕锚点",
    "画面时长",
    "解说重点",
    "同段细节顺序",
    "可用原声段",
)
_REVEAL_PATTERN = re.compile(
    r"(真相|秘密|真实身份|幕后|凶手|主谋|背叛|承认|摊牌|反转|揭开|原来|骗局|谎言|确认死亡|最终结局)"
)


def _compact(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip(" \t\r\n；;，,。")


def _unique(items: list[str], limit: int = 0) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for raw in items:
        item = _compact(raw)
        key = re.sub(r"[^\w\u4e00-\u9fff]", "", item)
        if not item or not key or key in seen:
            continue
        seen.add(key)
        result.append(item)
        if limit and len(result) >= limit:
            break
    return result


def _split_values(value: str) -> list[str]:
    return _unique(re.split(r"\s*(?:->|→|、|[；;])\s*", str(value or "")))


def extract_confirmed_characters(evidence_text: str, limit: int = 32) -> list[str]:
    text = str(evidence_text or "")
    result: list[str] = []
    patterns = (
        r"确认角色/稳定身份\s*[：:]\s*([^\n\r]+)",
        r"确认角色名\s*[：:]\s*([^\n\r]+)",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            for raw in re.split(r"[、,，/|；;]\s*", match.group(1)):
                role = _compact(raw)
                if role and len(role) <= 24 and role not in result:
                    result.append(role)
                    if len(result) >= int(limit or 32):
                        return result
    for match in re.finditer(r"^\[([^\]\n]{1,16})\]\s*\S+", text, flags=re.MULTILINE):
        role = _compact(match.group(1))
        if role and role not in {"旁白", "解说", "未知", "未确认"} and role not in result:
            result.append(role)
            if len(result) >= int(limit or 32):
                break
    return result


def _parse_main_arc_beats(evidence_text: str) -> list[dict[str, Any]]:
    beats: list[dict[str, Any]] = []
    pattern = re.compile(
        r"^(?P<idx>\d{1,3})\.\s*\[(?P<time>[^\]]+)\]\s*"
        r"段落主线\s*[：:]\s*(?P<labels>.*?)\s*[；;]\s*"
        r"剧情顺序\s*[：:]\s*(?P<events>.+)$"
    )
    for raw in str(evidence_text or "").splitlines():
        match = pattern.match(raw.strip())
        if not match:
            continue
        events = _split_values(match.group("events"))
        if not events:
            continue
        beats.append(
            {
                "source_index": int(match.group("idx")),
                "time": _compact(match.group("time")),
                "label": " / ".join(_split_values(match.group("labels"))[:3]) or "剧情推进",
                "events": events[:8],
                "source": "main_arc",
            }
        )
    return beats


def _strip_oral_metadata(body: str) -> str:
    marker_pattern = "|".join(re.escape(item) for item in _METADATA_MARKERS)
    return re.split(rf"(?:{marker_pattern})\s*[：:=]", str(body or ""), maxsplit=1)[0]


def _parse_oral_story_beats(evidence_text: str) -> list[dict[str, Any]]:
    beats: list[dict[str, Any]] = []
    pattern = re.compile(
        r"^(?P<idx>\d{1,3})\.\s*\[(?P<time>[^\]]+)\]\s*"
        r"(?P<label>[^：:；;。]{2,24})[：:]\s*(?P<body>.+)$"
    )
    for raw in str(evidence_text or "").splitlines():
        match = pattern.match(raw.strip())
        if not match or "段落主线" in raw:
            continue
        body = _strip_oral_metadata(match.group("body"))
        events = _unique(re.split(r"[；;。]\s*", body), limit=8)
        if not events:
            continue
        beats.append(
            {
                "source_index": int(match.group("idx")),
                "time": _compact(match.group("time")),
                "label": _compact(match.group("label")) or "剧情推进",
                "events": events,
                "source": "oral_story",
            }
        )
    return beats


def _parse_timed_fallback_beats(evidence_text: str, limit: int = 160) -> list[dict[str, Any]]:
    beats: list[dict[str, Any]] = []
    pattern = re.compile(
        r"^(?:(?P<idx>\d{1,3})\.\s*)?\[(?P<time>\d{1,2}:\d{2}[^\]]*)\]\s*(?P<body>.+)$"
    )
    for index, raw in enumerate(str(evidence_text or "").splitlines(), 1):
        match = pattern.match(raw.strip())
        if not match:
            continue
        body = _strip_oral_metadata(match.group("body"))
        events = _unique(re.split(r"[|；;。]\s*", body), limit=6)
        if not events:
            continue
        beats.append(
            {
                "source_index": int(match.group("idx") or index),
                "time": _compact(match.group("time")),
                "label": "时间线事实",
                "events": events,
                "source": "timeline_fallback",
            }
        )
        if len(beats) >= int(limit or 160):
            break
    return beats


def _split_plain_line_events(line: str, target_chars: int = DEFAULT_PLAIN_BEAT_CHARS) -> list[list[str]]:
    clean = _compact(line)
    if not clean:
        return []
    fragments = [
        _compact(item)
        for item in re.split(r"(?<=[。！？!?；;])\s*", clean)
        if _compact(item)
    ]
    if not fragments:
        fragments = [clean]
    groups: list[list[str]] = []
    current: list[str] = []
    current_chars = 0
    for fragment in fragments:
        if len(fragment) > target_chars * 2 and not current:
            for offset in range(0, len(fragment), target_chars):
                piece = _compact(fragment[offset : offset + target_chars])
                if piece:
                    groups.append([piece])
            continue
        if current and current_chars + len(fragment) > target_chars:
            groups.append(current)
            current = []
            current_chars = 0
        current.append(fragment)
        current_chars += len(fragment)
    if current:
        groups.append(current)
    return groups


def _parse_plain_text_story_beats(evidence_text: str, limit: int = MAX_PLAIN_STORY_BEATS) -> list[dict[str, Any]]:
    raw_beats: list[dict[str, Any]] = []
    source_index = 0
    in_metrics = False
    for raw in str(evidence_text or "").splitlines():
        line = raw.strip()
        if line == "<<<SHUYING_METRICS_START>>>":
            in_metrics = True
            continue
        if line == "<<<SHUYING_METRICS_END>>>":
            in_metrics = False
            continue
        if in_metrics or not line:
            continue
        for events in _split_plain_line_events(line):
            source_index += 1
            raw_beats.append(
                {
                    "source_index": source_index,
                    "time": f"原稿第{source_index}段",
                    "label": "原稿剧情节点",
                    "events": events,
                    "source": "plain_text",
                }
            )
    if len(raw_beats) <= max(1, int(limit or MAX_PLAIN_STORY_BEATS)):
        return raw_beats
    merged: list[dict[str, Any]] = []
    groups = _partition_contiguous(raw_beats, max(1, int(limit or MAX_PLAIN_STORY_BEATS)))
    for group in groups:
        events = [event for beat in group for event in beat.get("events") or []]
        merged.append(
            {
                "source_index": int(group[0].get("source_index") or 0),
                "time": f"原稿第{group[0].get('source_index')}至{group[-1].get('source_index')}段",
                "label": "原稿剧情节点",
                "events": events,
                "source": "plain_text",
            }
        )
    return merged


def extract_project_story_beats(evidence_text: str, target_chars: int = 0) -> list[dict[str, Any]]:
    main_beats = _parse_main_arc_beats(evidence_text)
    oral_beats = _parse_oral_story_beats(evidence_text)
    desired_sections = max(1, int(math.ceil(max(int(target_chars or 0), 1) / DEFAULT_SECTION_TARGET_CHARS)))
    if main_beats and (len(main_beats) >= desired_sections or not oral_beats):
        selected = main_beats
    elif oral_beats:
        selected = oral_beats
    else:
        selected = _parse_timed_fallback_beats(evidence_text)
        if not selected:
            selected = _parse_plain_text_story_beats(evidence_text)
    result = []
    for index, beat in enumerate(selected, 1):
        result.append({**beat, "id": f"B{index:03d}"})
    return result


def _partition_contiguous(items: list[dict[str, Any]], groups: int) -> list[list[dict[str, Any]]]:
    if not items:
        return []
    groups = max(1, min(int(groups or 1), len(items)))
    base, remainder = divmod(len(items), groups)
    result = []
    offset = 0
    for index in range(groups):
        size = base + (1 if index < remainder else 0)
        result.append(items[offset : offset + size])
        offset += size
    return [group for group in result if group]


def _allocate_exact(total: int, groups: int) -> list[int]:
    groups = max(1, int(groups or 1))
    total = max(0, int(total or 0))
    if total <= 0:
        return [0] * groups
    base, remainder = divmod(total, groups)
    return [base + (1 if index < remainder else 0) for index in range(groups)]


def build_project_continuity_ledger(
    evidence_text: str,
    target_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    info = target_info if isinstance(target_info, dict) else {}
    target = int(info.get("target", 0) or 0)
    minimum = int(info.get("min", 0) or 0)
    maximum = int(info.get("max", 0) or 0)
    if target <= 0 and (minimum or maximum):
        target = int((minimum + maximum) / 2)
    beats = extract_project_story_beats(evidence_text, target_chars=target)
    desired_sections = max(1, int(math.ceil(max(target, 1) / DEFAULT_SECTION_TARGET_CHARS)))
    groups = _partition_contiguous(beats, desired_sections)
    budgets = _allocate_exact(target, len(groups) or 1)
    sections = []
    beat_to_section: dict[str, int] = {}
    for section_index, group in enumerate(groups, 1):
        for beat in group:
            beat_to_section[str(beat.get("id") or "")] = section_index
    for section_index, group in enumerate(groups, 1):
        target_budget = budgets[section_index - 1] if section_index - 1 < len(budgets) else 0
        previous_group = groups[section_index - 2] if section_index > 1 else []
        next_group = groups[section_index] if section_index < len(groups) else []
        must_cover = _unique(
            [str(event or "")[:140] for beat in group for event in beat.get("events") or []],
            limit=10,
        )
        previous_outcome = _compact((previous_group[-1].get("events") or [""])[-1])[:140] if previous_group else ""
        next_pressure = _compact((next_group[0].get("events") or [""])[0])[:140] if next_group else ""
        sections.append(
            {
                "id": f"S{section_index:02d}",
                "index": section_index,
                "is_first": section_index == 1,
                "is_last": section_index == len(groups),
                "target_chars": target_budget,
                "min_chars": max(1, int(round(target_budget * 0.94))) if target_budget else 0,
                "max_chars": int(round(target_budget * 1.06)) if target_budget else 0,
                "beat_ids": [str(beat.get("id") or "") for beat in group],
                "time_range": (
                    f"{_compact(group[0].get('time'))} -> {_compact(group[-1].get('time'))}"
                    if group
                    else ""
                ),
                "labels": _unique([str(beat.get("label") or "") for beat in group], limit=5),
                "must_cover": must_cover,
                "previous_outcome": previous_outcome,
                "next_pressure": next_pressure,
            }
        )
    reveal_guardrails = []
    for beat in beats:
        section_index = beat_to_section.get(str(beat.get("id") or ""), 1)
        for event in beat.get("events") or []:
            if _REVEAL_PATTERN.search(str(event or "")):
                reveal_guardrails.append(
                    {
                        "beat_id": beat.get("id"),
                        "earliest_section": section_index,
                        "text": _compact(event)[:140],
                    }
                )
    return {
        "version": CONTINUITY_LEDGER_VERSION,
        "target_chars": target,
        "word_min": minimum,
        "word_max": maximum,
        "characters": extract_confirmed_characters(evidence_text),
        "beat_source": beats[0].get("source") if beats else "none",
        "beat_count": len(beats),
        "section_count": len(sections),
        "sections": sections,
        "reveal_guardrails": reveal_guardrails[:24],
        "has_fixed_product_cap": False,
    }


def format_project_continuity_ledger(ledger: dict[str, Any] | None) -> str:
    data = ledger if isinstance(ledger, dict) else {}
    sections = data.get("sections") if isinstance(data.get("sections"), list) else []
    if not sections:
        return ""
    target = int(data.get("target_chars", 0) or 0)
    lines = [
        "【当前电影项目连续性账本】",
        (
            f"本次正文目标约 {target} 字；按 {len(sections)} 个连续剧情单元内部规划。"
            if target
            else f"按 {len(sections)} 个连续剧情单元内部规划，篇幅服从用户本次实际要求。"
        ),
        "这些单元只用于内部组织，最终正文不得输出单元标题、编号、账本字段或时间码。",
    ]
    characters = [str(item or "").strip() for item in data.get("characters") or [] if str(item or "").strip()]
    if characters:
        lines.append("确认人物：" + "、".join(characters[:24]) + "。同一人物全篇保持同一称呼和已知状态。")
    for section in sections:
        budget = int(section.get("target_chars", 0) or 0)
        budget_text = f"约 {budget} 字" if budget else "按剧情需要"
        labels = " / ".join(str(item or "") for item in section.get("labels") or [] if str(item or ""))
        must_cover = " -> ".join(str(item or "") for item in section.get("must_cover") or [] if str(item or ""))
        parts = [
            f"{section.get('id')}（{budget_text}，{section.get('time_range') or '当前顺序'}）",
            f"主线={labels or '剧情推进'}",
            f"必须覆盖={must_cover or '按当前证据推进'}",
        ]
        if section.get("previous_outcome"):
            parts.append("承接上一结果=" + str(section.get("previous_outcome")))
        if section.get("next_pressure"):
            parts.append("结尾推向=" + str(section.get("next_pressure")))
        elif section.get("is_last"):
            parts.append("结尾要求=兑现前文问题并写实人物最终代价")
        lines.append("；".join(parts) + "。")
    guardrails = data.get("reveal_guardrails") if isinstance(data.get("reveal_guardrails"), list) else []
    if guardrails:
        lines.append("延迟揭示闸门：以下事实最早只能在对应单元出现，前文只能写当时可见风险或人物误判。")
        for item in guardrails[:12]:
            lines.append(f"- {item.get('text')}（最早 {item.get('earliest_section')}）")
    lines.append(
        "交接规则：每个单元开头先承接上一单元的直接后果，再写新动作或新信息；"
        "结尾留下由本段事实产生的具体压力。不得跨单元搬运对白、提前揭露后段答案或遗忘已经发生的人物状态。"
    )
    return "\n".join(lines).strip()
