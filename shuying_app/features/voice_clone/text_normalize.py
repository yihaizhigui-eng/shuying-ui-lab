# -*- coding: utf-8 -*-
"""Text normalization helpers for voice clone TTS input."""

from __future__ import annotations

import re
from typing import Any


_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_LINE_PAUSE_RE = re.compile(r"[。！？!?；;，,、：:.\u2026]+[\"'”’」』）)\]】]*$")
_SENTENCE_END_RE = re.compile(r"[。！？!?；;.\u2026]+[\"'”’」』）)\]】]*$")
_SOFT_PAUSE_END_RE = re.compile(r"[，,、：:]\s*([\"'”’」』）)\]】]*)$")
_CJK_INTERNAL_SPACE_RE = re.compile(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])")
_CJK_SPACE_BEFORE_PUNCT_RE = re.compile(r"(?<=[\u3400-\u9fff])\s+(?=[，,、：:；;。！？!?.\u2026])")
_CJK_SPACE_AFTER_PUNCT_RE = re.compile(r"(?<=[，,、：:；;。！？!?.\u2026])\s+(?=[\u3400-\u9fff])")
_REPEATED_PAUSE_RE = re.compile(r"([，,、：:；;。！？!?.])\1+")
_REPEATED_ELLIPSIS_RE = re.compile(r"\u2026{3,}")
_CLOSING_QUOTES = "\"'”’」』）)]】"
_TIGHT_TEMPORAL_SUFFIX_RE = re.compile(
    r"([\u3400-\u9fff]{2,})[，,、]\s*(后|前|时)(?=$|[再才就也还却都的把被将要会能可不仍正终继开马立直回去来找夺拿抢救])"
)
_CONTINUATION_TAIL_RE = re.compile(
    r"(?:"
    r"之前|之后|以后|之时|的时候|期间|"
    r"借着|趁着|为了|因为|由于|如果|虽然|但是|于是|所以|然后|接着|直到|"
    r"正要|准备|打算|想要|开始|继续|发现|看到|听到|以为|觉得|认为|知道|明白|"
    r"后|前|时|把|被|让|给|对|向|朝|往|从|在|到|和|跟|与|为|替|将|用|拿"
    r")$"
)
_NEXT_TEMPORAL_SUFFIX_RE = re.compile(
    r"^(?:后|前|时)(?=$|[再才就也还却都的把被将要会能可不仍正终继开马立直回去来找夺拿抢救])"
)
_NEXT_CONTINUATION_START_RE = re.compile(
    r"^(?:确定|确认|证明|说明|查到|查出|发现|看见|看到|听见|听到|意识到|意味着)"
)
_NEXT_PAUSE_START_RE = re.compile(
    r"^(?:"
    r"但|但是|可|可是|却|然而|不过|只是|"
    r"结果|没想到|谁知|于是|所以|然后|接着|随后|紧接着|"
    r"这时|此时|当时|当场|后来|现在|马上|立刻|终于|突然|"
    r"另一边|与此同时|而|而且|为了|因为|如果|虽然|直到|等到|从一开始|"
    r"冷静下来以后|回到|转头|谁也没想到|只见|镜头|画面|想让"
    r")"
)
_COMPLETE_ACTION_TAIL_RE = re.compile(
    r"(?:了|起来|下去|过去|回来|出来|上来|下来|不轻|清醒|明白|结束|成功|失败|没戏|降温|醒了)$"
)

_PLAN_VERSION = "voice-clone-tts-plan-v3"
_SOFT_PAUSE_MS = 220
_LINE_PAUSE_MS = 180
_HARD_PAUSE_MS = 360
_PARAGRAPH_PAUSE_MS = 520
_MIN_SOFT_SEGMENT_CHARS = 18
_MAX_SOFT_SEGMENT_CHARS = 34


def _clean_tts_line(value: str) -> str:
    line = re.sub(r"[\t\u3000]+", " ", str(value or ""))
    line = re.sub(r"\s+", " ", line).strip()
    line = _CJK_INTERNAL_SPACE_RE.sub("", line)
    line = _CJK_SPACE_BEFORE_PUNCT_RE.sub("", line)
    line = _CJK_SPACE_AFTER_PUNCT_RE.sub("", line)
    line = _TIGHT_TEMPORAL_SUFFIX_RE.sub(r"\1\2", line)
    line = _REPEATED_PAUSE_RE.sub(r"\1", line)
    return _REPEATED_ELLIPSIS_RE.sub("……", line)


def _finish_soft_pause(line: str, hard_mark: str) -> str:
    return _SOFT_PAUSE_END_RE.sub(hard_mark + r"\1", line)


def _strip_closing_quotes(value: str) -> str:
    return str(value or "").rstrip(_CLOSING_QUOTES)


def _attach_without_pause(line: str, next_line: str, uses_cjk: bool) -> bool:
    if not uses_cjk or not next_line:
        return False
    current = _strip_closing_quotes(line)
    if _LINE_PAUSE_RE.search(current) or _COMPLETE_ACTION_TAIL_RE.search(current):
        return False
    following = next_line.lstrip(_CLOSING_QUOTES)
    return bool(
        _CONTINUATION_TAIL_RE.search(current)
        or _NEXT_TEMPORAL_SUFFIX_RE.search(following)
        or _NEXT_CONTINUATION_START_RE.search(following)
    )


def _prefer_tight_line_join(
    line: str,
    next_line: str,
    uses_cjk: bool,
    chars_in_sentence: int,
    max_clause_chars: int,
) -> bool:
    if not uses_cjk or not next_line:
        return False
    current = _strip_closing_quotes(line)
    following = next_line.lstrip(_CLOSING_QUOTES)
    if _LINE_PAUSE_RE.search(current):
        return False
    if chars_in_sentence >= max_clause_chars:
        return False
    if _NEXT_PAUSE_START_RE.search(following) or _COMPLETE_ACTION_TAIL_RE.search(current):
        return False
    return True


def _pause_ms(kind: str) -> int:
    if kind == "paragraph":
        return _PARAGRAPH_PAUSE_MS
    if kind == "line":
        return _LINE_PAUSE_MS
    if kind == "hard":
        return _HARD_PAUSE_MS
    if kind == "soft":
        return _SOFT_PAUSE_MS
    return 0


def _segment_text(parts: list[str], uses_cjk: bool) -> str:
    text = "".join(parts) if uses_cjk else " ".join(parts)
    return re.sub(r"\s+", " ", text).strip() if not uses_cjk else text.strip()


def clean_voice_clone_tts_text(value: str) -> str:
    """Clean TTS text without adding punctuation or merging user line breaks."""
    raw_text = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw_text:
        return ""
    raw_text = re.sub(r"[ \t\u3000]+\n", "\n", raw_text)
    raw_text = re.sub(r"\n[ \t\u3000]+", "\n", raw_text)
    paragraphs: list[str] = []
    for paragraph in re.split(r"\n\s*\n+", raw_text):
        lines = [_clean_tts_line(line) for line in paragraph.splitlines()]
        lines = [line for line in lines if line]
        if lines:
            paragraphs.append("\n".join(lines))
    return "\n\n".join(paragraphs).strip()


def _should_soft_segment_break(
    *,
    line: str,
    next_line: str,
    uses_cjk: bool,
    segment_parts: list[str],
    segment_lines: int,
) -> bool:
    if not uses_cjk or not next_line:
        return False
    current = _strip_closing_quotes(line)
    following = next_line.lstrip(_CLOSING_QUOTES)
    segment_chars = len(re.sub(r"\s+", "", _segment_text(segment_parts, uses_cjk)))
    if _NEXT_PAUSE_START_RE.search(following) or _COMPLETE_ACTION_TAIL_RE.search(current):
        return True
    if segment_lines >= 2 and segment_chars >= _MIN_SOFT_SEGMENT_CHARS:
        return True
    if segment_chars >= _MAX_SOFT_SEGMENT_CHARS and not _NEXT_CONTINUATION_START_RE.search(following):
        return True
    return False


def build_voice_clone_tts_plan(
    value: str,
    *,
    max_clause_chars: int = 36,
    max_lines_per_sentence: int = 3,
) -> dict[str, Any]:
    """Build normalized text plus deterministic audio pause segments."""
    raw_text = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw_text:
        return {"version": _PLAN_VERSION, "text": "", "segments": [], "uses_cjk": False}

    raw_text = re.sub(r"[ \t\u3000]+\n", "\n", raw_text)
    raw_text = re.sub(r"\n[ \t\u3000]+", "\n", raw_text)
    uses_cjk = bool(_CJK_RE.search(raw_text))
    soft_mark = "，" if uses_cjk else ","
    hard_mark = "。" if uses_cjk else "."
    joiner = "" if uses_cjk else " "
    paragraphs: list[str] = []
    segments: list[dict[str, Any]] = []

    def flush_segment(parts: list[str], kind: str) -> None:
        text = _segment_text(parts, uses_cjk)
        parts.clear()
        if text:
            segments.append({"text": text, "pause_ms": _pause_ms(kind), "pause_kind": kind})

    for paragraph in re.split(r"\n\s*\n+", raw_text):
        lines = [_clean_tts_line(line) for line in paragraph.splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            continue

        pieces: list[str] = []
        segment_parts: list[str] = []
        segment_lines = 0
        chars_in_sentence = 0
        lines_in_sentence = 0
        for index, line in enumerate(lines):
            is_last = index == len(lines) - 1
            next_line = "" if is_last else lines[index + 1]
            has_sentence_end = bool(_SENTENCE_END_RE.search(line))
            has_pause_end = bool(_LINE_PAUSE_RE.search(line))
            chars_in_sentence += len(re.sub(r"\s+", "", line))
            lines_in_sentence += 1
            attach_without_pause = _attach_without_pause(line, next_line, uses_cjk)
            prefer_tight_join = _prefer_tight_line_join(
                line,
                next_line,
                uses_cjk,
                chars_in_sentence,
                max_clause_chars,
            )
            attach_to_next = attach_without_pause or prefer_tight_join
            remaining_lines = len(lines) - index - 1

            if has_sentence_end:
                piece = line
                pause_kind = "paragraph" if is_last else "line"
                should_finish = True
            else:
                should_finish = (
                    is_last
                    or (
                        uses_cjk
                        and not attach_without_pause
                        and lines_in_sentence >= max_lines_per_sentence
                        and remaining_lines >= max_lines_per_sentence
                    )
                    or (
                        not uses_cjk
                        and not attach_to_next
                        and (
                            chars_in_sentence >= max_clause_chars
                            or lines_in_sentence >= max_lines_per_sentence
                        )
                    )
                )
                if has_pause_end:
                    piece = _finish_soft_pause(line, hard_mark) if should_finish else line
                    pause_kind = "hard" if should_finish else "soft"
                elif attach_without_pause:
                    piece = line
                    pause_kind = "none"
                else:
                    piece = line + (hard_mark if should_finish else soft_mark)
                    pause_kind = "hard" if should_finish else "soft"

            pieces.append(piece)
            segment_parts.append(piece)
            segment_lines += 1

            if is_last:
                flush_segment(segment_parts, "paragraph")
            elif pause_kind in {"hard", "line"}:
                flush_segment(segment_parts, pause_kind)
                segment_lines = 0
            elif pause_kind == "soft" and _should_soft_segment_break(
                line=line,
                next_line=next_line,
                uses_cjk=uses_cjk,
                segment_parts=segment_parts,
                segment_lines=segment_lines,
            ):
                flush_segment(segment_parts, "soft")
                segment_lines = 0

            if should_finish:
                chars_in_sentence = 0
                lines_in_sentence = 0

        paragraph_text = joiner.join(pieces) if not uses_cjk else "".join(pieces)
        paragraph_text = re.sub(r"\s+", " ", paragraph_text).strip() if not uses_cjk else paragraph_text.strip()
        if paragraph_text:
            paragraphs.append(paragraph_text)

    if segments:
        segments[-1]["pause_ms"] = 0
        segments[-1]["pause_kind"] = "none"
    return {
        "version": _PLAN_VERSION,
        "text": "\n".join(paragraphs).strip(),
        "segments": segments,
        "uses_cjk": uses_cjk,
    }


def normalize_voice_clone_tts_text(
    value: str,
    *,
    max_clause_chars: int = 36,
    max_lines_per_sentence: int = 3,
) -> str:
    """Clean TTS narration text without adding punctuation or auto sentence breaks."""
    del max_clause_chars, max_lines_per_sentence
    return clean_voice_clone_tts_text(value)
