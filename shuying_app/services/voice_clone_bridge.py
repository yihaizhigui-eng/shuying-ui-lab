# -*- coding: utf-8 -*-
"""Line-delimited JSON bridge between the Node UI server and IndexTTS 1.5."""

from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path


ENGINE_ID = "indextts1"
ENGINE_LABEL = "IndexTTS 1.5 快速克隆引擎"
ENGINE_MODEL = "IndexTTS 1.5"
REPO = "https://github.com/index-tts/index-tts"
BASE_URL = "local://indextts1"

ROOT = Path(__file__).resolve().parents[2]
MAIN_RUNTIME_ROOT = ROOT / "runtime_local" / "voice_clone_indextts1" / "index-tts"


def configure_indextts1_runtime() -> None:
    candidates = [
        os.environ.get("SHUYING_INDEXTTS1_ROOT", "").strip(),
        os.environ.get("SHUYING_FAST_INDEXTTS1_ROOT", "").strip(),
        os.environ.get("SHUYING_VOICE_CLONE_INDEXTTS1_ROOT", "").strip(),
        str(MAIN_RUNTIME_ROOT),
    ]
    runtime_root = next((Path(item) for item in candidates if item and Path(item).exists()), MAIN_RUNTIME_ROOT)
    for name in (
        "SHUYING_INDEXTTS1_ROOT",
        "SHUYING_FAST_INDEXTTS1_ROOT",
        "SHUYING_VOICE_CLONE_INDEXTTS1_ROOT",
        "SHUYING_VOICE_CLONE_RUNTIME",
    ):
        os.environ[name] = str(runtime_root)
    os.environ["SHUYING_TTS_ENGINE"] = ENGINE_ID
    os.environ["SHUYING_PC_VOICE_CLONE_ENGINE"] = ENGINE_ID
    os.environ["SHUYING_VOICE_CLONE_ENGINE"] = ENGINE_ID
    ffmpeg = runtime_root / "python310" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if ffmpeg.exists():
        os.environ.setdefault("SHUYING_FFMPEG_PATH", str(ffmpeg))

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

configure_indextts1_runtime()

from shuying_app.features.voice_clone import backend as voice_clone_backend


def engine_payload(extra: dict | None = None) -> dict:
    payload = {
        "engine": ENGINE_LABEL,
        "engineId": ENGINE_ID,
        "activeEngine": ENGINE_ID,
        "label": ENGINE_LABEL,
        "model": ENGINE_MODEL,
        "repo": REPO,
        "baseUrl": BASE_URL,
    }
    if extra:
        payload.update(extra)
        payload.update({
            "engine": ENGINE_LABEL,
            "engineId": ENGINE_ID,
            "activeEngine": ENGINE_ID,
            "label": ENGINE_LABEL,
            "model": ENGINE_MODEL,
            "repo": REPO,
            "baseUrl": BASE_URL,
        })
    return payload


def write_event(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def normalize_progress_message(message: str) -> str:
    text = str(message or "").strip()
    lower = text.lower()
    if "deepspeed" in lower:
        return "可选加速未启用，已使用 IndexTTS 1.5 标准推理模式。"
    if "gpt weights restored" in lower:
        return "IndexTTS 1.5 声音权重加载完成。"
    if "bigvgan weights restored" in lower:
        return "IndexTTS 1.5 声码器加载完成。"
    if "bpe model loaded" in lower:
        return "IndexTTS 1.5 分词模型加载完成。"
    if "textnormalizer loaded" in lower:
        return "文本规整模块加载完成。"
    return text


def progress_callback(request_id: str):
    def _callback(message: str) -> None:
        text = normalize_progress_message(message)
        if text:
            write_event({"id": request_id, "type": "progress", "message": text})

    return _callback


def read_json_if_exists(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def daemon_snapshot() -> dict:
    daemon = voice_clone_backend.get_daemon()
    alive = bool(daemon.is_alive())
    ready = bool(alive and (daemon.ready_event.is_set() or daemon.ready_path.exists()))
    state = read_json_if_exists(daemon.state_path)
    fatal = read_json_if_exists(daemon.fatal_path)
    return {
        "alive": alive,
        "ready": ready,
        "starting": bool(alive and not ready),
        "message": fatal.get("message") or state.get("message") or daemon.load_error or "",
        "pid": getattr(daemon.process, "pid", 0) if alive else 0,
    }


def status_message(snapshot: dict, runtime_status: dict) -> str:
    if snapshot.get("ready"):
        return "IndexTTS 1.5 已预热，后续试听和整段配音会复用常驻模型。"
    if snapshot.get("starting"):
        return snapshot.get("message") or "IndexTTS 1.5 正在后台预热，首次加载会稍久一些。"
    if runtime_status.get("ready"):
        return "IndexTTS 1.5 运行时可用，点击启动后会在后台预热模型。"
    missing = runtime_status.get("missing") or []
    if missing:
        return "IndexTTS 1.5 运行时不完整：" + str(missing[0])[:260]
    return "IndexTTS 1.5 运行时未就绪。"


def handle_status(command: dict) -> dict:
    request_id = str(command.get("id") or "")
    runtime_status = (
        voice_clone_backend.indextts1_status()
        if hasattr(voice_clone_backend, "indextts1_status")
        else voice_clone_backend.runtime_status()
    )
    runtime_status.update({
        "engine": ENGINE_ID,
        "label": ENGINE_LABEL,
        "model": ENGINE_MODEL,
    })
    if runtime_status.get("ready") and command.get("start"):
        daemon = voice_clone_backend.get_daemon()
        if command.get("waitReady"):
            timeout = float(command.get("timeoutSeconds") or 180)
            daemon.wait_ready(progress_callback=progress_callback(request_id), timeout=timeout)
        else:
            daemon.start(progress_callback=progress_callback(request_id))
    snapshot = daemon_snapshot() if runtime_status.get("ready") else {
        "alive": False,
        "ready": False,
        "starting": False,
        "message": "",
        "pid": 0,
    }
    return engine_payload({
        "ok": bool(runtime_status.get("ready")),
        "available": bool(runtime_status.get("ready")),
        "ready": bool(snapshot.get("ready")),
        "starting": bool(snapshot.get("starting")),
        "runtime": runtime_status,
        "daemon": snapshot,
        "message": status_message(snapshot, runtime_status),
    })


def handle_generate(command: dict) -> dict:
    request_id = str(command.get("id") or "")
    request = dict(command.get("request") or {})
    request["engine"] = ENGINE_ID
    result = voice_clone_backend.run_voice_clone(
        request,
        progress_callback=progress_callback(request_id),
    )
    return engine_payload({
        "ok": True,
        "result": result,
    })


def handle_probe(command: dict) -> dict:
    return engine_payload({
        "ok": True,
        "probe": voice_clone_backend.probe_audio(str(command.get("path") or "")),
    })


def handle_stop(_command: dict) -> dict:
    stopped = voice_clone_backend.stop_daemon(force=True, cleanup_cache=False)
    return engine_payload({
        "ok": bool(stopped),
        "message": "IndexTTS 1.5 后端已停止。" if stopped else "IndexTTS 1.5 后端未能安全停止。",
    })


def handle_command(command: dict) -> dict:
    action = str(command.get("action") or "status")
    if action == "status":
        return handle_status(command)
    if action == "generate":
        return handle_generate(command)
    if action == "probe":
        return handle_probe(command)
    if action == "stop":
        return handle_stop(command)
    if action == "shutdown":
        result = handle_stop(command)
        result["shutdown"] = True
        return result
    return engine_payload({"ok": False, "message": f"Unknown voice clone bridge action: {action}"})


def main() -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        request_id = ""
        try:
            command = json.loads(line)
            request_id = str(command.get("id") or "")
            payload = handle_command(command)
            payload.update({"id": request_id, "type": "result"})
            write_event(payload)
            if payload.get("shutdown"):
                return 0
        except Exception as error:
            write_event(engine_payload({
                "id": request_id,
                "type": "result",
                "ok": False,
                "message": str(error) or "IndexTTS 1.5 bridge failed.",
                "traceback": traceback.format_exc(),
            }))
    voice_clone_backend.stop_daemon(force=True, cleanup_cache=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
