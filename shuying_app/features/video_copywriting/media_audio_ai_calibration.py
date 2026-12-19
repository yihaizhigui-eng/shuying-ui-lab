# -*- coding: utf-8 -*-
"""AI audio calibration for ASR evidence.

This layer asks an audio-capable model to listen to short movie dialogue spans.
It does not rewrite or "fix" dialogue locally; it only promotes model-heard
audio text into the verbatim dialogue pool and demotes unverified ASR text.
"""

from __future__ import annotations

import base64
import concurrent.futures
import difflib
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path

from shuying_app.services.process_manager import get_background_process_creationflags

_deps = {}
BASE_DIR = Path(".")
AIManager = None


def configure_video_copywriting_media_audio_ai_calibration_dependencies(**deps):
    global BASE_DIR, AIManager
    _deps.update(deps)
    BASE_DIR = deps.get("BASE_DIR", BASE_DIR)
    AIManager = deps.get("AIManager", AIManager)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"video copywriting AI audio calibration dependency not configured: {name}")
    return value


def get_ffmpeg_path(*args, **kwargs):
    return _dep("get_ffmpeg_path")(*args, **kwargs)


def get_ffmpeg_worker_threads(*args, **kwargs):
    return _dep("get_ffmpeg_worker_threads")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


def _env_bool(name, default=True):
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return bool(default)
    if raw in {"0", "false", "off", "no", "disable", "disabled"}:
        return False
    if raw in {"1", "true", "on", "yes", "enable", "enabled"}:
        return True
    return bool(default)


def _env_int(name, default, min_value, max_value):
    try:
        value = int(os.environ.get(name, "").strip() or default)
    except (TypeError, ValueError):
        value = int(default)
    return max(min(int(value), int(max_value)), int(min_value))


def _env_int_optional(name, default, min_value, max_value):
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(float(raw))
    except (TypeError, ValueError):
        return default
    return max(min(int(value), int(max_value)), int(min_value))


def _seconds_text(seconds):
    seconds = max(float(seconds or 0.0), 0.0)
    minutes = int(seconds // 60)
    rem = seconds - minutes * 60
    return f"{minutes:02d}:{rem:06.3f}"


def _clean_text(text):
    text = _repair_mojibake_text(str(text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^[\-\*\d\.\s、]+", "", text).strip()
    return text


def _split_calibrated_text_for_timing(text, duration, max_parts=12):
    text = _clean_text(text)
    duration = max(float(duration or 0.0), 0.0)
    if len(text) < 60 or duration < 6.0:
        return [text] if text else []
    strong_units = [part.strip() for part in re.split(r"(?<=[。！？!?；;])", text) if part.strip()]
    units = []
    for unit in strong_units or [text]:
        if len(unit) > 42 and "，" in unit:
            units.extend(part.strip() for part in re.split(r"(?<=，)", unit) if part.strip())
        else:
            units.append(unit)
    units = [unit for unit in units if unit]
    if len(units) <= 1:
        return [text]
    target_parts = max(2, min(int(math.ceil(duration / 4.5)), int(max_parts or 12)))
    while len(units) > target_parts:
        merge_index = min(
            range(len(units) - 1),
            key=lambda index: len(units[index]) + len(units[index + 1]),
        )
        units[merge_index : merge_index + 2] = [units[merge_index] + units[merge_index + 1]]
    return units


def _repair_mojibake_text(text):
    current = str(text or "")
    if not current:
        return ""
    if not re.search(r"[ÃÂÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖÙÚÛÜÝßàáâãäåæçèéêëìíîïðñòóôõöùúûüýÿ]", current):
        return current
    try:
        repaired = current.encode("latin1", errors="ignore").decode("utf-8", errors="ignore")
    except Exception:
        return current
    current_cjk = len(re.findall(r"[\u4e00-\u9fff]", current))
    repaired_cjk = len(re.findall(r"[\u4e00-\u9fff]", repaired))
    return repaired if repaired_cjk > current_cjk else current


def _text_hash(text):
    return hashlib.sha1(str(text or "").encode("utf-8", errors="ignore")).hexdigest()[:16]


def _compact_alignment_text(text):
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", str(text or "").lower())


def _alignment_similarity(left, right):
    left_norm = _compact_alignment_text(left)
    right_norm = _compact_alignment_text(right)
    if not left_norm or not right_norm:
        return 0.0
    score = difflib.SequenceMatcher(None, left_norm, right_norm).ratio()
    if left_norm in right_norm or right_norm in left_norm:
        score = max(score, 0.82)
    return score


def _parse_json_object(text):
    raw = str(text or "").strip()
    if not raw:
        return {}
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I).strip()
        raw = re.sub(r"\s*```$", "", raw).strip()
    try:
        return json.loads(raw)
    except Exception:
        pass
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            return {}
    return {}


class VideoCopywritingMediaAudioAICalibrationMixin:
    def is_video_copywriting_audio_ai_calibration_enabled(self):
        return _env_bool("SHUYING_ASR_AI_AUDIO_CALIBRATION", True)

    def get_video_copywriting_audio_calibration_workers(self):
        return _env_int("SHUYING_ASR_AI_CALIBRATION_WORKERS", 2, 1, 4)

    def get_video_copywriting_audio_calibration_provider_order(self):
        env_provider = os.environ.get("SHUYING_ASR_AI_CALIBRATION_PROVIDER", "").strip()
        order = []
        if env_provider:
            order.append(env_provider)
        order.extend(("shuying_official", "aggregator", "gemini", "openai"))
        try:
            active_key, _provider = self.ai_api.get_provider()
        except Exception:
            active_key = ""
        if active_key:
            order.append(str(active_key).strip())
        result = []
        for key in order:
            if key and key not in result:
                result.append(key)
        return result

    def resolve_video_copywriting_audio_calibration_route(self, selected_model=""):
        env_model = os.environ.get("SHUYING_ASR_AI_CALIBRATION_MODEL", "").strip()
        default_model = env_model or "gemini-3.1-pro-preview"
        chosen_provider_key = ""
        chosen_provider = {}
        for provider_key in self.get_video_copywriting_audio_calibration_provider_order():
            try:
                _key, provider = self.ai_api.get_provider(provider_key)
            except Exception:
                continue
            if not isinstance(provider, dict):
                continue
            if not str(provider.get("base_url") or "").strip() or not str(provider.get("api_key") or "").strip():
                continue
            chosen_provider_key = provider_key
            chosen_provider = provider
            break
        if not chosen_provider_key:
            raise RuntimeError("音频大模型校准 API 未就绪：客户包没有可用的自定义音频校准路由。")
        provider_model = str((chosen_provider or {}).get("model") or "").strip()
        candidate = env_model or provider_model or default_model
        candidate_lower = candidate.lower()
        provider_text = " ".join(
            str((chosen_provider or {}).get(key) or "") for key in ("label", "name", "base_url")
        ).lower()
        if "gemini" in candidate_lower:
            model = candidate
        elif "audio" in candidate_lower and ("gpt" in candidate_lower or "gemini" in candidate_lower):
            model = candidate
        elif chosen_provider_key in {"shuying_official", "aggregator", "gemini"}:
            model = default_model
        elif "openai" in provider_text or chosen_provider_key == "openai":
            model = env_model or "gpt-4o-audio-preview"
        else:
            model = default_model
        return {
            "provider_key": chosen_provider_key,
            "provider_label": str(chosen_provider.get("label") or chosen_provider.get("name") or chosen_provider_key),
            "model": model,
        }


    def build_video_copywriting_audio_calibration_cache_model_key(self, route):
        route = route if isinstance(route, dict) else {}
        provider_key = str(route.get("provider_key") or "default").strip()
        model = str(route.get("model") or "").strip()
        return f"{provider_key}::{model}"

    def build_video_copywriting_audio_calibration_groups(self, audio_segments, duration=None):
        max_group_seconds = float(os.environ.get("SHUYING_ASR_AI_CALIBRATION_GROUP_SECONDS", "28") or 28)
        max_group_seconds = max(4.0, min(max_group_seconds, 30.0))
        max_gap_seconds = float(os.environ.get("SHUYING_ASR_AI_CALIBRATION_GAP_SECONDS", "3.0") or 3.0)
        max_gap_seconds = max(0.15, min(max_gap_seconds, 3.0))
        max_lines = _env_int("SHUYING_ASR_AI_CALIBRATION_GROUP_LINES", 16, 2, 20)
        normalized = []
        for index, item in enumerate(audio_segments or []):
            if not isinstance(item, dict):
                continue
            try:
                start = float(item.get("start", 0.0) or 0.0)
                end = float(item.get("end", start) or start)
            except (TypeError, ValueError):
                continue
            text = _clean_text(item.get("text", ""))
            if not text:
                continue
            if end < start:
                end = start
            normalized.append(
                {
                    "index": index,
                    "start": max(start, 0.0),
                    "end": max(end, start + 0.05),
                    "text": text,
                    "speaker": item.get("speaker"),
                }
            )
        normalized.sort(key=lambda row: (row["start"], row["end"], row["index"]))
        groups = []
        current = None
        for item in normalized:
            if current is None:
                current = {
                    "start": item["start"],
                    "end": item["end"],
                    "items": [item],
                }
                continue
            gap = item["start"] - current["end"]
            merged_duration = max(item["end"], current["end"]) - current["start"]
            if gap <= max_gap_seconds and merged_duration <= max_group_seconds and len(current["items"]) < max_lines:
                current["end"] = max(current["end"], item["end"])
                current["items"].append(item)
            else:
                groups.append(current)
                current = {
                    "start": item["start"],
                    "end": item["end"],
                    "items": [item],
                }
        if current:
            groups.append(current)
        return groups

    def get_video_copywriting_audio_calibration_max_groups(self, groups, duration=None):
        default_limit = _env_int_optional(
            "SHUYING_ASR_AI_CALIBRATION_DEFAULT_MAX_GROUPS",
            0,
            0,
            240,
        )
        max_groups = _env_int_optional(
            "SHUYING_ASR_AI_CALIBRATION_MAX_GROUPS",
            default_limit,
            0,
            1200,
        )
        if max_groups <= 0:
            return 0
        return max(1, min(int(max_groups), len(groups or [])))

    def select_video_copywriting_audio_calibration_groups(self, groups, max_groups):
        groups = list(groups or [])
        total = len(groups)
        if max_groups <= 0 or total <= max_groups:
            return groups
        if max_groups == 1:
            return [groups[0]]

        selected_indexes = set()
        edge_count = min(4, max_groups // 6)
        if edge_count > 0:
            selected_indexes.update(range(edge_count))
            selected_indexes.update(range(max(total - edge_count, 0), total))

        remaining = max_groups - len(selected_indexes)
        if remaining > 0:
            start = edge_count
            end = max(total - edge_count - 1, start)
            if remaining == 1:
                selected_indexes.add((start + end) // 2)
            else:
                span = max(end - start, 1)
                for offset in range(remaining):
                    selected_indexes.add(round(start + span * offset / max(remaining - 1, 1)))

        if len(selected_indexes) < max_groups:
            for index in range(total):
                selected_indexes.add(index)
                if len(selected_indexes) >= max_groups:
                    break
        return [groups[index] for index in sorted(selected_indexes)[:max_groups]]

    def get_video_copywriting_audio_calibration_cache_dir(self):
        try:
            root = self.get_video_copywriting_audio_cache_dir()
        except Exception:
            root = BASE_DIR / "cache" / "video_copywriting_audio"
        cache_dir = Path(root) / "ai_audio_calibration"
        cache_dir.mkdir(parents=True, exist_ok=True)
        return cache_dir

    def build_video_copywriting_audio_calibration_cache_key(self, video_path, model, group):
        raw_lines = "\n".join(item.get("text", "") for item in group.get("items", []))
        seed = {
            "version": "ai-audio-calibration-v3-audio-only",
            "video": str(video_path or ""),
            "model": str(model or ""),
            "start": round(float(group.get("start", 0.0) or 0.0), 3),
            "end": round(float(group.get("end", 0.0) or 0.0), 3),
            "raw": raw_lines,
        }
        return _text_hash(json.dumps(seed, ensure_ascii=False, sort_keys=True))

    def load_video_copywriting_audio_calibration_cache(self, video_path, model, group):
        path = self.get_video_copywriting_audio_calibration_cache_dir() / (
            self.build_video_copywriting_audio_calibration_cache_key(video_path, model, group) + ".json"
        )
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            return None
        if payload.get("version") != "ai-audio-calibration-v3-audio-only":
            return None
        return payload

    def save_video_copywriting_audio_calibration_cache(self, video_path, model, group, payload):
        path = self.get_video_copywriting_audio_calibration_cache_dir() / (
            self.build_video_copywriting_audio_calibration_cache_key(video_path, model, group) + ".json"
        )
        data = dict(payload or {})
        data["version"] = "ai-audio-calibration-v3-audio-only"
        data["cached_at"] = time.time()
        try:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def should_use_video_copywriting_audio_calibration_master(self, groups):
        if not _env_bool("SHUYING_ASR_AI_CALIBRATION_PCM_MASTER", True):
            return False
        min_groups = _env_int("SHUYING_ASR_AI_CALIBRATION_PCM_MASTER_MIN_GROUPS", 6, 2, 40)
        return len(groups or []) >= min_groups

    def get_video_copywriting_audio_calibration_master_path(self, video_path, task_id):
        source = Path(str(video_path or ""))
        try:
            stat = source.stat()
            seed = f"{source.resolve()}|{stat.st_size}|{getattr(stat, 'st_mtime_ns', int(stat.st_mtime * 1000000000))}"
        except OSError:
            seed = str(source)
        digest = hashlib.sha1(seed.encode("utf-8", errors="ignore")).hexdigest()[:20]
        temp_dir = Path(tempfile.gettempdir()) / "video_copywriting_audio" / f"task_{task_id}"
        temp_dir.mkdir(parents=True, exist_ok=True)
        return temp_dir / f"master_{digest}_16k_mono.wav"

    def is_video_copywriting_audio_calibration_master_ready(self, master_path, required_end_seconds=0.0):
        path = Path(master_path) if master_path else None
        if not path:
            return False
        try:
            if not path.exists() or path.stat().st_size <= 44:
                return False
            with wave.open(str(path), "rb") as source:
                required_frames = int(math.ceil(max(float(required_end_seconds or 0.0), 0.0) * 16000))
                format_ready = (
                    source.getnchannels() == 1
                    and source.getsampwidth() == 2
                    and source.getframerate() == 16000
                    and source.getnframes() > 0
                    and source.getnframes() >= required_frames
                )
                if not format_ready:
                    return False
                if required_frames > 0:
                    source.setpos(required_frames - 1)
                    return len(source.readframes(1)) == source.getnchannels() * source.getsampwidth()
                return True
        except (OSError, EOFError, TypeError, ValueError, wave.Error):
            return False

    def prepare_video_copywriting_audio_calibration_master(self, video_path, groups, task_id):
        max_end = max(
            (float((group or {}).get("end", 0.0) or 0.0) for group in groups or []),
            default=0.0,
        )
        master_path = self.get_video_copywriting_audio_calibration_master_path(video_path, task_id)
        if self.is_video_copywriting_audio_calibration_master_ready(master_path, required_end_seconds=max_end):
            return master_path
        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            raise RuntimeError("未找到 ffmpeg，无法生成音频校准母带")
        extract_seconds = max(max_end + 0.5, 1.0)
        command = [
            str(ffmpeg),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-t",
            f"{extract_seconds:.3f}",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(master_path),
        ]
        self.append_video_copywriting_backend_progress(
            "音频对白校准",
            0.391,
            f"正在一次性准备 16kHz 音频母带，后续 {len(groups or [])} 个校准片段直接无损切片",
            task_id=task_id,
            force=True,
            task_key="ai-audio-calibration-master",
        )
        result = self.run_video_copywriting_aux_process(
            command,
            task_id=task_id,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=get_background_process_creationflags(),
            timeout=max(180, min(7200, extract_seconds * 0.6 + 180)),
        )
        if result.returncode != 0 or not self.is_video_copywriting_audio_calibration_master_ready(
            master_path,
            required_end_seconds=max_end,
        ):
            try:
                master_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise RuntimeError("音频校准母带生成失败")
        self.append_backend_log(
            f"音频校准 PCM 母带已就绪：16kHz/单声道/16bit，后续 {len(groups or [])} 个片段不再重复启动 ffmpeg。"
        )
        return master_path

    def extract_video_copywriting_audio_calibration_slice_from_master(self, master_path, group, task_id):
        start = max(float(group.get("start", 0.0) or 0.0) - 0.18, 0.0)
        end = max(float(group.get("end", start) or start) + 0.18, start + 0.6)
        temp_dir = Path(tempfile.gettempdir()) / "video_copywriting_audio" / f"task_{task_id}"
        temp_dir.mkdir(parents=True, exist_ok=True)
        wav_path = temp_dir / f"cal_{int(start * 1000):09d}_{int(end * 1000):09d}.wav"
        with wave.open(str(master_path), "rb") as source:
            frame_rate = source.getframerate()
            total_frames = source.getnframes()
            if source.getnchannels() != 1 or source.getsampwidth() != 2 or frame_rate != 16000:
                raise RuntimeError("音频校准母带格式不正确")
            start_frame = max(0, int(math.floor(start * frame_rate)))
            end_frame = max(start_frame + 1, int(math.ceil(end * frame_rate)))
            if start_frame >= total_frames or end_frame > total_frames:
                raise RuntimeError(
                    f"音频校准母带覆盖不足：需要 {end_frame} 帧，实际 {total_frames} 帧"
                )
            source.setpos(start_frame)
            expected_frames = max(end_frame - start_frame, 1)
            pcm = source.readframes(expected_frames)
            params = source.getparams()
        expected_bytes = expected_frames * params.nchannels * params.sampwidth
        if len(pcm) != expected_bytes:
            raise RuntimeError(
                f"音频校准母带切片不完整：需要 {expected_bytes} 字节，实际 {len(pcm)} 字节"
            )
        with wave.open(str(wav_path), "wb") as target:
            target.setnchannels(params.nchannels)
            target.setsampwidth(params.sampwidth)
            target.setframerate(params.framerate)
            target.setcomptype(params.comptype, params.compname)
            target.writeframes(pcm)
        if not wav_path.exists() or wav_path.stat().st_size <= 44:
            raise RuntimeError("音频校准母带切片失败")
        return wav_path

    def extract_video_copywriting_audio_calibration_slice(self, video_path, group, task_id, master_path=None):
        if master_path:
            try:
                return self.extract_video_copywriting_audio_calibration_slice_from_master(
                    master_path,
                    group,
                    task_id,
                )
            except Exception as error:
                self.append_backend_log(
                    f"音频校准母带切片失败，当前片段回退 ffmpeg 直切：{redact_ai_secret(str(error))[:160]}",
                    level="WARN",
                )
        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            raise RuntimeError("未找到 ffmpeg，无法切出音频校准片段")
        start = max(float(group.get("start", 0.0) or 0.0) - 0.18, 0.0)
        end = max(float(group.get("end", start) or start) + 0.18, start + 0.6)
        temp_dir = Path(tempfile.gettempdir()) / "video_copywriting_audio" / f"task_{task_id}"
        temp_dir.mkdir(parents=True, exist_ok=True)
        wav_path = temp_dir / f"cal_{int(start * 1000):09d}_{int(end * 1000):09d}.wav"
        command = [
            str(ffmpeg),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{max(end - start, 0.6):.3f}",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ]
        result = self.run_video_copywriting_aux_process(
            command,
            task_id=task_id,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=get_background_process_creationflags(),
            timeout=90,
        )
        if result.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size <= 0:
            raise RuntimeError("音频校准切片失败")
        return wav_path

    def build_video_copywriting_audio_calibration_messages(self, wav_path, group):
        slot_lines = []
        for index, item in enumerate(group.get("items", []), 1):
            slot_lines.append(
                f"{index}. [{_seconds_text(item.get('start'))} -> {_seconds_text(item.get('end'))}]"
            )
        prompt = (
            "你只负责听这段电影原声音频，输出原语言逐字对白。\n"
            "不要参考任何 ASR 文字候选，因为候选可能有同音错字；必须以音频为准。\n"
            "不要写剧情，不要解释，不要润色，不要翻译，不要补全听不清的内容。\n"
            "尽量按下方时间槽顺序拆句；听不清或同音字无法确定就输出[听不清]，confidence 用 low。\n"
            "请返回 JSON，不要 Markdown。格式：\n"
            '{"language":"auto","segments":[{"text":"逐字对白","confidence":"high|medium|low"}]}\n\n'
            "时间槽：\n"
            + "\n".join(slot_lines)
        )
        encoded = base64.b64encode(Path(wav_path).read_bytes()).decode("ascii")
        return [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "input_audio", "input_audio": {"data": encoded, "format": "wav"}},
                ],
            }
        ]

    def call_video_copywriting_audio_calibration_ai(self, wav_path, group, route):
        if AIManager is None:
            raise RuntimeError("AIManager 未配置，无法进行音频校准")
        ai = AIManager(self.ai_api)
        timeout = _env_int("SHUYING_ASR_AI_CALIBRATION_TIMEOUT", 120, 30, 300)
        route = route if isinstance(route, dict) else {"model": str(route or "")}
        response = ai.chat(
            self.build_video_copywriting_audio_calibration_messages(wav_path, group),
            provider_key=route.get("provider_key"),
            model=route.get("model"),
            temperature=0,
            max_tokens=900,
            request_timeout=timeout,
            retries=1,
            task_kind="video_copywriting_asr_audio_calibration",
        )
        text = _repair_mojibake_text(self.ai_api.extract_text(response)).strip()
        data = _parse_json_object(text)
        if not isinstance(data, dict):
            data = {}
        segments = data.get("segments")
        has_segment_list = isinstance(segments, list)
        if not has_segment_list:
            segments = []
        cleaned = []
        for item in segments:
            if isinstance(item, str):
                text_value = item
                confidence = "medium"
            elif isinstance(item, dict):
                text_value = item.get("text")
                confidence = str(item.get("confidence") or "medium").strip().lower()
            else:
                continue
            text_value = _clean_text(text_value)
            if not text_value:
                continue
            if text_value in {"[听不清]", "听不清", "无法听清"}:
                cleaned.append({"text": "[听不清]", "confidence": "low"})
                continue
            cleaned.append({"text": text_value, "confidence": confidence or "medium"})
        # A valid audio-model response may say that a short ASR fragment has no
        # reliable quotable dialogue, for example filler sounds like "嗯嗯".
        # Treat that as a completed calibration with zero confirmed lines, not
        # as a transport/model failure that blocks the whole movie.
        empty_but_valid = has_segment_list and not cleaned
        return {
            "ok": bool(cleaned) or empty_but_valid,
            "language": str(data.get("language") or "").strip(),
            "segments": cleaned,
            "empty_but_valid": empty_but_valid,
            "raw_response": text[:2000],
        }

    def apply_video_copywriting_audio_calibration_result(self, audio_segments, group, result):
        original_segments = [dict(item) for item in audio_segments or [] if isinstance(item, dict)]
        group_items = [item for item in group.get("items", []) if isinstance(item, dict)]
        if not group_items:
            return original_segments, {"confirmed": 0, "unverified": 0}
        group_keys = {
            (
                round(float(item.get("start", 0.0) or 0.0), 3),
                round(float(item.get("end", 0.0) or 0.0), 3),
                _clean_text(item.get("text", "")),
            )
            for item in group_items
        }

        def matches_group(row):
            key = (
                round(float(row.get("start", 0.0) or 0.0), 3),
                round(float(row.get("end", 0.0) or 0.0), 3),
                _clean_text(row.get("text", "")),
            )
            return key in group_keys

        start = min(float(item.get("start", 0.0) or 0.0) for item in group_items)
        end = max(float(item.get("end", start) or start) for item in group_items)
        duration = max(end - start, 0.1)
        calibrated = []
        for item in result.get("segments") or []:
            text = _clean_text(item.get("text") if isinstance(item, dict) else item)
            confidence = str((item or {}).get("confidence") if isinstance(item, dict) else "medium").lower()
            if not text or text in {"[听不清]", "听不清", "无法听清"} or confidence == "low":
                continue
            calibrated.append({"text": text, "confidence": confidence or "medium"})
        if len(calibrated) == 1:
            timing_parts = _split_calibrated_text_for_timing(calibrated[0]["text"], duration)
            if len(timing_parts) > 1:
                confidence = calibrated[0].get("confidence") or "medium"
                calibrated = [{"text": part, "confidence": confidence} for part in timing_parts]
        if not calibrated:
            updated = []
            unverified = 0
            for item in original_segments:
                row = dict(item)
                if matches_group(row):
                    row["verbatim_allowed"] = False
                    row["source"] = row.get("source") or "asr"
                    row["asr_ai_calibration"] = {
                        "status": "unverified",
                        "reason": "audio_model_uncertain",
                    }
                    unverified += 1
                updated.append(row)
            return updated, {"confirmed": 0, "unverified": unverified}
        step = duration / max(len(calibrated), 1)
        speakers = [item.get("speaker") for item in group_items if item.get("speaker") not in (None, "")]
        stable_speaker = speakers[0] if speakers and all(speaker == speakers[0] for speaker in speakers) else ""
        replacement = []
        raw_text = "\n".join(item.get("text", "") for item in group_items)
        assignments = self.align_video_copywriting_audio_calibration_timing(
            calibrated,
            group_items,
        )
        for offset, item in enumerate(calibrated):
            source_index = assignments[offset] if offset < len(assignments) else None
            source_item = group_items[source_index] if source_index is not None and 0 <= source_index < len(group_items) else None
            if source_item is not None:
                same_source_offsets = [
                    idx for idx, value in enumerate(assignments) if value == source_index
                ]
                source_start = float(source_item.get("start", start) or start)
                source_end = float(source_item.get("end", source_start) or source_start)
                if len(same_source_offsets) <= 1:
                    seg_start = source_start
                    seg_end = source_end
                else:
                    split_index = same_source_offsets.index(offset)
                    source_step = max(source_end - source_start, 0.05) / len(same_source_offsets)
                    seg_start = source_start + source_step * split_index
                    seg_end = source_end if split_index == len(same_source_offsets) - 1 else source_start + source_step * (split_index + 1)
            elif len(calibrated) == len(group_items):
                source_item = group_items[offset]
                seg_start = float(source_item.get("start", start) or start)
                seg_end = float(source_item.get("end", seg_start) or seg_start)
            else:
                seg_start = start + step * offset
                seg_end = end if offset == len(calibrated) - 1 else min(start + step * (offset + 1), end)
            replacement.append(
                {
                    "start": round(seg_start, 3),
                    "end": round(max(seg_end, seg_start + 0.05), 3),
                    "text": item["text"],
                    "speaker": stable_speaker,
                    "source": "asr_ai_audio",
                    "text_source": "ai_audio_calibration",
                    "verbatim_allowed": True,
                    "asr_ai_calibration": {
                        "status": "confirmed",
                        "confidence": item.get("confidence") or "medium",
                        "raw_asr_text": raw_text,
                    },
                }
            )
        updated = []
        inserted = False
        for item in original_segments:
            if matches_group(item):
                if not inserted:
                    updated.extend(replacement)
                    inserted = True
                continue
            updated.append(dict(item))
        updated.sort(key=lambda row: (float(row.get("start", 0.0) or 0.0), float(row.get("end", 0.0) or 0.0)))
        return updated, {"confirmed": len(replacement), "unverified": 0}

    def align_video_copywriting_audio_calibration_timing(self, calibrated, group_items):
        if not calibrated or not group_items:
            return []
        raw_texts = [_clean_text(item.get("text", "")) for item in group_items]
        assignments = []
        last_index = 0
        total_outputs = max(len(calibrated) - 1, 1)
        total_inputs = max(len(group_items) - 1, 1)
        for output_index, item in enumerate(calibrated):
            text = _clean_text(item.get("text") if isinstance(item, dict) else item)
            expected_index = round(output_index * total_inputs / total_outputs)
            best_index = None
            best_score = -1.0
            for source_index in range(last_index, len(raw_texts)):
                similarity = _alignment_similarity(text, raw_texts[source_index])
                order_penalty = abs(source_index - expected_index) * 0.03
                score = similarity - order_penalty
                if score > best_score:
                    best_score = score
                    best_index = source_index
            if best_index is None or best_score < 0.12:
                best_index = min(max(expected_index, last_index), len(group_items) - 1)
            best_index = max(best_index, last_index)
            assignments.append(best_index)
            last_index = best_index
        return assignments

    def calibrate_video_copywriting_audio_segments_with_ai(self, video_path, audio_segments, task_id, selected_model=""):
        if not self.is_video_copywriting_audio_ai_calibration_enabled():
            return list(audio_segments or []), {"enabled": False, "status": "disabled"}
        if not audio_segments:
            return [], {"enabled": False, "status": "empty_asr"}
        route = self.resolve_video_copywriting_audio_calibration_route(selected_model)
        model = str(route.get("model") or "").strip()
        if not model:
            raise RuntimeError("音频大模型校准 API 未就绪：没有可用音频模型。")
        all_groups = self.build_video_copywriting_audio_calibration_groups(audio_segments)
        if not all_groups:
            return list(audio_segments or []), {"enabled": False, "status": "no_groups"}
        max_groups = self.get_video_copywriting_audio_calibration_max_groups(all_groups, duration=duration if "duration" in locals() else None)
        groups = self.select_video_copywriting_audio_calibration_groups(all_groups, max_groups)
        skipped_groups = max(0, len(all_groups) - len(groups))
        provider_label = str(route.get("provider_label") or route.get("provider_key") or "").strip()
        self.append_video_copywriting_backend_progress(
            "音频对白校准",
            0.392,
            f"启动音频大模型对白校准 | 校准 {len(groups)}/{len(all_groups)} | {provider_label} | model={model}",
            task_id=task_id,
            force=True,
            task_key="ai-audio-calibration",
        )
        updated_segments = [dict(item) for item in audio_segments or [] if isinstance(item, dict)]
        stats = {
            "enabled": True,
            "provider_key": route.get("provider_key"),
            "provider_label": provider_label,
            "model": model,
            "groups": len(groups),
            "source_groups": len(all_groups),
            "skipped_groups": skipped_groups,
            "confirmed_lines": 0,
            "unverified_lines": 0,
            "failed_groups": 0,
            "failed_attempts": 0,
            "recovered_failed_attempts": 0,
            "failed_group_indices": [],
            "failed_group_errors": [],
            "cached_groups": 0,
            "retry_rounds": 0,
        }
        total = len(groups)
        base_workers = min(self.get_video_copywriting_audio_calibration_workers(), max(total, 1))
        cache_model_key = self.build_video_copywriting_audio_calibration_cache_model_key(route)
        audio_master_path = None
        if self.should_use_video_copywriting_audio_calibration_master(groups):
            needs_audio_slice = any(
                not (
                    (cached := self.load_video_copywriting_audio_calibration_cache(video_path, cache_model_key, group))
                    and (cached.get("result") or {}).get("ok")
                )
                for group in groups
            )
            if needs_audio_slice:
                try:
                    audio_master_path = self.prepare_video_copywriting_audio_calibration_master(
                        video_path,
                        groups,
                        task_id,
                    )
                except Exception as error:
                    self.append_backend_log(
                        f"音频校准母带未启用，继续使用逐段 ffmpeg 直切：{redact_ai_secret(str(error))[:180]}",
                        level="WARN",
                    )
        results = {}
        result_lock = threading.Lock()
        completed_success = 0

        def process_group(index, group, attempt=1):
            try:
                cached = None
                if attempt <= 1:
                    cached = self.load_video_copywriting_audio_calibration_cache(video_path, cache_model_key, group)
                if cached and (cached.get("result") or {}).get("ok"):
                    result = cached.get("result") or {}
                    return index, result, True, ""
                wav_path = self.extract_video_copywriting_audio_calibration_slice(
                    video_path,
                    group,
                    task_id,
                    master_path=audio_master_path,
                )
                try:
                    result = self.call_video_copywriting_audio_calibration_ai(wav_path, group, route)
                finally:
                    try:
                        Path(wav_path).unlink(missing_ok=True)
                    except OSError:
                        pass
                if result.get("ok"):
                    self.save_video_copywriting_audio_calibration_cache(
                        video_path,
                        cache_model_key,
                        group,
                        {"result": result},
                    )
                else:
                    error_text = result.get("error") or result.get("raw_response") or "audio_model_empty_result"
                    return index, result, False, str(error_text)
                return index, result, False, ""
            except Exception as error:
                return index, {"ok": False, "segments": [], "error": redact_ai_secret(str(error))[:240]}, False, str(error)

        def run_calibration_attempt(pending_items, attempt, workers):
            nonlocal completed_success
            failed_items = []
            completed_attempt = 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                future_map = {
                    executor.submit(process_group, index, group, attempt): (index, group)
                    for index, group in pending_items
                }
                pending_futures = dict(future_map)
                last_wait_log_at = 0.0
                while pending_futures:
                    done_futures, _pending = concurrent.futures.wait(
                        tuple(pending_futures.keys()),
                        timeout=5.0,
                        return_when=concurrent.futures.FIRST_COMPLETED,
                    )
                    if not done_futures:
                        now = time.monotonic()
                        if now - last_wait_log_at >= 30:
                            last_wait_log_at = now
                            self.append_video_copywriting_backend_progress(
                                "音频对白校准",
                                0.392 + 0.014 * (completed_success / max(total, 1)),
                                (
                                    f"音频大模型校准等待中 成功 {completed_success}/{total} | "
                                    f"第 {attempt} 轮 {completed_attempt}/{len(pending_items)} | workers={workers} | "
                                    f"缓存 {stats['cached_groups']} | 失败尝试 {stats['failed_attempts']}"
                                ),
                                task_id=task_id,
                                force=True,
                                task_key="ai-audio-calibration-wait",
                            )
                        continue
                    for future in done_futures:
                        index, group = pending_futures.pop(future)
                        future_map.pop(future, None)
                        if task_id != getattr(self, "video_copywriting_task_id", task_id):
                            return failed_items, True
                        try:
                            result_index, result, cached, error_text = future.result()
                        except Exception as error:
                            result_index, result, cached, error_text = index, {"ok": False, "segments": []}, False, str(error)
                        completed_attempt += 1
                        if cached:
                            stats["cached_groups"] += 1
                        if result and result.get("ok"):
                            with result_lock:
                                if result_index not in results:
                                    completed_success += 1
                                results[result_index] = result
                        else:
                            clean_error = redact_ai_secret(str(error_text or (result or {}).get("error") or "audio_model_empty_result"))[:240]
                            stats["failed_attempts"] += 1
                            failed_items.append((result_index, group, clean_error))
                            if stats["failed_attempts"] <= 8:
                                self.append_backend_log(
                                    f"音频大模型对白校准第 {attempt} 轮失败 {result_index}/{total}：{clean_error}",
                                    level="WARN",
                                )
                        if (
                            completed_success == total
                            or completed_attempt == 1
                            or completed_attempt % max(workers * 2, 4) == 0
                            or completed_attempt == len(pending_items)
                        ):
                            progress = 0.392 + 0.014 * (completed_success / max(total, 1))
                            self.append_video_copywriting_backend_progress(
                                "音频对白校准",
                                progress,
                                (
                                    f"音频大模型校准第 {attempt} 轮 {completed_attempt}/{len(pending_items)} | "
                                    f"累计成功 {completed_success}/{total} | workers={workers} | "
                                    f"缓存 {stats['cached_groups']} | 失败尝试 {stats['failed_attempts']}"
                                ),
                                task_id=task_id,
                                force=completed_success == total,
                                task_key="ai-audio-calibration-progress",
                            )
            return failed_items, False

        retry_rounds = _env_int("SHUYING_ASR_AI_CALIBRATION_RETRY_ROUNDS", 6, 1, 10)
        pending_items = [(index, group) for index, group in enumerate(groups, 1)]
        permanent_failures = []
        for attempt in range(1, retry_rounds + 1):
            if not pending_items:
                break
            if attempt == 1:
                workers = min(base_workers, max(len(pending_items), 1))
            else:
                workers = 1
            stats["retry_rounds"] = attempt
            failed_items, cancelled = run_calibration_attempt(pending_items, attempt, workers)
            if cancelled:
                return updated_segments, {**stats, "status": "cancelled"}
            if not failed_items:
                pending_items = []
                permanent_failures = []
                break
            if attempt >= retry_rounds:
                permanent_failures = failed_items
                break
            pending_items = [(index, group) for index, group, _error in failed_items]
            retry_delay = min(45.0, 5.0 * attempt)
            self.append_video_copywriting_backend_progress(
                "音频对白校准",
                0.392 + 0.014 * (completed_success / max(total, 1)),
                f"音频校准失败片段补跑 第 {attempt + 1}/{retry_rounds} 轮 | 待补跑 {len(pending_items)} | 已成功 {completed_success}/{total}",
                task_id=task_id,
                force=True,
                task_key="ai-audio-calibration-retry",
            )
            time.sleep(retry_delay)

        if permanent_failures:
            stats["failed_groups"] = len(permanent_failures)
            stats["failed_group_indices"] = [int(index) for index, _group, _error in permanent_failures]
            stats["failed_group_errors"] = [
                {"group": int(index), "error": str(error)[:240]}
                for index, _group, error in permanent_failures[:20]
            ]
            examples = "；".join(
                f"{index}/{total}: {error}" for index, _group, error in permanent_failures[:5]
            )
            raise RuntimeError(
                f"音频大模型对白校准仍有 {len(permanent_failures)}/{total} 段未成功，"
                f"已重试 {stats['retry_rounds']} 轮，识别未完成。失败示例：{examples}"
            )

        if stats["failed_attempts"] > 0:
            stats["recovered_failed_attempts"] = int(stats["failed_attempts"])
            self.append_backend_log(
                f"音频大模型对白校准已重试恢复：曾失败 {stats['failed_attempts']} 次，最终 {total}/{total} 批全部成功。",
                level="INFO",
            )

        for index, group in enumerate(groups, 1):
            result = results.get(index) or {"ok": False, "segments": []}
            updated_segments, applied = self.apply_video_copywriting_audio_calibration_result(
                updated_segments,
                group,
                result,
            )
            stats["confirmed_lines"] += int(applied.get("confirmed", 0) or 0)
            stats["unverified_lines"] += int(applied.get("unverified", 0) or 0)
        self.append_video_copywriting_backend_progress(
            "音频对白校准",
            0.410,
            f"音频大模型校准汇总 {total}/{total} | 确认 {stats['confirmed_lines']} | 未确认 {stats['unverified_lines']}",
            task_id=task_id,
            force=True,
            task_key="ai-audio-calibration-merge",
        )
        if total > 0 and stats["failed_groups"] >= total and stats["confirmed_lines"] <= 0:
            self.append_backend_log(
                f"音频大模型校准全部失败：{stats['failed_groups']}/{total}，识别不能标记为完整完成。",
                level="WARN",
            )
        status = (
            f"音频大模型校准完成，校准 {total}/{len(all_groups)}，确认 {stats['confirmed_lines']} 行，"
            f"未确认 {stats['unverified_lines']} 行，失败片段 {stats['failed_groups']}"
        )
        stats["status"] = status
        return updated_segments, stats
