# -*- coding: utf-8 -*-
"""Headless subtitle proofing bridge for the web UI.

This runner reuses the old Shuying dialogue review prompt/chunking/safety
helpers without depending on the Tk workbench. It reads a source video and a
TXT subtitle file, extracts video subtitle evidence through subocr_runner.py,
asks an OpenAI-compatible chat endpoint to correct the imported TXT, and emits
JSON-lines progress events for server.js.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from shuying_app.features.dialogue_check.ai_review import DialogueCheckAIReviewMixin
from shuying_app.features.dialogue_check.workflow_product import DialogueCheckWorkflowProductMixin
from shuying_app.features.subtitle_ocr.dialogue_ocr_correction import SubtitleDialogueOcrCorrectionMixin
from shuying_app.features.subtitle_ocr.text_processing import SubtitleTextProcessingMixin


DEFAULT_BASE_URL = ""


def emit(event: str, **payload) -> None:
    payload["event"] = event
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def clean_display_line(line: str) -> str:
    text = str(line or "").strip()
    text = re.sub(r"^\[[^\]]+\]\s*", "", text)
    text = re.sub(r"^\d+\s*$", "", text)
    text = re.sub(r"^\d{1,2}:\d{2}[:：]\d{2}(?:[,.]\d{1,3})?\s*(?:-->|-)\s*\d{1,2}:\d{2}[:：]\d{2}(?:[,.]\d{1,3})?\s*", "", text)
    return text.strip()


def preview_rows(text: str, limit: int = 120) -> list[dict]:
    rows = []
    for index, raw in enumerate(str(text or "").splitlines(), 1):
        line = clean_display_line(raw)
        if not line:
            continue
        rows.append({"index": index, "text": line, "chars": len(line)})
        if len(rows) >= limit:
            break
    return rows


class ProofHost(
    DialogueCheckAIReviewMixin,
    DialogueCheckWorkflowProductMixin,
    SubtitleDialogueOcrCorrectionMixin,
    SubtitleTextProcessingMixin,
):
    def __init__(self) -> None:
        self.dialogue_product_result = ""

    def clean_wash_line_spacing(self, text):
        return str(text or "").strip()

    def is_dialogue_task_cancelled(self, task_id=None):
        return False

    def after(self, _delay, callback=None):
        if callable(callback):
            callback()

    def set_dialogue_status(self, text, _color=None):
        emit("log", message=str(text or ""))

    def set_dialogue_task_step(self, _step, title, detail=""):
        message = str(title or "").strip()
        detail = str(detail or "").strip()
        emit("log", message=f"{message}：{detail}" if detail else message)

    def set_dialogue_progress(self, ratio, label="", indeterminate=False, running=False):
        progress = max(0.0, min(float(ratio or 0.0), 1.0))
        emit("progress", progress=round(progress * 100, 1), message=str(label or ""))


def parse_json_line(raw: str) -> dict:
    raw = str(raw or "").strip()
    if not raw:
        return {"event": "log", "message": ""}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"event": "log", "message": raw}


def run_subocr(args) -> tuple[str, dict]:
    command = [
        sys.executable,
        str(args.subocr_runner),
        "--video",
        str(args.video),
        "--subocr-dir",
        str(args.subocr_dir),
        "--mode",
        "pipeline",
        "--fps",
        str(max(1, min(int(args.fps), 30))),
        "--min-subtitle-ms",
        str(max(100, min(int(args.min_subtitle_ms), 5000))),
        "--target-language",
        "zh",
        "--backend",
        "auto",
    ]
    if args.ffprobe_path:
        command.extend(["--ffprobe-path", str(args.ffprobe_path)])

    emit("progress", progress=6, message="正在启动视频 OCR")
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    process = subprocess.Popen(
        command,
        cwd=str(args.root),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        creationflags=creationflags,
    )

    lines: list[str] = []
    done_text = ""
    error_payload = {}
    tail: list[str] = []
    if process.stdout:
        for raw in process.stdout:
            raw = str(raw or "").strip()
            if raw:
                tail.append(raw)
                tail = tail[-40:]
            payload = parse_json_line(raw)
            event = payload.get("event")
            if event == "progress":
                percent = max(0.0, min(float(payload.get("percent") or 0.0), 1.0))
                emit("progress", progress=round(8 + percent * 56, 1), message=f"正在读取视频字幕 {int(percent * 100)}%")
            elif event == "status":
                emit("log", message=str(payload.get("message") or ""))
            elif event == "diagnostic":
                emit("log", message="OCR 硬件自检完成")
            elif event == "subtitle":
                for line in payload.get("lines") or []:
                    line = str(line or "").strip()
                    if line and line not in lines:
                        lines.append(line)
                emit("progress", progress=min(64, 12 + len(lines) * 0.8), message=f"已读取 {len(lines)} 条视频字幕")
            elif event == "done":
                done_text = str(payload.get("text") or "").strip()
                emit("progress", progress=66, message=str(payload.get("message") or "视频字幕读取完成"))
            elif event == "error":
                error_payload = payload

    return_code = process.wait()
    if error_payload:
        raise RuntimeError(str(error_payload.get("message") or "OCR 识别失败"))
    if return_code != 0:
        detail = ""
        for raw in reversed(tail):
            payload = parse_json_line(raw)
            detail = str(payload.get("message") or raw or "").strip()
            if detail:
                break
        raise RuntimeError(f"OCR 进程异常退出：{detail or return_code}")

    video_text = done_text or "\n".join(lines)
    return video_text, {
        "video_line_count": len(preview_rows(video_text, 100000)),
        "raw_ocr_line_count": len(lines),
        "segment_count": len(lines),
    }


def chat_completion(base_url: str, api_key: str, model: str, messages: list[dict], max_tokens: int = 1600) -> str:
    base_url = (base_url or DEFAULT_BASE_URL).strip().rstrip("/")
    if not base_url or not model:
        raise ValueError("请先配置服务地址和模型。")
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": max_tokens,
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:600]
        raise RuntimeError(f"AI 接口返回 {error.code}：{detail}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"AI 接口连接失败：{error.reason}") from error

    choices = data.get("choices") or []
    if choices:
        message = choices[0].get("message") or {}
        text = message.get("content") or choices[0].get("text") or ""
        if isinstance(text, list):
            text = "".join(str(item.get("text") if isinstance(item, dict) else item) for item in text)
        return str(text or "").strip()
    output = data.get("output_text") or data.get("text") or ""
    return str(output or "").strip()


def run_ai_review(args, host: ProofHost, video_text: str, txt_text: str, ocr_info: dict) -> str:
    api_key = str(args.api_key or os.environ.get("SHUYING_PROOF_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("请先在设置里填写 AI API 令牌，再运行字幕校对。")
    model = str(args.model or os.environ.get("SHUYING_PROOF_MODEL") or "").strip() or ""
    base_url = str(args.api_base_url or os.environ.get("SHUYING_PROOF_API_BASE_URL") or DEFAULT_BASE_URL).strip()
    audio_info = {"enabled": False, "status": "音频 ASR 在 Web 队列中未启用，本次使用 OCR + TXT 证据核对。"}

    pairs = host.build_dialogue_chunk_pairs(video_text, txt_text, "")
    total = max(len(pairs), 1)
    corrected_parts: list[str] = []
    emit("progress", progress=70, message=f"AI 正在分段核对 0/{total}")
    for completed, pair in enumerate(pairs, 1):
        prompt = host.build_dialogue_chunk_prompt(str(args.video), str(args.txt), ocr_info, pair, audio_info)
        messages = [
            {"role": "system", "content": "你是专业的影视字幕核对助手。请只处理用户给你的当前分段，不要编造未提供的前后文。"},
            {"role": "user", "content": prompt},
        ]
        raw = chat_completion(base_url, api_key, model, messages, max_tokens=1600)
        corrected = host.extract_corrected_txt_from_ai_result(raw)
        if not corrected:
            raise RuntimeError(f"第 {completed}/{total} 段 AI 没有返回修正文本。")
        corrected_parts.append(host.sanitize_dialogue_ai_correction(pair, corrected))
        emit("progress", progress=round(70 + 24 * (completed / total), 1), message=f"AI 分段核对 {completed}/{total}")

    reports = [
        f"第 {pair['index']}/{total} 段：视频 OCR 行 {pair['video']['start']}-{pair['video']['end']}，TXT 行 {pair['txt']['start']}-{pair['txt']['end']}"
        for pair in pairs
    ]
    combined_text = host.normalize_dialogue_marker_format("\n".join(part.strip() for part in corrected_parts if part.strip()))
    return (
        "核对结论：分段核对完成\n"
        f"分段数量：{total}\n"
        "主要问题：请参考各段核对后的修正文案。\n"
        f"增强证据：{audio_info['status']}\n"
        "原声对白标记说明：已综合画面 OCR 和用户 TXT 分段核对，并按要求补充或保留 [角色名] 标记。\n\n"
        "修正后的完整 TXT：\n"
        "```txt\n"
        f"{combined_text}\n"
        "```\n\n"
        "分段记录：\n"
        + "\n".join(reports)
    )


def unique_output_path(output_dir: Path, source_name: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_stem = re.sub(r'[\\/:*?"<>|]+', "", source_name).strip() or "字幕校对"
    candidate = output_dir / f"{safe_stem}-校对成品.txt"
    index = 1
    while candidate.exists():
        candidate = output_dir / f"{safe_stem}-校对成品-{index}.txt"
        index += 1
    return candidate


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run Shuying subtitle proofing without the Tk UI.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--txt", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs") / "proof")
    parser.add_argument("--subocr-runner", type=Path, required=True)
    parser.add_argument("--subocr-dir", type=Path, required=True)
    parser.add_argument("--ffprobe-path", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--api-base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--api-key", default="")
    parser.add_argument("--fps", type=int, default=12)
    parser.add_argument("--min-subtitle-ms", type=int, default=250)
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    started = time.time()
    try:
        args.root = args.root.resolve()
        args.video = args.video.resolve()
        args.txt = args.txt.resolve()
        args.output_dir = (args.output_dir if args.output_dir.is_absolute() else args.root / args.output_dir).resolve()
        args.subocr_runner = args.subocr_runner.resolve()
        args.subocr_dir = args.subocr_dir.resolve()

        if not args.video.exists():
            raise RuntimeError(f"原视频不存在：{args.video}")
        if not args.txt.exists():
            raise RuntimeError(f"TXT 字幕不存在：{args.txt}")
        if not args.subocr_runner.exists():
            raise RuntimeError(f"缺少 subocr_runner.py：{args.subocr_runner}")
        if not args.subocr_dir.exists():
            raise RuntimeError(f"缺少 SubtitleOCR 运行目录：{args.subocr_dir}")

        host = ProofHost()
        txt_text = read_text(args.txt)
        txt_rows = preview_rows(txt_text, 100000)
        if not txt_rows:
            raise RuntimeError("TXT 字幕为空，请换一个有效的字幕文件。")

        emit("progress", progress=3, message="已读取 TXT 字幕")
        video_text, ocr_info = run_subocr(args)
        if not preview_rows(video_text, 100000):
            raise RuntimeError("视频 OCR 没有识别到字幕，请确认视频画面中存在清晰字幕。")

        result_text = run_ai_review(args, host, video_text, txt_text, ocr_info)
        product_text = host.extract_dialogue_product_text(result_text)
        if not product_text:
            raise RuntimeError("AI 接口有响应，但没有生成可保存的 TXT 成品。")

        output_path = unique_output_path(args.output_dir, args.txt.stem or args.video.stem)
        output_path.write_text(product_text, encoding="utf-8")
        rows = preview_rows(product_text, 300)
        emit(
            "result",
            output_path=str(output_path),
            product_text=product_text,
            preview_rows=rows,
            stats={
                "txt_lines": len(txt_rows),
                "ocr_lines": int(ocr_info.get("video_line_count") or 0),
                "corrected_lines": len(rows),
                "elapsed_seconds": round(time.time() - started, 1),
            },
            model=str(args.model or ""),
        )
        emit("progress", progress=100, message="字幕校对完成")
        return 0
    except Exception as error:
        emit("error", message=str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
