# -*- coding: utf-8 -*-
"""Bridge the new web UI to the copied legacy video-copywriting backend.

The important rule for this file is: keep the old recognition and generation
pipeline as the source of truth.  This module only adapts it to job JSON that
the browser shell can poll.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import traceback
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from tkinter import messagebox  # noqa: E402

from shuying_app.app.workbench_class import MovieScriptWorkbench  # noqa: E402
from shuying_app.services.ai_runtime_api import AggregateAIAPI  # noqa: E402
from shuying_app.services.ai_runtime_presets import AI_PROVIDER_PRESETS  # noqa: E402
from shuying_app.services.ai_runtime_settings import (  # noqa: E402
    default_ai_api_settings,
    normalize_ai_api_settings,
)


AUTO_VISION_MODEL = "自动选择最快视觉模型"
AUTO_CHAT_MODEL = "自动选择模型"
MAX_LOGS = 360
MAX_MESSAGES = 80
_JOB_LOCKS: dict[str, threading.RLock] = {}
_JOB_LOCKS_GUARD = threading.Lock()


def now_text() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _job_lock(path: Path) -> threading.RLock:
    key = os.path.normcase(str(path.resolve()))
    with _JOB_LOCKS_GUARD:
        return _JOB_LOCKS.setdefault(key, threading.RLock())


@contextmanager
def locked_job(path: Path):
    with _job_lock(path):
        yield


def read_json(path: Path) -> dict:
    with locked_job(path):
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            return {}


def write_json(path: Path, payload: dict) -> None:
    with locked_job(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(
            f"{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp"
        )
        try:
            temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            for attempt in range(8):
                try:
                    os.replace(temp, path)
                    break
                except PermissionError:
                    if attempt == 7:
                        raise
                    time.sleep(0.025 * (attempt + 1))
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def update_job(path: Path, **updates) -> dict:
    with locked_job(path):
        payload = read_json(path)
        payload.update(updates)
        payload["updatedAt"] = datetime.now().isoformat(timespec="seconds")
        write_json(path, payload)
        return payload


def append_log(path: Path, message: str, level: str = "INFO") -> None:
    with locked_job(path):
        payload = read_json(path)
        logs = list(payload.get("logs") or [])
        logs.append(
            {
                "time": now_text(),
                "level": str(level or "INFO").upper(),
                "message": str(message or "").strip(),
            }
        )
        payload["logs"] = logs[-MAX_LOGS:]
        payload["updatedAt"] = datetime.now().isoformat(timespec="seconds")
        write_json(path, payload)


def append_message(path: Path, role: str, content: str, **extra) -> None:
    text = str(content or "").strip()
    if not text:
        return
    with locked_job(path):
        payload = read_json(path)
        messages = list(payload.get("messages") or [])
        item = {
            "role": role,
            "content": text,
            "time": now_text(),
        }
        item.update({key: value for key, value in extra.items() if value is not None})
        messages.append(item)
        payload["messages"] = messages[-MAX_MESSAGES:]
        payload["updatedAt"] = datetime.now().isoformat(timespec="seconds")
        write_json(path, payload)


def patch_messageboxes(job_path: Path) -> None:
    def log_box(kind: str, title: str = "", message: str = "", *_, **__) -> str:
        title = str(title or kind)
        message = str(message or "").strip()
        append_log(job_path, f"{title}：{message}" if message else title, "WARN")
        return "ok"

    messagebox.showinfo = lambda title="", message="", *a, **k: log_box("提示", title, message, *a, **k)
    messagebox.showwarning = lambda title="", message="", *a, **k: log_box("警告", title, message, *a, **k)
    messagebox.showerror = lambda title="", message="", *a, **k: log_box("错误", title, message, *a, **k)


def normalize_provider_key(label: str) -> str:
    return "aggregator"


def apply_frontend_ai_settings(job: dict, job_path: Path) -> None:
    settings = job.get("apiSettings") or {}
    base_url = str(settings.get("apiBaseUrl") or "").strip().rstrip("/")
    token = os.environ.get("SHUYING_LAB_KEY", "").strip()
    if not token or not base_url or base_url != os.environ.get("SHUYING_LAB_BASE"):
        raise ValueError("请先在当前会话中保存模型服务设置。")
    model = str(settings.get("recognitionModel") or "").strip()
    if not model:
        raise ValueError("请设置模型名称。")
    provider_key = "aggregator"
    merged = default_ai_api_settings()
    provider = dict(AI_PROVIDER_PRESETS[provider_key])
    provider["models_verified"] = True
    if base_url:
        provider["base_url"] = base_url
    if model and model != "auto":
        provider["model"] = model
        options = list(provider.get("model_options") or [])
        if model not in options:
            options.insert(0, model)
        provider["model_options"] = options
    provider["api_key"] = token
    merged.setdefault("providers", {})[provider_key] = provider
    merged["active_provider"] = provider_key
    from shuying_app.services.ai_gateway_config import set_session_settings
    set_session_settings(merged)
    append_log(job_path, "已读取本次任务的自定义服务设置。", "INFO")


def get_ai_preflight_error(requested_model: str = "", api=None) -> str:
    runtime_api = api or AggregateAIAPI()
    _provider_key, provider = runtime_api.get_provider()
    provider = provider if isinstance(provider, dict) else {}
    if not str(provider.get("api_key") or "").strip():
        return "请先在 AI 设置中填写 API 令牌。"
    api_type = str(provider.get("api_type") or "openai-compatible").strip()
    if api_type == "openai-compatible" and not str(provider.get("base_url") or "").strip():
        return "请先在 AI 设置中填写聚合接口 URL。"
    model = str(requested_model or "").strip()
    if model.lower() == "auto" or model == AUTO_VISION_MODEL:
        model = ""
    if not runtime_api.resolve_request_model(provider, model):
        return "当前平台没有可用模型，请先在 AI 设置中识别模型或测试连接。"
    return ""


def fail_ai_preflight(job_path: Path, requested_model: str = "") -> bool:
    try:
        message = get_ai_preflight_error(requested_model)
    except Exception as error:
        message = f"AI 配置读取失败：{error}"
    if not message:
        return False
    update_job(
        job_path,
        status="error",
        progress=0,
        stage="AI 配置未完成",
        detail=message,
    )
    append_log(job_path, f"AI 配置预检未通过：{message}", "ERROR")
    return True


def patch_headless_app(app: MovieScriptWorkbench, job_path: Path) -> None:
    try:
        app.withdraw()
    except Exception:
        pass

    original_append_backend_log = getattr(app, "append_backend_log", None)

    def append_backend_log(message, level="INFO"):
        if callable(original_append_backend_log):
            try:
                original_append_backend_log(message, level=level)
            except Exception:
                pass
        append_log(job_path, str(message or ""), level)

    app.append_backend_log = append_backend_log

    original_progress = getattr(app, "append_video_copywriting_backend_progress", None)

    def append_progress(stage, ratio=0.0, detail="", *args, **kwargs):
        if callable(original_progress):
            try:
                original_progress(stage, ratio, detail, *args, **kwargs)
            except Exception:
                pass
        percent = max(0, min(100, int(float(ratio or 0) * 100)))
        update_job(
            job_path,
            status="running",
            progress=percent,
            stage=str(stage or "处理中"),
            detail=str(detail or ""),
        )
        if detail:
            append_log(job_path, f"{stage}：{detail}", kwargs.get("level") or "INFO")

    app.append_video_copywriting_backend_progress = append_progress

    original_set_progress = getattr(app, "set_video_copywriting_progress", None)

    def set_progress(ratio, text=None, hint=None, color=None, cap=None, running=None, **kwargs):
        if callable(original_set_progress):
            try:
                original_set_progress(ratio, text=text, hint=hint, color=color, cap=cap, running=running, **kwargs)
            except Exception:
                pass
        percent = max(0, min(100, int(float(ratio or 0) * 100)))
        update_job(
            job_path,
            status="running" if running is not False else read_json(job_path).get("status", "running"),
            progress=percent,
            stage=str(text or read_json(job_path).get("stage") or "处理中"),
            detail=str(hint or read_json(job_path).get("detail") or ""),
        )

    app.set_video_copywriting_progress = set_progress

    original_status = getattr(app, "set_video_copywriting_status", None)

    def set_status(text, color=None):
        if callable(original_status):
            try:
                original_status(text, color=color)
            except Exception:
                pass
        update_job(job_path, stage=str(text or ""), detail=read_json(job_path).get("detail", ""))

    app.set_video_copywriting_status = set_status

    original_message = getattr(app, "append_video_copywriting_message", None)

    def add_message(role, content, display_content=None, render=True):
        if callable(original_message):
            try:
                original_message(role, content, display_content=display_content, render=render)
            except Exception:
                pass
        append_message(job_path, str(role or "assistant"), str(display_content or content or ""))

    app.append_video_copywriting_message = add_message

    def after(ms, callback=None, *args):
        if callback is None:
            return "web-bridge-after"
        try:
            delay = int(ms or 0)
        except (TypeError, ValueError):
            delay = 0
        name = getattr(callback, "__name__", "")
        if delay == 0 or name in {"launch_worker"}:
            return callback(*args)
        return "web-bridge-skipped"

    app.after = after
    app.after_cancel = lambda *args, **kwargs: None
    for name in (
        "refresh_video_copywriting_video_state",
        "render_video_copywriting_messages",
        "refresh_video_copywriting_increment_ratio_label",
        "update_video_copywriting_export_button_state",
        "generate_video_copywriting_preview",
        "draw_video_copywriting_preview",
        "clear_video_copywriting_pending_reply",
        "calculate_video_copywriting_increment_ratio_async",
        "schedule_video_copywriting_edit_budget_map",
        "schedule_video_copywriting_task_temp_cleanup",
    ):
        setattr(app, name, lambda *args, **kwargs: None)


def create_app(job_path: Path) -> MovieScriptWorkbench:
    patch_messageboxes(job_path)
    append_log(job_path, "正在启动旧版视频识别后台 MovieScriptWorkbench。")
    app = MovieScriptWorkbench()
    patch_headless_app(app, job_path)
    return app


def translate_vision_model(value: str) -> str:
    value = str(value or "").strip()
    if not value or value == "auto":
        return AUTO_VISION_MODEL
    return value


def translate_chat_model(value: str, app: MovieScriptWorkbench | None = None) -> str:
    value = str(value or "").strip()
    if value and value != "auto":
        return value
    if app is not None:
        try:
            _, provider = app.ai_api.get_provider()
            model = str((provider or {}).get("model") or "").strip()
            if model:
                return model
        except Exception:
            pass
    return AUTO_CHAT_MODEL


def resolve_job_video_path(job: dict) -> tuple[Path | None, str]:
    raw_path = str(job.get("videoPath") or "").strip()
    if not raw_path:
        return None, "任务缺少视频路径。"
    video_path = Path(raw_path).expanduser()
    if not video_path.is_absolute():
        video_path = (ROOT / video_path).resolve()
    if not video_path.exists():
        return video_path, "视频不存在。"
    if not video_path.is_file():
        return video_path, "视频路径不是文件。"
    return video_path, ""


def path_is_ascii(path: Path) -> bool:
    try:
        str(path).encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def _ascii_media_cache_candidates(source: Path, cache_root: Path | None = None):
    if cache_root is not None:
        yield Path(cache_root)
        return
    configured = str(os.environ.get("SHUYING_MEDIA_CACHE_DIR") or "").strip()
    if configured:
        yield Path(configured).expanduser()
    if source.anchor:
        yield Path(source.anchor) / "ShuYingMediaCache"
    for name in ("LOCALAPPDATA", "TEMP", "TMP"):
        value = str(os.environ.get(name) or "").strip()
        if value:
            yield Path(value) / "ShuYingAI" / "media_alias"


def _link_or_copy_subtitle(source: Path, alias: Path) -> None:
    for suffix in (".srt", ".ass", ".ssa", ".vtt"):
        source_subtitle = source.with_suffix(suffix)
        if not source_subtitle.is_file():
            continue
        alias_subtitle = alias.with_suffix(suffix)
        if alias_subtitle.exists():
            continue
        try:
            os.link(source_subtitle, alias_subtitle)
        except OSError:
            shutil.copy2(source_subtitle, alias_subtitle)


def ensure_ascii_video_path(source: Path, cache_root: Path | None = None) -> tuple[Path, str]:
    source = Path(source).resolve()
    if path_is_ascii(source):
        return source, ""
    stat = source.stat()
    signature = f"{source}|{stat.st_size}|{stat.st_mtime_ns}"
    digest = hashlib.sha256(signature.encode("utf-8", errors="surrogatepass")).hexdigest()[:20]
    suffix = source.suffix.lower() if source.suffix else ".mp4"
    errors = []
    seen = set()
    for candidate in _ascii_media_cache_candidates(source, cache_root=cache_root):
        candidate = candidate.resolve()
        key = os.path.normcase(str(candidate))
        if key in seen or not path_is_ascii(candidate):
            continue
        seen.add(key)
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            alias = candidate / f"video_{digest}{suffix}"
            if alias.exists():
                if os.path.samefile(source, alias):
                    _link_or_copy_subtitle(source, alias)
                    return alias, "已复用同盘 ASCII 硬链接"
                raise FileExistsError(f"ASCII 缓存路径已被其他文件占用：{alias}")
            os.link(source, alias)
            _link_or_copy_subtitle(source, alias)
            return alias, "已创建同盘 ASCII 硬链接"
        except OSError as error:
            errors.append(f"{candidate}: {error}")
    detail = errors[-1] if errors else "没有找到可写且同盘的 ASCII 缓存目录"
    raise RuntimeError(f"视频路径包含中文，但无法创建 FFmpeg 兼容路径：{detail}")


def prepare_job_video_path(job_path: Path, job: dict, video_path: Path) -> tuple[Path | None, str]:
    try:
        runtime_path, detail = ensure_ascii_video_path(video_path)
    except (OSError, RuntimeError) as error:
        message = str(error)
        update_job(job_path, status="error", progress=0, stage="视频路径不兼容", detail=message)
        append_log(job_path, message, "ERROR")
        return None, message
    if runtime_path != video_path:
        update_job(
            job_path,
            sourceVideoPath=str(job.get("sourceVideoPath") or video_path),
            videoPath=str(runtime_path),
            mediaAlias={"path": str(runtime_path), "mode": detail},
        )
        append_log(job_path, f"中文视频路径兼容：{detail}；识别路径={runtime_path}")
    return runtime_path, ""


def normalize_original_ratio_label(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    match = re.search(r"(\d+)", text)
    if not match:
        return ""
    value_int = int(match.group(1))
    allowed = (10, 15, 20, 25, 30)
    nearest = min(allowed, key=lambda item: abs(item - value_int))
    return f"{nearest}%原片占比"


def apply_job_options_to_app(app: MovieScriptWorkbench, job: dict, job_path: Path) -> None:
    ratio_label = normalize_original_ratio_label(job.get("originalRatio"))
    ratio_var = getattr(app, "video_copywriting_original_ratio_var", None)
    if ratio_label and hasattr(ratio_var, "set"):
        ratio_var.set(ratio_label)
        append_log(job_path, f"已同步原片占比：{ratio_label}")
    granularity = str(job.get("granularity") or "").strip()
    if granularity:
        app.video_recognition_web_granularity = granularity


def inspect_counts(evidence_path: str, text: str = "") -> dict:
    counts = {"人物关系": 0, "冲突节点": 0, "可写段落": 0}
    manifest = Path(str(evidence_path or ""))
    base = manifest.parent if manifest.is_file() else manifest
    candidates = [
        base / "writing_event_track.json",
        base / "final_story_track.json",
        base / "project_manifest.json",
    ]
    combined = text
    for path in candidates:
        try:
            if path.exists():
                combined += "\n" + path.read_text(encoding="utf-8", errors="ignore")[:400000]
        except OSError:
            pass
    counts["人物关系"] = len(set(re.findall(r"(人物关系|角色|主角|反派|父亲|母亲|儿子|女儿|朋友|同伴)", combined)))
    counts["冲突节点"] = len(re.findall(r"(冲突|矛盾|危机|反转|追问|对峙|失踪|真相|威胁)", combined))
    counts["可写段落"] = max(0, len(re.findall(r"(剧情桶|story_bucket|writing_event|scene|事件|镜头)", combined)) // 12)
    return {
        "人物关系": min(max(counts["人物关系"], 0), 99),
        "冲突节点": min(max(counts["冲突节点"], 0), 99),
        "可写段落": min(max(counts["可写段落"], 0), 99),
    }


def run_recognition(job_path: Path) -> int:
    job = read_json(job_path)
    video_path, video_path_error = resolve_job_video_path(job)
    if video_path_error:
        update_job(job_path, status="error", progress=0, stage=video_path_error.rstrip("。"), detail=str(video_path or ""))
        return 2

    started = time.time()
    update_job(job_path, status="running", progress=1, stage="准备", detail="正在启动旧后台全感知识别链路")
    apply_frontend_ai_settings(job, job_path)
    if fail_ai_preflight(job_path, str(job.get("recognitionModel") or "")):
        return 2
    video_path, video_path_error = prepare_job_video_path(job_path, job, video_path)
    if video_path_error:
        return 2
    app = None
    try:
        app = create_app(job_path)
        apply_job_options_to_app(app, job, job_path)
        model = translate_vision_model(job.get("recognitionModel"))
        app.video_copywriting_video_path.set(str(video_path))
        app.video_copywriting_model_var.set(model)
        app.video_copywriting_task_id += 1
        task_id = app.video_copywriting_task_id
        app.video_copywriting_running = True
        app.video_copywriting_last_result = ""
        app.video_copywriting_last_script = ""
        app.video_copywriting_messages = []
        app.video_copywriting_conversation_memory = []
        app.video_copywriting_turns = 0
        app.video_copywriting_project_evidence_path = ""
        app.video_copywriting_selected_model_raw = model
        app.video_copywriting_runtime_recognition_model = model
        app.video_copywriting_allow_recognition_model_switch = model == AUTO_VISION_MODEL
        append_log(job_path, f"旧后台识别开始：video={video_path} model={model}")

        cache_hit = False
        try:
            cache_hit = bool(app.restore_video_copywriting_recognition_from_recent_cache(task_id, str(video_path), selected_model=model))
        except Exception as error:
            append_log(job_path, f"二十四小时缓存恢复失败，继续完整识别：{error}", "WARN")
        if not cache_hit:
            result = app.run_video_copywriting_full_recognition(str(video_path), model, task_id)
            if not str(result or "").strip():
                raise RuntimeError("旧后台没有返回可用识别内容。")
            rebuilt_payload, rebuilt_source = app.build_video_copywriting_jiying_style_recognized_text(
                str(result or "").strip(),
                getattr(app, "video_copywriting_project_evidence_path", ""),
            )
            app.finish_video_copywriting_recognition(
                task_id,
                True,
                {
                    "recognized_payload": str(result or "").strip(),
                    "rebuilt_payload": rebuilt_payload or str(result or "").strip(),
                    "rebuilt_source": rebuilt_source,
                },
            )

        evidence_path = str(getattr(app, "video_copywriting_project_evidence_path", "") or "")
        recognized_text = str(getattr(app, "video_copywriting_last_result", "") or "").strip()
        state = {}
        if evidence_path and hasattr(app, "inspect_video_copywriting_full_writing_evidence_state"):
            state = app.inspect_video_copywriting_full_writing_evidence_state(evidence_path)
            if not state.get("ok"):
                raise RuntimeError(f"完整全感知证据不可用：{state.get('reason')}")
        elapsed = time.time() - started
        metrics = inspect_counts(evidence_path, recognized_text)
        update_job(
            job_path,
            status="done",
            progress=100,
            stage="识别完成",
            detail="已接入旧后台完整识别结果，可以继续发送文案要求。",
            elapsedSeconds=round(elapsed, 1),
            evidencePath=evidence_path,
            recognizedText=recognized_text,
            recognizedChars=len(recognized_text),
            evidenceState=state,
            metrics=metrics,
            cacheHit=cache_hit,
        )
        append_message(
            job_path,
            "assistant",
            "视频识别完成，已拿到旧后台的全感知写作证据。现在可以继续输入文案要求。",
            metrics=metrics,
        )
        append_log(job_path, f"旧后台识别完成：cache_hit={cache_hit} elapsed={elapsed:.1f}s evidence={evidence_path}")
        return 0
    except Exception as error:
        update_job(
            job_path,
            status="error",
            progress=0,
            stage="识别失败",
            detail=str(error)[:1200],
            traceback=traceback.format_exc(),
        )
        append_log(job_path, f"识别失败：{error}", "ERROR")
        return 1
    finally:
        if app is not None:
            try:
                app.destroy()
            except Exception:
                pass


def run_chat(job_path: Path, prompt: str) -> int:
    job = read_json(job_path)
    prompt = str(prompt or "").strip()
    if not prompt:
        update_job(job_path, status="done", detail="请输入文案要求后再发送。")
        return 2
    video_path, video_path_error = resolve_job_video_path(job)
    if video_path_error:
        update_job(job_path, status="error", stage=video_path_error.rstrip("。"), detail=str(video_path or ""))
        return 2
    evidence_path = str(job.get("evidencePath") or "")
    recognized_text = str(job.get("recognizedText") or "").strip()
    if not recognized_text and not evidence_path:
        update_job(job_path, status="error", stage="未完成识别", detail="请先完成视频识别。")
        return 2

    started = time.time()
    update_job(job_path, status="chat-running", progress=100, stage="文案生成中", detail="旧后台正在读取完整证据并生成文案")
    append_message(job_path, "user", prompt)
    apply_frontend_ai_settings(job, job_path)
    if fail_ai_preflight(job_path, str(job.get("chatModel") or "")):
        return 2
    app = None
    try:
        app = create_app(job_path)
        apply_job_options_to_app(app, job, job_path)
        app.video_copywriting_video_path.set(str(video_path))
        app.video_copywriting_project_evidence_path = evidence_path
        if not recognized_text and evidence_path:
            recognized_text, _source = app.build_video_copywriting_jiying_style_recognized_text("", evidence_path)
        app.video_copywriting_last_result = recognized_text
        app.video_copywriting_last_result_video_path = str(video_path)
        previous_script = str(job.get("script") or "").strip()
        app.video_copywriting_last_script = previous_script
        app.video_copywriting_messages = []
        app.video_copywriting_conversation_memory = []
        app.video_copywriting_turns = 0

        model = translate_chat_model(job.get("chatModel"), app)
        app.video_copywriting_chat_model_var.set(model)
        provider = app.get_active_ai_provider_settings()
        candidates = app.get_video_copywriting_chat_model_candidates(model, provider, allow_fallback=False)
        if not candidates:
            raise RuntimeError(f"旧后台没有解析到可用文案模型：{model}")
        target_info = app.get_video_copywriting_generation_target_info(prompt)
        history_messages = [
            {"role": item.get("role"), "content": item.get("content")}
            for item in (job.get("messages") or [])
            if item.get("role") in {"user", "assistant"} and item.get("content")
        ][-12:]
        chat_context = {
            "recognized_text": recognized_text,
            "history_messages": history_messages,
            "memory_turn_count": len([item for item in history_messages if item.get("role") == "user"]),
            "current_script": previous_script,
            "current_script_chars": app.count_video_copywriting_script_chars(previous_script) if previous_script else 0,
            "movie_name": video_path.stem if video_path else "",
            "video_path": str(video_path),
            "project_evidence_path": evidence_path,
            "style_instruction": "",
            "require_full_writing_evidence": True,
            "strict_full_writing_evidence": True,
            "output_format": "[角色名]台词",
        }
        if hasattr(app, "get_video_copywriting_original_ratio_percent"):
            original_ratio = app.get_video_copywriting_original_ratio_percent()
            if original_ratio is not None:
                chat_context["original_ratio"] = float(original_ratio)
        app.require_video_copywriting_full_writing_evidence_for_generation(chat_context["project_evidence_path"])
        app.video_copywriting_chat_task_id += 1
        task_id = app.video_copywriting_chat_task_id
        app.video_copywriting_chat_running = True
        app.video_copywriting_chat_cancel_requested = False
        append_log(job_path, f"旧后台文案生成开始：model={model} prompt={prompt[:80]}")
        app._video_copywriting_chat_worker(task_id, prompt, candidates, chat_context, True, target_info)
        try:
            app.update()
            app.update_idletasks()
        except Exception:
            pass
        script = str(getattr(app, "video_copywriting_last_script", "") or "").strip()
        if not script:
            raise RuntimeError("旧后台没有生成可用文案正文。")
        elapsed = time.time() - started
        active_context = getattr(app, "video_copywriting_active_chat_context", {})
        active_context = active_context if isinstance(active_context, dict) else {}
        model_metrics = active_context.get("agent_ai_metrics")
        model_metrics = model_metrics if isinstance(model_metrics, dict) else {}
        quality_metrics = {
            key: model_metrics.get(key)
            for key in ("increment_ratio", "dialogue_ratio", "source_dialogue_ratio")
            if model_metrics.get(key) is not None
        }
        metrics = dict(job.get("metrics") or {})
        metrics.update(quality_metrics)
        output_dir = job_path.parent / "outputs"
        output_dir.mkdir(parents=True, exist_ok=True)
        script_path = output_dir / f"{job_path.stem}_script.txt"
        script_path.write_text(script, encoding="utf-8")
        update_job(
            job_path,
            status="done",
            stage="文案生成完成",
            detail="已由旧后台使用完整全感知证据生成。",
            elapsedSeconds=round(elapsed, 1),
            script=script,
            scriptPath=str(script_path),
            scriptChars=len(script),
            metrics=metrics,
            recognizedText=recognized_text,
        )
        append_message(job_path, "assistant", script, script=True, metrics=metrics)
        append_log(job_path, f"旧后台文案生成完成：chars={len(script)} elapsed={elapsed:.1f}s")
        return 0
    except Exception as error:
        update_job(
            job_path,
            status="error",
            stage="文案生成失败",
            detail=str(error)[:1200],
            traceback=traceback.format_exc(),
        )
        append_log(job_path, f"文案生成失败：{error}", "ERROR")
        return 1
    finally:
        if app is not None:
            try:
                app.destroy()
            except Exception:
                pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run", help="run legacy video recognition")
    run_parser.add_argument("--job", required=True)
    chat_parser = sub.add_parser("chat", help="run legacy video copywriting chat")
    chat_parser.add_argument("--job", required=True)
    chat_parser.add_argument("--prompt", required=True)
    args = parser.parse_args(argv)
    job_path = Path(args.job).resolve()
    if args.command == "run":
        return run_recognition(job_path)
    if args.command == "chat":
        return run_chat(job_path, args.prompt)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
