# -*- coding: utf-8 -*-
"""Single source of truth for movie and TV ending length contracts."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any


@dataclass(frozen=True)
class EndingContract:
    component: str
    ending_type: str
    label: str
    target_chars: int
    min_chars: int
    max_chars: int
    range_text: str
    task_kind: str = ""
    max_tokens: int = 0


_ENDING_CONTRACTS = {
    ("wash", "movie"): EndingContract(
        component="wash",
        ending_type="movie",
        label="爆款电影专用结尾",
        target_chars=400,
        min_chars=380,
        max_chars=460,
        range_text="三百八十至四百六十个汉字",
    ),
    ("selected", "movie"): EndingContract(
        component="selected",
        ending_type="movie",
        label="精选电影专用结尾",
        target_chars=400,
        min_chars=380,
        max_chars=460,
        range_text="三百八十至四百六十个汉字",
    ),
    ("wash", "tv"): EndingContract(
        component="wash",
        ending_type="tv",
        label="爆款电视剧专用结尾",
        target_chars=125,
        min_chars=100,
        max_chars=150,
        range_text="一百至一百五十个汉字",
        task_kind="wash_tv_ending",
        max_tokens=320,
    ),
    ("selected", "tv"): EndingContract(
        component="selected",
        ending_type="tv",
        label="精选电视剧专用结尾",
        target_chars=300,
        min_chars=280,
        max_chars=320,
        range_text="二百八十至三百二十个汉字",
        task_kind="selected_tv_ending",
        max_tokens=650,
    ),
}


def _component_value(component: Any) -> str:
    value = getattr(component, "value", component)
    return str(value or "").strip().lower()


def get_ending_contract(component: Any, ending_type: str) -> EndingContract:
    key = (_component_value(component), str(ending_type or "").strip().lower())
    try:
        return _ENDING_CONTRACTS[key]
    except KeyError as error:
        raise ValueError(f"unsupported ending contract: {key[0]}/{key[1]}") from error


def resolve_ending_contract(
    component: Any,
    *,
    supplement_ending: bool = False,
    tv_ending: bool = False,
) -> EndingContract | None:
    if bool(tv_ending):
        return get_ending_contract(component, "tv")
    if bool(supplement_ending):
        return get_ending_contract(component, "movie")
    return None


def count_ending_chars(text: Any) -> int:
    return len(re.sub(r"\s+", "", str(text or "")))
