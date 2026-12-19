# -*- coding: utf-8 -*-
"""Audio-first subtitle transcription with OCR evidence and optional roles."""

from __future__ import annotations

import base64
import concurrent.futures
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import unicodedata
from pathlib import Path

from .subtitle_audio_fusion_core import (
    SUBTITLE_AUDIO_FUSION_VERSION,
    apply_subtitle_audio_fusion_results,
    build_subtitle_audio_fusion_cache_key,
    build_subtitle_audio_groups,
    build_subtitle_audio_slots,
    normalize_subtitle_audio_fusion_result,
    split_subtitle_audio_group,
)


BASE_DIR = Path(".")
AI_SETTINGS_PATH = None
_deps = {}


def configure_subtitle_dialogue_audio_fusion_dependencies(**deps):
    global BASE_DIR, AI_SETTINGS_PATH
    _deps.update(deps)
    BASE_DIR = Path(deps.get("BASE_DIR", BASE_DIR))
    AI_SETTINGS_PATH = deps.get("AI_SETTINGS_PATH", AI_SETTINGS_PATH)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"subtitle audio fusion dependency not configured: {name}")
    return value


def AIManager(*args, **kwargs):
    return _dep("AIManager")(*args, **kwargs)


def get_ffmpeg_path(*args, **kwargs):
    return _dep("get_ffmpeg_path")(*args, **kwargs)


def get_ffmpeg_worker_threads(*args, **kwargs):
    return _dep("get_ffmpeg_worker_threads")(*args, **kwargs)


def redact_ai_secret(*args, **kwargs):
    return _dep("redact_ai_secret")(*args, **kwargs)


def _env_bool(name, default=True):
    value = str(os.environ.get(name, "") or "").strip().lower()
    if not value:
        return bool(default)
    if value in {"0", "false", "off", "no", "disabled"}:
        return False
    if value in {"1", "true", "on", "yes", "enabled"}:
        return True
    return bool(default)


def _env_int(name, default, minimum, maximum):
    try:
        value = int(float(os.environ.get(name, "") or default))
    except (TypeError, ValueError):
        value = int(default)
    return max(int(minimum), min(int(maximum), value))


def _env_float(name, default, minimum, maximum):
    try:
        value = float(os.environ.get(name, "") or default)
    except (TypeError, ValueError):
        value = float(default)
    return max(float(minimum), min(float(maximum), value))


def _clock(seconds):
    seconds = max(float(seconds or 0.0), 0.0)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    remainder = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{remainder:06.3f}"


class SubtitleDialogueAudioFusionMixin:
    def get_subtitle_audio_fusion_model(self):
        selected_model = ""
        try:
            selected_model = self.dialogue_model_var.get().strip()
        except Exception:
            selected_model = ""
        try:
            route = self.resolve_subtitle_audio_fusion_route(selected_model)
            model = str((route or {}).get("model") or "").strip()
            if model:
                return model
        except Exception as error:
            try:
                self.append_backend_log(
                    f"字幕原声定稿路由未就绪，将检查普通 AI 路由：{redact_ai_secret(str(error))[:180]}",
                    level="WARN",
                )
            except Exception:
                pass
        try:
            self.ai_api_settings = self.ai_api.load()
            provider = self.get_active_ai_provider_settings()
            if not provider.get("api_key"):
                return ""
            if provider.get("api_type") != "litellm" and not provider.get("base_url"):
                return ""
            return self.resolve_ai_runtime_model(selected_model, provider)
        except Exception:
            return ""

    def is_subtitle_audio_fusion_enabled(self):
        return _env_bool("SHUYING_SUBTITLE_AUDIO_FUSION", True)

    def get_subtitle_audio_fusion_workers(self):
        return _env_int("SHUYING_SUBTITLE_AUDIO_FUSION_WORKERS", 3, 1, 4)

    def get_subtitle_audio_fusion_group_seconds(self):
        return _env_float("SHUYING_SUBTITLE_AUDIO_FUSION_SECONDS", 120.0, 20.0, 180.0)

    def get_subtitle_audio_fusion_group_slots(self):
        return _env_int("SHUYING_SUBTITLE_AUDIO_FUSION_SLOTS", 72, 8, 120)

    def get_subtitle_audio_fusion_cache_dir(self):
        cache_dir = BASE_DIR / "cache" / "subtitle_audio_fusion"
        cache_dir.mkdir(parents=True, exist_ok=True)
        return cache_dir

    def resolve_subtitle_audio_fusion_route(self, selected_model):
        selected_model = str(selected_model or "").strip()
        dedicated_resolver = getattr(self, "resolve_video_copywriting_audio_calibration_route", None)
        if callable(dedicated_resolver):
            try:
                route = dedicated_resolver(selected_model)
            except Exception:
                route = None
            if isinstance(route, dict) and str(route.get("model") or "").strip():
                return route
        try:
            provider_key, provider = self.ai_api.get_provider()
        except Exception as error:
            raise RuntimeError(f"无法读取当前 AI 音频路由：{error}") from error
        provider = provider if isinstance(provider, dict) else {}
        model = selected_model or str(provider.get("model") or "").strip()
        if not model:
            raise RuntimeError("当前没有可用于原声定稿的模型")
        if not str(provider.get("api_key") or "").strip():
            raise RuntimeError("当前 AI 路由没有 API 令牌")
        if provider.get("api_type") != "litellm" and not str(provider.get("base_url") or "").strip():
            raise RuntimeError("当前 AI 路由没有接口地址")
        return {
            "provider_key": provider_key,
            "provider_label": str(provider.get("label") or provider.get("name") or provider_key),
            "model": model,
        }

    def load_subtitle_audio_fusion_cache(self, video_path, route, group):
        cache_key = build_subtitle_audio_fusion_cache_key(video_path, route, group)
        path = self.get_subtitle_audio_fusion_cache_dir() / f"{cache_key}.json"
        try:
            if not path.exists() or time.time() - path.stat().st_mtime > 24 * 60 * 60:
                return None
            payload = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError, TypeError):
            return None
        if payload.get("version") != SUBTITLE_AUDIO_FUSION_VERSION:
            return None
        expected_ids = {str(slot.get("slot_id")) for slot in group.get("slots") or []}
        results = payload.get("results") if isinstance(payload.get("results"), dict) else {}
        if not expected_ids or set(results) != expected_ids:
            return None
        return results

    def save_subtitle_audio_fusion_cache(self, video_path, route, group, results):
        cache_key = build_subtitle_audio_fusion_cache_key(video_path, route, group)
        path = self.get_subtitle_audio_fusion_cache_dir() / f"{cache_key}.json"
        payload = {
            "version": SUBTITLE_AUDIO_FUSION_VERSION,
            "saved_at": time.time(),
            "clip_id": group.get("clip_id"),
            "results": results,
        }
        try:
            path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        except OSError:
            pass

    def extract_subtitle_audio_fusion_slice(self, video_path, group):
        ffmpeg = get_ffmpeg_path()
        if not ffmpeg:
            raise RuntimeError("未找到 ffmpeg，无法切出原声音频")
        start = max(float(group.get("start", 0.0) or 0.0), 0.0)
        end = max(float(group.get("end", start) or start), start + 0.6)
        temp_dir = Path(tempfile.gettempdir()) / "cineflow_subtitle_audio_fusion"
        temp_dir.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(group.get("clip_id") or "clip"))
        wav_path = temp_dir / f"{safe_id}_{threading.get_ident()}_{time.time_ns()}.wav"
        command = [
            str(ffmpeg),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{end - start:.3f}",
            "-i",
            str(video_path),
            "-vn",
            "-threads",
            str(get_ffmpeg_worker_threads()),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(wav_path),
        ]
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        result = self.run_subtitle_aux_process(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            timeout=max(120, min(900, int((end - start) * 3 + 90))),
        )
        if result.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size <= 0:
            detail = str(result.stderr or result.stdout or "").strip()[:240]
            raise RuntimeError(f"原声音频切片失败{f'：{detail}' if detail else ''}")
        return wav_path

    def build_subtitle_audio_fusion_messages(self, wav_path, group, role_context=None, mark_dialogue=False):
        slot_lines = []
        for slot in group.get("slots") or []:
            slot_lines.append(
                f"{slot.get('slot_id')} | [{_clock(slot.get('start'))} -> {_clock(slot.get('end'))}] | OCR={slot.get('original_text', '')}"
            )
        roles = []
        for role in (role_context or {}).get("roles", [])[:24]:
            clean = self.strip_dialogue_marker_word(role)
            if clean and not self.is_unknown_dialogue_role(clean) and clean not in roles:
                roles.append(clean)
        role_instruction = ""
        output_fields = '{"id":"s00001_01","text":"逐字原话","confidence":"high|medium|low"}'
        if mark_dialogue:
            role_instruction = (
                "\n同时判断每条是人物原声对白、解说旁白还是其他声音。"
                "人物对白填写 kind=dialogue 和 speaker；解说旁白填写 kind=narration 且 speaker 为空。"
                "speaker 优先从角色候选中选择，不确定就留空，禁止编造角色名。"
            )
            output_fields = (
                '{"id":"s00001_01","text":"逐字原话","confidence":"high|medium|low",'
                '"kind":"dialogue|narration|other","speaker":"角色名或空字符串"}'
            )
        prompt = f"""你是影视原声逐字转写与硬字幕 OCR 校准器。

片段ID：{group.get('clip_id')}
原片绝对时间：{_clock(group.get('start'))} -> {_clock(group.get('end'))}

任务规则：
1. 必须直接听随附的原声音频，以实际说出的原话为主；OCR 文字用于核对同音字、人名、地名、数字和断句。
2. 只做逐字转写和明显 OCR 校准，禁止润色、改写、概括、扩写、翻译或补剧情。
3. 每个字幕ID必须返回且只能返回一次，不得合并、拆分、删除或新增字幕ID。
4. 音频清楚时按音频修正 OCR；音频不清楚但 OCR 可读时保留 OCR；两者都无法确定时保留 OCR 并把 confidence 设为 low。
5. 输出文字不得包含字幕ID、时间码、解释、Markdown 或额外前后缀。{role_instruction}

角色候选：
{chr(10).join('- ' + role for role in roles) if roles else '无可靠候选；不确定角色时 speaker 留空。'}

字幕时间槽：
{chr(10).join(slot_lines)}

只输出 JSON，不要代码块：
{{"clip_id":"{group.get('clip_id')}","segments":[{output_fields}]}}
"""
        encoded = base64.b64encode(Path(wav_path).read_bytes()).decode("ascii")
        return [
            {
                "role": "system",
                "content": "你只负责听影视原声并逐字校准字幕。禁止改写和剧情创作，只输出指定 JSON。",
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "input_audio", "input_audio": {"data": encoded, "format": "wav"}},
                ],
            },
        ]

    def call_subtitle_audio_fusion_ai(self, wav_path, group, route, role_context=None, mark_dialogue=False):
        source_chars = sum(len(str(slot.get("original_text") or "")) for slot in group.get("slots") or [])
        response = AIManager(self.ai_api).chat(
            self.build_subtitle_audio_fusion_messages(
                wav_path,
                group,
                role_context=role_context,
                mark_dialogue=mark_dialogue,
            ),
            provider_key=route.get("provider_key"),
            model=route.get("model"),
            temperature=0.0,
            max_tokens=max(1200, min(6000, source_chars * 3 + 1200)),
            request_timeout=_env_int("SHUYING_SUBTITLE_AUDIO_FUSION_TIMEOUT", 180, 60, 600),
            retries=1,
            retry_delays=(2.0,),
            task_kind="subtitle_audio_fusion",
        )
        raw = self.ai_api.extract_text(response)
        return normalize_subtitle_audio_fusion_result(raw, group)

    def is_subtitle_audio_fusion_split_error(self, error):
        text = str(error or "").lower()
        signals = (
            "413",
            "payload too large",
            "request too large",
            "entity too large",
            "body too large",
            "content length",
            "request size",
            "漏回字幕id",
        )
        return any(signal in text for signal in signals)

    def process_subtitle_audio_fusion_group(
        self,
        video_path,
        route,
        group,
        *,
        role_context=None,
        mark_dialogue=False,
        depth=0,
    ):
        cached = self.load_subtitle_audio_fusion_cache(video_path, route, group)
        if cached:
            return {"results": cached, "cache_hits": 1, "splits": 0, "errors": []}
        wav_path = None
        try:
            wav_path = self.extract_subtitle_audio_fusion_slice(video_path, group)
            parsed = self.call_subtitle_audio_fusion_ai(
                wav_path,
                group,
                route,
                role_context=role_context,
                mark_dialogue=mark_dialogue,
            )
            if not parsed.get("complete"):
                missing = ",".join(parsed.get("missing_ids") or [])[:180]
                raise RuntimeError(f"大模型漏回字幕ID：{missing or 'unknown'}")
            results = parsed.get("results") or {}
            self.save_subtitle_audio_fusion_cache(video_path, route, group, results)
            return {"results": results, "cache_hits": 0, "splits": 0, "errors": []}
        except Exception as error:
            if depth < 3 and len(group.get("slots") or []) > 1 and self.is_subtitle_audio_fusion_split_error(error):
                combined = {"results": {}, "cache_hits": 0, "splits": 1, "errors": []}
                for part in split_subtitle_audio_group(group):
                    child = self.process_subtitle_audio_fusion_group(
                        video_path,
                        route,
                        part,
                        role_context=role_context,
                        mark_dialogue=mark_dialogue,
                        depth=depth + 1,
                    )
                    combined["results"].update(child.get("results") or {})
                    combined["cache_hits"] += int(child.get("cache_hits", 0) or 0)
                    combined["splits"] += int(child.get("splits", 0) or 0)
                    combined["errors"].extend(child.get("errors") or [])
                return combined
            return {
                "results": {},
                "cache_hits": 0,
                "splits": 0,
                "errors": [redact_ai_secret(str(error))[:300]],
            }
        finally:
            if wav_path:
                try:
                    Path(wav_path).unlink(missing_ok=True)
                except OSError:
                    pass

    def normalize_subtitle_audio_fusion_speaker(self, speaker):
        speaker = self.strip_dialogue_marker_word(str(speaker or ""))
        speaker = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9·・]", "", speaker)
        if not speaker or len(speaker) > 16 or self.is_unknown_dialogue_role(speaker):
            return ""
        return speaker

    def clean_subtitle_audio_fusion_text(self, text):
        text = unicodedata.normalize("NFKC", str(text or ""))
        text = text.replace("\x00", "").replace("\ufeff", "").replace("\ufffd", "")
        text = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2060]", "", text)
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        return re.sub(r"\s+", " ", text).strip()

    def build_subtitle_audio_fusion_output_text(self, slots, result_map, mark_dialogue=False):
        plain_lines = []
        marked_lines = []
        for slot in slots or []:
            original = self.clean_subtitle_audio_fusion_text(slot.get("original_text"))
            result = result_map.get(slot.get("slot_id")) or {}
            text = self.clean_subtitle_audio_fusion_text(result.get("text")) or original
            plain_lines.append(text)
            marked = text
            if mark_dialogue and result.get("kind") == "dialogue":
                speaker = self.normalize_subtitle_audio_fusion_speaker(result.get("speaker"))
                if speaker:
                    marked = f"[{speaker}]{text}"
            marked_lines.append(marked)
        return "\n".join(plain_lines), "\n".join(marked_lines)

    def fuse_subtitle_segments_with_audio(
        self,
        video_path,
        segments,
        selected_model,
        *,
        mark_dialogue=False,
        generation=None,
    ):
        slots = build_subtitle_audio_slots(segments)
        if not slots:
            return "", list(segments or []), "", {"groups": 0, "failed_groups": 0}
        groups = build_subtitle_audio_groups(
            slots,
            max_seconds=self.get_subtitle_audio_fusion_group_seconds(),
            max_slots=self.get_subtitle_audio_fusion_group_slots(),
            max_gap_seconds=self.get_subtitle_audio_fusion_group_seconds(),
        )
        if not groups:
            return "", list(segments or []), "", {"groups": 0, "failed_groups": 0}
        route = self.resolve_subtitle_audio_fusion_route(selected_model)
        role_context = None
        if mark_dialogue:
            source_lines = [slot.get("original_text", "") for slot in slots]
            role_context = self.build_subtitle_dialogue_role_context_for_lines(
                selected_model,
                source_lines,
                source_path=video_path,
            )
        total = len(groups)
        workers = min(self.get_subtitle_audio_fusion_workers(), total)
        provider_label = route.get("provider_label") or route.get("provider_key") or "AI"
        self.append_backend_log(
            f"字幕原声定稿启动：{total} 个音频块，workers={workers}，{provider_label}，model={route.get('model')}"
        )
        self.schedule_subtitle_status_from_worker(
            f"大模型正在听原声定稿 0/{total}",
            0.80,
            display_text="0%",
        )
        result_map = {}
        errors = []
        cache_hits = 0
        split_count = 0
        completed = 0
        lock = threading.Lock()

        def process(index, group):
            if self.is_subtitle_task_cancelled(generation):
                return index, {"results": {}, "cache_hits": 0, "splits": 0, "errors": ["cancelled"]}
            result = self.process_subtitle_audio_fusion_group(
                video_path,
                route,
                group,
                role_context=role_context,
                mark_dialogue=mark_dialogue,
            )
            return index, result

        def merge_completed_result(result):
            nonlocal cache_hits, split_count, completed
            with lock:
                result_map.update(result.get("results") or {})
                cache_hits += int(result.get("cache_hits", 0) or 0)
                split_count += int(result.get("splits", 0) or 0)
                errors.extend(result.get("errors") or [])
                completed += 1
                ratio = completed / max(total, 1)
            self.schedule_subtitle_status_from_worker(
                f"大模型正在听原声定稿 {completed}/{total}",
                0.80 + 0.09 * ratio,
                display_text=f"{min(99, int(ratio * 100))}%",
            )

        _first_index, first_result = process(1, groups[0])
        merge_completed_result(first_result)
        if not first_result.get("results") and first_result.get("errors"):
            detail = str((first_result.get("errors") or ["当前模型未返回字幕结果"])[0])
            raise RuntimeError(f"当前接口的音频识别能力检测未通过：{detail}")

        remaining_groups = list(enumerate(groups[1:], 2))
        if remaining_groups:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(workers, len(remaining_groups))) as executor:
                futures = {executor.submit(process, index, group): index for index, group in remaining_groups}
                for future in concurrent.futures.as_completed(futures):
                    if self.is_subtitle_task_cancelled(generation):
                        for pending in futures:
                            pending.cancel()
                        break
                    try:
                        _index, result = future.result()
                    except Exception as error:
                        result = {"results": {}, "cache_hits": 0, "splits": 0, "errors": [str(error)]}
                    merge_completed_result(result)

        if self.is_subtitle_task_cancelled(generation):
            raise RuntimeError("用户已终止字幕任务")
        updated_segments = apply_subtitle_audio_fusion_results(segments, slots, result_map)
        plain_text, marked_text = self.build_subtitle_audio_fusion_output_text(
            slots,
            result_map,
            mark_dialogue=mark_dialogue,
        )
        failed_slot_count = sum(1 for slot in slots if slot.get("slot_id") not in result_map)
        failed_groups = len(errors)
        stats = {
            "groups": total,
            "slots": len(slots),
            "confirmed_slots": len(slots) - failed_slot_count,
            "failed_slots": failed_slot_count,
            "failed_groups": failed_groups,
            "cache_hits": cache_hits,
            "split_groups": split_count,
            "provider": provider_label,
            "model": route.get("model"),
            "errors": errors[:12],
        }
        level = "WARN" if errors else "INFO"
        self.append_backend_log(
            (
                f"字幕原声定稿完成：音频块 {total}/{total}，字幕 {stats['confirmed_slots']}/{len(slots)}，"
                f"缓存 {cache_hits}，自适应拆分 {split_count}，失败字幕 {failed_slot_count}"
            ),
            level=level,
        )
        return plain_text, updated_segments, marked_text, stats


__all__ = [
    "SubtitleDialogueAudioFusionMixin",
    "configure_subtitle_dialogue_audio_fusion_dependencies",
]
