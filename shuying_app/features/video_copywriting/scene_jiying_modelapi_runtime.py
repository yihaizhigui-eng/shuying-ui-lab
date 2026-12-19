# -*- coding: utf-8 -*-
"""Jiying modelApi runtime process helpers."""

from __future__ import annotations

import hashlib
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

from shuying_app.config import paths as modular_paths
from shuying_app.services.process_manager import (
    apply_background_limits_to_process_tree,
    build_background_process_env,
    get_background_process_creationflags,
)

from . import scene_jiying_modelapi_config as cfg


def get_jiying_modelapi_root(self):
    candidates = []
    env_root = os.environ.get("SHUYING_JIYING_MODELAPI_ROOT", "").strip()
    if env_root:
        candidates.append(Path(env_root))
    bundle_dir = Path(getattr(sys, "_MEIPASS", cfg.BASE_DIR))
    candidates.extend(
        [
            modular_paths.runtime_resources_dir() / "extra_resources" / "jiying_model_api",
            modular_paths.runtime_resources_dir() / "extra_resources" / "modelApi",
            bundle_dir / "runtime_local" / "resources" / "extra_resources" / "jiying_model_api",
            bundle_dir / "runtime_local" / "resources" / "extra_resources" / "modelApi",
            cfg.BASE_DIR / "extra_resources" / "jiying_model_api",
            cfg.BASE_DIR / "extra_resources" / "modelApi",
            bundle_dir / "extra_resources" / "jiying_model_api",
            bundle_dir / "extra_resources" / "modelApi",
            Path("H:/smartAutoCut/modelApi"),
        ]
    )
    seen = set()
    for root in candidates:
        try:
            root = root.resolve()
        except OSError:
            root = Path(root)
        key = str(root).lower()
        if key in seen:
            continue
        seen.add(key)
        if not (root / "worker_main.py").exists():
            continue
        if self.get_jiying_modelapi_python(root):
            return root
    return None


def get_jiying_modelapi_python(self, root):
    root = Path(root) if root else None
    if not root:
        return None
    for candidate in (
        root / ".venv" / "Scripts" / "python.exe",
        root / "python312" / "python.exe",
    ):
        if candidate.exists():
            return candidate
    return None


def should_use_jiying_modelapi(self):
    value = os.environ.get("SHUYING_DISABLE_JIYING_MODELAPI", "").strip().lower()
    return value not in {"1", "true", "yes", "on"}


def mark_jiying_modelapi_temporarily_unhealthy(self, reason="", cooldown_seconds=None):
    if cooldown_seconds is None:
        try:
            cooldown_seconds = float(os.environ.get("SHUYING_JIYING_MODELAPI_FAILURE_COOLDOWN", "600") or 600)
        except (TypeError, ValueError):
            cooldown_seconds = 600.0
    cooldown_seconds = max(30.0, min(float(cooldown_seconds or 0.0), 3600.0))
    self._jiying_modelapi_unhealthy_until = time.monotonic() + cooldown_seconds
    self._jiying_modelapi_unhealthy_reason = str(reason or "modelApi request failed")[:240]


def is_jiying_modelapi_temporarily_unhealthy(self):
    try:
        return time.monotonic() < float(getattr(self, "_jiying_modelapi_unhealthy_until", 0.0) or 0.0)
    except (TypeError, ValueError):
        return False


def prepare_jiying_modelapi_input_path(self, video_path, task_id=None):
    source = Path(str(video_path or ""))
    try:
        source = source.resolve()
    except OSError:
        source = Path(str(video_path or ""))
    if not source.exists():
        raise FileNotFoundError(str(source))
    source_text = str(source)
    if source_text.isascii():
        return source, ""
    stat = source.stat()
    digest = hashlib.sha1(
        f"{source_text}|{stat.st_size}|{getattr(stat, 'st_mtime_ns', int(stat.st_mtime * 1000000000))}".encode(
            "utf-8",
            errors="ignore",
        )
    ).hexdigest()[:24]
    suffix = source.suffix if source.suffix and source.suffix.isascii() else ".mp4"
    alias_root = Path(tempfile.gettempdir()) / "shuying_jiying_modelapi" / "inputs"
    alias_root.mkdir(parents=True, exist_ok=True)
    alias_path = alias_root / f"video_{digest}{suffix}"
    lock = getattr(self, "_jiying_modelapi_input_lock", None)
    if lock is None:
        lock = threading.Lock()
        self._jiying_modelapi_input_lock = lock
    with lock:
        try:
            if alias_path.exists() and alias_path.stat().st_size == stat.st_size:
                return alias_path, "ASCII 工作副本"
        except OSError:
            pass
        try:
            if alias_path.exists():
                alias_path.unlink()
        except OSError:
            pass
        try:
            os.link(source, alias_path)
            return alias_path, "ASCII 硬链接"
        except OSError:
            pass
        self.append_video_copywriting_backend_progress(
            "述影识别链路",
            getattr(self, "backend_live_progress_target_ratio", 0.06),
            "正在创建述影 modelApi ASCII 工作副本，避免中文路径导致识别引擎找不到文件",
            task_id=task_id,
            force=True,
            task_key="jiying-modelapi-ascii-copy",
        )
        shutil.copy2(source, alias_path)
        return alias_path, "ASCII 工作副本"


def run_jiying_modelapi_request(
    self,
    op,
    args,
    task_id=None,
    timeout=600,
    idle_timeout=None,
    progress_stage="述影识别链路",
):
    if not self.should_use_jiying_modelapi():
        raise RuntimeError("述影 modelApi 已被环境变量关闭")
    root = self.get_jiying_modelapi_root()
    if not root:
        raise RuntimeError("未找到述影 modelApi 运行时，请确认 extra_resources/jiying_model_api 已封装")
    python_exe = self.get_jiying_modelapi_python(root)
    if not python_exe:
        raise RuntimeError("述影 modelApi 缺少 Python 3.12 运行器")
    worker = root / "worker_main.py"
    creationflags = get_background_process_creationflags()
    env = os.environ.copy()
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env["MODELAPI_PARENT_PID"] = str(os.getpid())
    env = build_background_process_env(env, thread_budget=4)
    request_id = f"shuying_{uuid.uuid4().hex[:12]}"
    request = {"id": request_id, "op": str(op or ""), "args": args or {}}
    shutdown = {"id": f"{request_id}_shutdown", "op": "shutdown", "args": {}}
    process = subprocess.Popen(
        [str(python_exe), str(worker)],
        cwd=str(root),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
        env=env,
    )
    self.register_child_process(process, f"述影modelApi:{op}")
    started = time.monotonic()
    line_queue = queue.Queue()
    child_activity = {"time": started}
    child_activity_lock = threading.Lock()
    activity_paths = [root / "logs" / "server.log"]
    activity_mtimes = {}
    for activity_path in activity_paths:
        try:
            activity_mtimes[str(activity_path)] = activity_path.stat().st_mtime_ns
        except OSError:
            activity_mtimes[str(activity_path)] = 0

    def read_response_line():
        try:
            line_queue.put(process.stdout.readline() if process.stdout else "")
        except Exception as error:
            line_queue.put(error)

    reader = threading.Thread(target=read_response_line, daemon=True)
    reader.start()

    def drain_stderr_activity():
        if not process.stderr:
            return
        try:
            while True:
                line = process.stderr.readline()
                if not line:
                    return
                with child_activity_lock:
                    child_activity["time"] = time.monotonic()
        except Exception:
            return

    stderr_reader = threading.Thread(target=drain_stderr_activity, daemon=True)
    stderr_reader.start()
    try:
        if not process.stdin:
            raise RuntimeError("述影 modelApi stdin 不可用")
        process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
        process.stdin.flush()
        last_heartbeat = 0.0
        last_limit_scan = 0.0
        last_activity_scan = 0.0
        while True:
            if task_id is not None and task_id != getattr(self, "video_copywriting_task_id", task_id):
                self.terminate_process_quietly(process)
                raise RuntimeError("全感知识别任务已取消。")
            elapsed = time.monotonic() - started
            if elapsed - last_activity_scan >= 1.0:
                last_activity_scan = elapsed
                for activity_path in activity_paths:
                    key = str(activity_path)
                    try:
                        current_mtime = activity_path.stat().st_mtime_ns
                    except OSError:
                        current_mtime = 0
                    if current_mtime and current_mtime != activity_mtimes.get(key, 0):
                        activity_mtimes[key] = current_mtime
                        with child_activity_lock:
                            child_activity["time"] = time.monotonic()
            if elapsed - last_limit_scan >= 5.0:
                last_limit_scan = elapsed
                try:
                    # modelApi scene/ASR workers may launch FFmpeg and model
                    # subprocesses. Keep below-normal priority, but do not pin
                    # the entire process tree to CPU0/CPU1; that artificial
                    # two-core cap can turn a healthy request into a timeout.
                    apply_background_limits_to_process_tree(process, affinity_mask=0)
                except Exception:
                    pass
            if elapsed > timeout:
                self.terminate_process_quietly(process)
                self.mark_jiying_modelapi_temporarily_unhealthy(
                    reason=f"{op} timeout after {timeout:.1f}s",
                )
                raise subprocess.TimeoutExpired([str(python_exe), str(worker), op], timeout)
            if idle_timeout:
                with child_activity_lock:
                    idle_seconds = time.monotonic() - float(child_activity.get("time", started) or started)
                if idle_seconds > float(idle_timeout):
                    self.terminate_process_quietly(process)
                    self.mark_jiying_modelapi_temporarily_unhealthy(
                        reason=f"{op} produced no real child activity for {idle_timeout:.1f}s",
                    )
                    raise subprocess.TimeoutExpired(
                        [str(python_exe), str(worker), op, "idle"],
                        float(idle_timeout),
                    )
            if elapsed - last_heartbeat >= 30.0:
                last_heartbeat = elapsed
                heartbeat_detail = f"述影 modelApi {op} 处理中 | 已等待 {int(elapsed)} 秒"
                try:
                    self.append_backend_log(heartbeat_detail)
                except Exception:
                    pass
                try:
                    self.append_video_copywriting_backend_progress(
                        progress_stage,
                        getattr(self, "backend_live_progress_target_ratio", 0.0),
                        heartbeat_detail,
                        task_id=task_id,
                        force=True,
                        task_key=f"jiying-modelapi-{op}-wait",
                    )
                except Exception:
                    pass
            try:
                line = line_queue.get(timeout=0.25)
                break
            except queue.Empty:
                continue
        if isinstance(line, Exception):
            raise RuntimeError(f"述影 modelApi 读取失败：{line}")
        line = str(line or "").strip()
        if not line:
            raise RuntimeError("述影 modelApi 未返回结果")
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"述影 modelApi 返回无法解析：{line[:240]}") from error
        if process.stdin and process.poll() is None:
            try:
                process.stdin.write(json.dumps(shutdown, ensure_ascii=False) + "\n")
                process.stdin.flush()
            except OSError:
                pass
        if not payload.get("ok"):
            detail = payload.get("error") or payload.get("detail") or payload
            raise RuntimeError(str(detail))
        return payload.get("result") or {}
    finally:
        if process.poll() is None:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.terminate_process_quietly(process)
        for stream in (process.stdin, process.stdout, process.stderr):
            try:
                if stream:
                    stream.close()
            except OSError:
                pass
        self.unregister_child_process(process)
