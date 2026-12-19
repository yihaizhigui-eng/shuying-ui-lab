# -*- coding: utf-8 -*-
"""Isolated IndexTTS 1.x runner for ShuYing PC voice cloning."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import struct
import sys
import threading
import time
import traceback
import uuid
import wave
from pathlib import Path


EVENT_PREFIX = "__SHUYING_VOICE_CLONE_EVENT__"


for _name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE", "MODELSCOPE_OFFLINE"):
    os.environ.setdefault(_name, "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("CUDA_MODULE_LOADING", "LAZY")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")


def emit(message: str) -> None:
    print(str(message or ""), flush=True)


def emit_event(payload: dict) -> None:
    print(EVENT_PREFIX + json.dumps(payload, ensure_ascii=False), flush=True)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def runtime_root() -> Path:
    configured = (
        os.environ.get("SHUYING_INDEXTTS1_ROOT", "").strip()
        or os.environ.get("SHUYING_FAST_INDEXTTS1_ROOT", "").strip()
        or os.environ.get("SHUYING_VOICE_CLONE_INDEXTTS1_ROOT", "").strip()
    )
    if configured:
        return Path(configured).expanduser().resolve()
    return Path.cwd().resolve()


def configure_runtime(root: Path) -> None:
    root = Path(root).resolve()
    os.chdir(root)
    for candidate in (root, root / "indextts"):
        text = str(candidate)
        if text not in sys.path:
            sys.path.insert(0, text)
    ffmpeg_dir = root / "python310" / "ffmpeg" / "bin"
    python_dir = root / "python310"
    scripts_dir = python_dir / "Scripts"
    path_parts = [str(path) for path in (python_dir, scripts_dir, ffmpeg_dir) if path.exists()]
    if path_parts:
        os.environ["PATH"] = os.pathsep.join(path_parts + [os.environ.get("PATH", "")])


def build_tts():
    root = runtime_root()
    configure_runtime(root)
    model_dir = root / "checkpoints"
    cfg_path = model_dir / "config.yaml"
    if not model_dir.is_dir():
        raise FileNotFoundError(f"IndexTTS 1.5 model directory is missing: {model_dir}")
    emit_event({"type": "status", "message": "正在导入 IndexTTS 1.5 运行库"})
    started = time.perf_counter()
    from indextts.infer import IndexTTS

    import_seconds = time.perf_counter() - started
    emit_event({"type": "status", "message": f"IndexTTS 1.5 运行库导入完成，用时 {import_seconds:.2f} 秒"})
    emit_event({"type": "status", "message": "正在加载 IndexTTS 1.5 模型"})
    started = time.perf_counter()
    tts = IndexTTS(model_dir=str(model_dir), cfg_path=str(cfg_path), use_cuda_kernel=False)
    load_seconds = time.perf_counter() - started
    emit_event({
        "type": "status",
        "message": f"IndexTTS 1.5 模型加载完成，用时 {load_seconds:.2f} 秒",
        "device": str(getattr(tts, "device", "")),
    })
    return tts


def validate_wav(path: Path) -> dict:
    path = Path(path)
    if not path.is_file() or path.stat().st_size < 44:
        raise RuntimeError(f"Generated WAV is missing or empty: {path}")
    with wave.open(str(path), "rb") as wav_file:
        frames = int(wav_file.getnframes())
        sample_rate = int(wav_file.getframerate())
    if frames <= 0 or sample_rate <= 0:
        raise RuntimeError(f"Generated WAV is invalid: {path}")
    return {
        "frames": frames,
        "sample_rate": sample_rate,
        "duration_seconds": round(frames / float(sample_rate), 3),
    }


def run_process(command: list[str], timeout: float = 300.0) -> str:
    process = subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    output = str(process.stdout or "")
    if process.returncode != 0:
        raise RuntimeError(output[-1000:] or f"Command failed with exit code {process.returncode}")
    return output


def atempo_filter(speed_value: object) -> str:
    try:
        numeric = int(float(speed_value))
    except (TypeError, ValueError):
        numeric = 50
    ratio = 0.75 + max(0, min(numeric, 100)) / 100.0 * 0.5
    if abs(ratio - 1.0) < 0.03:
        return ""
    return f"atempo={ratio:.3f}"


def postprocess_audio(output_path: Path, ffmpeg_path: str, speed_value: object) -> None:
    filt = atempo_filter(speed_value)
    ffmpeg = Path(ffmpeg_path) if ffmpeg_path else None
    if not filt or not ffmpeg or not ffmpeg.exists():
        return
    temporary = output_path.with_name(f"{output_path.stem}.speed.wav")
    emit_event({"type": "status", "message": "正在应用语速参数"})
    try:
        run_process([
            str(ffmpeg),
            "-hide_banner",
            "-y",
            "-i",
            str(output_path),
            "-filter:a",
            filt,
            str(temporary),
        ])
        validate_wav(temporary)
        temporary.replace(output_path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def staged_output_path(output_path: Path, job_id: str) -> Path:
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", output_path.stem).strip("_")[:40] or "tts"
    output_token = hashlib.sha256(output_path.name.encode("utf-8", errors="surrogatepass")).hexdigest()[:12]
    job_token = hashlib.sha256(str(job_id or uuid.uuid4().hex).encode("utf-8", errors="surrogatepass")).hexdigest()[:12]
    return output_path.with_name(f".{safe_stem}.{output_token}.{job_token}.partial.wav")


_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_LINE_PAUSE_RE = re.compile(r"[。！？!?；;，,、：:.…]+[\"'”’」』）)\]】]*$")
_SENTENCE_END_RE = re.compile(r"[。！？!?.；;…]+[\"'”’」』）)\]】]*$")
_SOFT_PAUSE_END_RE = re.compile(r"[，,、：:]\s*([\"'”’」』）)\]】]*)$")
_CJK_INTERNAL_SPACE_RE = re.compile(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])")
_CJK_SPACE_BEFORE_PUNCT_RE = re.compile(r"(?<=[\u3400-\u9fff])\s+(?=[，,、：:；;。！？!?.…])")
_CJK_SPACE_AFTER_PUNCT_RE = re.compile(r"(?<=[，,、：:；;。！？!?.…])\s+(?=[\u3400-\u9fff])")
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
_CLOSING_QUOTES = "\"'”’」』）)]】"


def clean_tts_line(value: str) -> str:
    line = re.sub(r"[\t\u3000]+", " ", str(value or ""))
    line = re.sub(r"\s+", " ", line).strip()
    line = _CJK_INTERNAL_SPACE_RE.sub("", line)
    line = _CJK_SPACE_BEFORE_PUNCT_RE.sub("", line)
    line = _CJK_SPACE_AFTER_PUNCT_RE.sub("", line)
    line = _TIGHT_TEMPORAL_SUFFIX_RE.sub(r"\1\2", line)
    line = re.sub(r"([，,、：:；;。！？!?.])\1+", r"\1", line)
    return re.sub(r"…{3,}", "……", line)


def finish_soft_pause(line: str, hard_mark: str) -> str:
    return _SOFT_PAUSE_END_RE.sub(hard_mark + r"\1", line)


def attach_without_pause(line: str, next_line: str, uses_cjk: bool) -> bool:
    if not uses_cjk or not next_line:
        return False
    current = line.rstrip(_CLOSING_QUOTES)
    if _LINE_PAUSE_RE.search(current) or _COMPLETE_ACTION_TAIL_RE.search(current):
        return False
    following = next_line.lstrip(_CLOSING_QUOTES)
    return bool(
        _CONTINUATION_TAIL_RE.search(current)
        or _NEXT_TEMPORAL_SUFFIX_RE.search(following)
        or _NEXT_CONTINUATION_START_RE.search(following)
    )


def prefer_tight_line_join(
    line: str,
    next_line: str,
    uses_cjk: bool,
    chars_in_sentence: int,
    max_clause_chars: int,
) -> bool:
    if not uses_cjk or not next_line:
        return False
    current = line.rstrip(_CLOSING_QUOTES)
    following = next_line.lstrip(_CLOSING_QUOTES)
    if _LINE_PAUSE_RE.search(current):
        return False
    if chars_in_sentence >= max_clause_chars:
        return False
    if _NEXT_PAUSE_START_RE.search(following):
        return False
    if _COMPLETE_ACTION_TAIL_RE.search(current):
        return False
    return True


def normalize_tts_text(value: str, *, max_clause_chars: int = 36, max_lines_per_sentence: int = 3) -> str:
    del max_clause_chars, max_lines_per_sentence
    raw_text = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw_text:
        return ""
    raw_text = re.sub(r"[ \t\u3000]+\n", "\n", raw_text)
    raw_text = re.sub(r"\n[ \t\u3000]+", "\n", raw_text)
    paragraphs: list[str] = []
    for paragraph in re.split(r"\n\s*\n+", raw_text):
        lines = [clean_tts_line(line) for line in paragraph.splitlines()]
        lines = [line for line in lines if line]
        if lines:
            paragraphs.append("\n".join(lines))
    return "\n\n".join(paragraphs).strip()


def request_text(request: dict) -> str:
    text = normalize_tts_text(request.get("text") or "")
    if str(request.get("mode") or "").lower() == "preview" and len(text) > 180:
        return text[:180]
    return text


def bounded_pause_ms(value: object, default: int = 0) -> int:
    try:
        numeric = int(float(value))
    except (TypeError, ValueError):
        numeric = default
    return max(0, min(numeric, 1200))


_FALLBACK_LINE_PAUSE_MS = 180
_FALLBACK_SOFT_PAUSE_MS = 220
_FALLBACK_HARD_PAUSE_MS = 360
_FALLBACK_PARAGRAPH_PAUSE_MS = 520


def fallback_tts_segments(text: str) -> list[dict]:
    text = str(text or "").strip()
    if not text:
        return []
    uses_cjk = bool(_CJK_RE.search(text))
    if not uses_cjk:
        return [{"text": text, "pause_ms": 0, "pause_kind": "none"}]
    segments: list[dict] = []
    current: list[str] = []
    for index, char in enumerate(text):
        current.append(char)
        segment_text = "".join(current).strip()
        if char in "\u3002\uff01\uff1f!?\uff1b;" and segment_text:
            if index + 1 < len(text) and text[index + 1] == "\n":
                pause_kind = "paragraph" if index + 2 < len(text) and text[index + 2] == "\n" else "line"
            else:
                pause_kind = "hard"
            pause_ms = {
                "line": _FALLBACK_LINE_PAUSE_MS,
                "paragraph": _FALLBACK_PARAGRAPH_PAUSE_MS,
            }.get(pause_kind, _FALLBACK_HARD_PAUSE_MS)
            segments.append({"text": segment_text, "pause_ms": pause_ms, "pause_kind": pause_kind})
            current = []
        elif char == "\n" and segment_text:
            pause_kind = "paragraph" if index + 1 < len(text) and text[index + 1] == "\n" else "line"
            pause_ms = _FALLBACK_PARAGRAPH_PAUSE_MS if pause_kind == "paragraph" else _FALLBACK_LINE_PAUSE_MS
            segments.append({"text": segment_text, "pause_ms": pause_ms, "pause_kind": pause_kind})
            current = []
        elif char in "\uff0c,\u3001\uff1a:" and len(segment_text) >= 28:
            segments.append({"text": segment_text, "pause_ms": _FALLBACK_SOFT_PAUSE_MS, "pause_kind": "soft"})
            current = []
    tail = "".join(current).strip()
    if tail:
        segments.append({"text": tail, "pause_ms": 0, "pause_kind": "none"})
    if segments:
        segments[-1]["pause_ms"] = 0
        segments[-1]["pause_kind"] = "none"
    return segments or [{"text": text, "pause_ms": 0, "pause_kind": "none"}]


def request_tts_segments(request: dict) -> list[dict]:
    raw_segments = request.get("text_segments")
    segments: list[dict] = []
    if isinstance(raw_segments, list):
        for item in raw_segments:
            if not isinstance(item, dict):
                continue
            text = normalize_tts_text(item.get("text") or "")
            if not text:
                continue
            segments.append(
                {
                    "text": text,
                    "pause_ms": bounded_pause_ms(item.get("pause_ms"), 0),
                    "pause_kind": str(item.get("pause_kind") or ""),
                }
            )
    if not segments:
        text = request_text(request)
        if text:
            segments = fallback_tts_segments(text)
    if segments:
        segments[-1]["pause_ms"] = 0
        segments[-1]["pause_kind"] = "none"
    return segments


def write_silence_frames(target, frames: int, channels: int, sample_width: int) -> None:
    if frames <= 0:
        return
    target.writeframes(b"\0" * int(frames) * int(channels) * int(sample_width))


def concatenate_wav_segments(segments: list[tuple[Path, int]], output_path: Path) -> dict:
    if not segments:
        raise RuntimeError("No generated WAV segments to concatenate.")
    output_path = Path(output_path)
    total_frames = 0
    pause_frames = 0
    params = None
    with wave.open(str(output_path), "wb") as target:
        for index, (segment_path, pause_ms) in enumerate(segments):
            with wave.open(str(segment_path), "rb") as source:
                current_params = source.getparams()
                if params is None:
                    params = current_params
                    target.setparams(current_params)
                elif (
                    current_params.nchannels != params.nchannels
                    or current_params.sampwidth != params.sampwidth
                    or current_params.framerate != params.framerate
                    or current_params.comptype != params.comptype
                ):
                    raise RuntimeError(f"Generated WAV segment format mismatch: {segment_path}")
                frames = source.getnframes()
                target.writeframes(source.readframes(frames))
                total_frames += int(frames)
                if index < len(segments) - 1:
                    silence_frames = int(round(params.framerate * bounded_pause_ms(pause_ms) / 1000.0))
                    write_silence_frames(target, silence_frames, params.nchannels, params.sampwidth)
                    total_frames += silence_frames
                    pause_frames += silence_frames
    return {
        "segment_count": len(segments),
        "inserted_pause_seconds": round(pause_frames / float(params.framerate), 3) if params else 0,
        "frames": total_frames,
    }


def detect_wav_silences(path: Path, *, min_duration_seconds: float = 0.18) -> dict:
    path = Path(path)
    with wave.open(str(path), "rb") as wav_file:
        channels = int(wav_file.getnchannels())
        sample_width = int(wav_file.getsampwidth())
        sample_rate = int(wav_file.getframerate())
        raw = wav_file.readframes(wav_file.getnframes())
    if sample_width != 2 or sample_rate <= 0 or not raw:
        return {"count": 0, "long_count": 0, "silences": []}
    values = struct.unpack("<" + "h" * (len(raw) // 2), raw)
    if channels > 1:
        values = values[::channels]
    window = max(1, int(sample_rate * 0.05))
    hop = max(1, int(sample_rate * 0.025))
    rms_values: list[float] = []
    for start in range(0, max(0, len(values) - window + 1), hop):
        frame = values[start : start + window]
        if not frame:
            continue
        rms_values.append(math.sqrt(sum(sample * sample for sample in frame) / float(len(frame))) / 32768.0)
    if not rms_values:
        return {"count": 0, "long_count": 0, "silences": []}
    sorted_rms = sorted(rms_values)
    quiet_floor = sorted_rms[int(len(sorted_rms) * 0.10)]
    threshold = max(0.004, min(0.03, quiet_floor * 2.8 if quiet_floor > 0 else 0.004))
    silent_flags = [value < threshold for value in rms_values]
    silences: list[dict] = []
    start_index = None
    for index, is_silent in enumerate(silent_flags + [False]):
        if is_silent and start_index is None:
            start_index = index
        if not is_silent and start_index is not None:
            duration = (index - start_index) * hop / float(sample_rate)
            if duration >= min_duration_seconds:
                silences.append(
                    {
                        "start": round(start_index * hop / float(sample_rate), 3),
                        "end": round(index * hop / float(sample_rate), 3),
                        "duration": round(duration, 3),
                    }
                )
            start_index = None
    return {
        "count": len(silences),
        "long_count": sum(1 for item in silences if item["duration"] >= 0.25),
        "threshold": round(threshold, 5),
        "silences": silences[:80],
    }


def infer_segmented_audio(
    tts,
    voice_path: Path,
    segments: list[dict],
    output_path: Path,
    job_dir: Path,
    job_id: str,
    kwargs: dict,
    max_tokens: int,
) -> dict:
    generated_segments: list[tuple[Path, int]] = []
    temporary_paths: list[Path] = []
    total = len(segments)
    Path(job_dir).mkdir(parents=True, exist_ok=True)
    try:
        for index, item in enumerate(segments, start=1):
            segment_path = Path(job_dir) / f"segment_{index:04d}_{uuid.uuid4().hex[:8]}.wav"
            temporary_paths.append(segment_path)
            emit_event(
                {
                    "type": "status",
                    "job_id": job_id,
                    "message": f"正在生成第 {index}/{total} 段配音",
                    "segment_index": index,
                    "segment_count": total,
                }
            )
            result_path = tts.infer_fast(
                str(voice_path),
                str(item.get("text") or ""),
                str(segment_path),
                verbose=False,
                max_text_tokens_per_sentence=max_tokens,
                sentences_bucket_max_size=1,
                **dict(kwargs),
            )
            if str(result_path or "") and Path(str(result_path)).resolve() != segment_path.resolve():
                candidate = Path(str(result_path)).expanduser().resolve()
                if candidate.is_file():
                    shutil.copy2(candidate, segment_path)
            validate_wav(segment_path)
            generated_segments.append((segment_path, bounded_pause_ms(item.get("pause_ms"), 0)))
        return concatenate_wav_segments(generated_segments, output_path)
    finally:
        for path in temporary_paths:
            try:
                path.unlink()
            except FileNotFoundError:
                pass


def int_request(request: dict, key: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(float(request.get(key, os.environ.get(f"SHUYING_INDEXTTS1_{key.upper()}", default))))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def float_request(request: dict, key: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(request.get(key, os.environ.get(f"SHUYING_INDEXTTS1_{key.upper()}", default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def bool_request(request: dict, key: str, default: bool) -> bool:
    value = request.get(key, os.environ.get(f"SHUYING_INDEXTTS1_{key.upper()}", default))
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "none", ""}


def generation_options(request: dict) -> tuple[dict, int, int]:
    kwargs = {
        "do_sample": bool_request(request, "do_sample", True),
        "top_p": float_request(request, "top_p", 0.8, 0.0, 1.0),
        "top_k": int_request(request, "top_k", 30, 0, 100),
        "temperature": float_request(request, "temperature", 1.0, 0.1, 2.0),
        "length_penalty": float_request(request, "length_penalty", 0.0, -2.0, 2.0),
        "num_beams": int_request(request, "num_beams", 1, 1, 10),
        "repetition_penalty": float_request(request, "repetition_penalty", 10.0, 0.1, 20.0),
        "max_mel_tokens": int_request(request, "max_mel_tokens", 600, 50, 2400),
    }
    max_tokens = int_request(request, "max_text_tokens_per_sentence", 80, 20, 240)
    bucket_size = int_request(request, "sentences_bucket_max_size", 4, 1, 16)
    return kwargs, max_tokens, bucket_size


def run_request(request: dict, tts=None) -> dict:
    started = time.perf_counter()
    output_path = Path(str(request.get("output_path") or "")).expanduser().resolve()
    if output_path.suffix.lower() != ".wav":
        raise ValueError("IndexTTS 1.5 output path must be a WAV file.")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    voice_path = Path(str(request.get("voice_path") or "")).expanduser().resolve()
    if not voice_path.is_file():
        raise FileNotFoundError("Missing reference voice audio for IndexTTS 1.5.")
    segments = request_tts_segments(request)
    text = "".join(str(item.get("text") or "") for item in segments).strip() or request_text(request)
    if not text or not segments:
        raise ValueError("Text is empty; cannot generate cloned voice.")
    if tts is None:
        tts = build_tts()

    job_id = str(request.get("job_id") or uuid.uuid4().hex)
    partial_output = staged_output_path(output_path, job_id)
    keep_partial = False
    try:
        kwargs, max_tokens, bucket_size = generation_options(request)
        emit_event({"type": "status", "job_id": job_id, "message": "正在使用 IndexTTS 1.5 快速生成"})
        inference_started = time.perf_counter()
        segment_info = {
            "segment_count": 1,
            "inserted_pause_seconds": 0,
        }
        if len(segments) > 1:
            segment_info = infer_segmented_audio(
                tts,
                voice_path,
                segments,
                partial_output,
                Path(str(request.get("job_dir") or partial_output.parent)),
                job_id,
                kwargs,
                max_tokens,
            )
            result_path = str(partial_output)
        else:
            result_path = tts.infer_fast(
                str(voice_path),
                text,
                str(partial_output),
                verbose=False,
                max_text_tokens_per_sentence=max_tokens,
                sentences_bucket_max_size=bucket_size,
                **kwargs,
            )
        emit_event({
            "type": "status",
            "job_id": job_id,
            "message": f"IndexTTS 1.5 推理完成，用时 {time.perf_counter() - inference_started:.2f} 秒",
        })
        if str(result_path or "") and Path(str(result_path)).resolve() != partial_output.resolve():
            candidate = Path(str(result_path)).expanduser().resolve()
            if candidate.is_file():
                shutil.copy2(candidate, partial_output)
        postprocess_audio(partial_output, str(request.get("ffmpeg_path") or ""), request.get("speed", 50))
        info = validate_wav(partial_output)
        silence_info = detect_wav_silences(partial_output)
        parent_commit = bool(request.get("parent_commit"))
        if parent_commit:
            keep_partial = True
        else:
            partial_output.replace(output_path)
        output_for_size = partial_output if parent_commit else output_path
        result = {
            "ok": True,
            "engine": "indextts1",
            "model": "IndexTTS 1.5",
            "output_path": str(output_path),
            "elapsed_seconds": round(time.perf_counter() - started, 2),
            "size": output_for_size.stat().st_size,
            "tts_segments": int(segment_info.get("segment_count", len(segments))),
            "inserted_pause_seconds": float(segment_info.get("inserted_pause_seconds", 0) or 0),
            "detected_pause_count": int(silence_info.get("count", 0) or 0),
            "detected_long_pause_count": int(silence_info.get("long_count", 0) or 0),
            **info,
        }
        if parent_commit:
            result["staged_output_path"] = str(partial_output)
        return result
    finally:
        if not keep_partial:
            try:
                partial_output.unlink()
            except FileNotFoundError:
                pass


def parent_process_is_alive(parent_pid: int) -> bool:
    try:
        parent_pid = int(parent_pid or 0)
    except (TypeError, ValueError):
        return False
    if parent_pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.OpenProcess(0x00100000, False, parent_pid)
            if not handle:
                return False
            try:
                return kernel32.WaitForSingleObject(handle, 0) == 0x00000102
            finally:
                kernel32.CloseHandle(handle)
        except (AttributeError, OSError):
            return False
    try:
        os.kill(parent_pid, 0)
        return True
    except OSError:
        return False


def start_parent_watchdog(parent_pid: int) -> None:
    if int(parent_pid or 0) <= 0:
        return

    def watch_parent() -> None:
        while True:
            time.sleep(1.0)
            if not parent_process_is_alive(parent_pid):
                os._exit(0)

    threading.Thread(target=watch_parent, name="shuying-indextts1-parent-watchdog", daemon=True).start()


def terminate_process_by_pid(process_pid: int) -> None:
    try:
        process_pid = int(process_pid or 0)
    except (TypeError, ValueError):
        return
    if process_pid <= 0:
        return
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.OpenProcess(0x0001, False, process_pid)
            if not handle:
                return
            try:
                kernel32.TerminateProcess(handle, 1)
            finally:
                kernel32.CloseHandle(handle)
            return
        except (AttributeError, OSError):
            return
    try:
        os.kill(process_pid, 15)
    except OSError:
        pass


def watchdog_main(parent_pid: int, tts_pid: int) -> int:
    while parent_process_is_alive(tts_pid):
        if not parent_process_is_alive(parent_pid):
            terminate_process_by_pid(tts_pid)
            return 0
        time.sleep(0.5)
    return 0


def daemon_file_loop(daemon_dir: Path, tts) -> int:
    jobs_dir = daemon_dir / "jobs"
    results_dir = daemon_dir / "results"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    stop_flag = daemon_dir / "stop.flag"
    while True:
        if stop_flag.exists():
            emit_event({"type": "stopped", "message": "IndexTTS 1.5 后端已停止"})
            return 0
        jobs = sorted(jobs_dir.glob("*.json"), key=lambda path: path.stat().st_mtime)
        if not jobs:
            time.sleep(0.1)
            continue
        for request_path in jobs:
            job_id = request_path.stem
            claimed_path = request_path.with_suffix(".running")
            try:
                try:
                    request_path.replace(claimed_path)
                except (FileNotFoundError, OSError):
                    continue
                request = read_json(claimed_path)
                job_id = str(request.get("job_id") or job_id)
                emit_event({"type": "status", "job_id": job_id, "message": "已收到任务，正在生成"})
                result = run_request(request, tts=tts)
                result.update({"ok": True, "type": "done", "job_id": job_id})
                write_json_atomic(results_dir / f"{job_id}.json", result)
                emit_event(result)
                emit_event({"type": "idle", "message": "IndexTTS 1.5 已预热，可直接生成"})
            except Exception as error:
                result = {
                    "ok": False,
                    "type": "error",
                    "job_id": job_id,
                    "engine": "indextts1",
                    "error": str(error),
                    "message": str(error),
                    "traceback": traceback.format_exc(),
                }
                write_json_atomic(results_dir / f"{job_id}.json", result)
                emit_event(result)
            finally:
                for stale_path in (request_path, claimed_path):
                    try:
                        stale_path.unlink()
                    except OSError:
                        pass


def daemon_main(daemon_dir_arg: str = "", parent_pid: int = 0) -> int:
    daemon_dir = Path(daemon_dir_arg) if daemon_dir_arg else None
    start_parent_watchdog(parent_pid)
    identity = {"pid": os.getpid(), "parent_pid": int(parent_pid or 0), "engine": "indextts1"}
    try:
        emit_event({"type": "status", "message": "正在后台预热 IndexTTS 1.5 模型", **identity})
        tts = build_tts()
        ready = {"type": "ready", "message": "IndexTTS 1.5 已预热，后续生成会直接复用模型", **identity}
        emit_event(ready)
        if daemon_dir:
            daemon_dir.mkdir(parents=True, exist_ok=True)
            write_json_atomic(daemon_dir / "ready.json", ready)
            write_json_atomic(daemon_dir / "state.json", ready)
    except Exception as error:
        fatal = {
            "type": "fatal",
            "message": str(error),
            "traceback": traceback.format_exc(),
            **identity,
        }
        if daemon_dir:
            daemon_dir.mkdir(parents=True, exist_ok=True)
            write_json_atomic(daemon_dir / "fatal.json", fatal)
            write_json_atomic(daemon_dir / "state.json", fatal)
        emit_event(fatal)
        return 1
    if daemon_dir:
        return daemon_file_loop(daemon_dir, tts)
    return 0


def main() -> int:
    if len(sys.argv) >= 4 and sys.argv[1] == "--watchdog":
        try:
            return watchdog_main(int(sys.argv[2]), int(sys.argv[3]))
        except (TypeError, ValueError):
            return 2
    if len(sys.argv) >= 2 and sys.argv[1] == "--daemon":
        daemon_dir_arg = sys.argv[2] if len(sys.argv) >= 3 else ""
        parent_pid = 0
        if "--parent-pid" in sys.argv:
            try:
                parent_pid = int(sys.argv[sys.argv.index("--parent-pid") + 1])
            except (IndexError, TypeError, ValueError):
                parent_pid = 0
        return daemon_main(daemon_dir_arg, parent_pid=parent_pid)
    if len(sys.argv) != 3:
        print("usage: indextts1_runner.py request.json result.json", file=sys.stderr)
        return 2
    request_path = Path(sys.argv[1])
    result_path = Path(sys.argv[2])
    try:
        request = read_json(request_path)
        request.setdefault("job_dir", str(request_path.parent))
        tts = build_tts()
        result = run_request(request, tts=tts)
        write_json_atomic(result_path, result)
        emit(f"生成完成：{result['output_path']}")
        return 0
    except Exception as error:
        result = {
            "ok": False,
            "engine": "indextts1",
            "error": str(error),
            "traceback": traceback.format_exc(),
        }
        try:
            write_json_atomic(result_path, result)
        except Exception:
            pass
        print(result["traceback"], file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
