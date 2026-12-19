# -*- coding: utf-8 -*-
"""Audio focus filter construction for subtitle OCR ASR."""

from __future__ import annotations


def build_subtitle_audio_focus_filter(self, video_duration=0.0):
    ranges = []
    for item in self.sorted_subtitle_segments(getattr(self, "subtitle_segments", []) or []):
        try:
            start = max(float(item.get("start_us", 0) or 0) / 1000000.0 - 0.45, 0.0)
            end = max(float(item.get("end_us", 0) or 0) / 1000000.0 + 0.75, start + 0.6)
        except (TypeError, ValueError, AttributeError):
            continue
        if end > start:
            ranges.append((start, end))
    if not ranges:
        return "", {}

    def merge_ranges(gap):
        merged = []
        for start, end in ranges:
            if not merged or start > merged[-1][1] + gap:
                merged.append([start, end])
            else:
                merged[-1][1] = max(merged[-1][1], end)
        return [(start, end) for start, end in merged]

    duration = max(float(video_duration or 0.0), 0.0)
    merged = []
    expression = ""
    for gap in (1.2, 2.4, 4.0, 6.0):
        merged = merge_ranges(gap)
        expression = "+".join(f"between(t,{start:.3f},{end:.3f})" for start, end in merged)
        if len(expression) <= 18000:
            break
    total_focus = sum(max(end - start, 0.0) for start, end in merged)
    if total_focus < 8.0:
        return "", {}
    if duration > 0 and total_focus >= duration * 0.92:
        return "", {}
    if not expression or len(expression) > 22000:
        return "", {}
    return f"aselect='{expression}',asetpts=N/SR/TB", {
        "ranges": len(merged),
        "seconds": total_focus,
        "duration": duration,
    }
