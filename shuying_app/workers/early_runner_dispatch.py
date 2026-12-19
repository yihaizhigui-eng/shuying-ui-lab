# -*- coding: utf-8 -*-
"""Dispatch frozen helper runners before importing the desktop UI."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


RUNNER_FLAGS = {
    "--shuying-subocr-runner": "subocr_runner.py",
    "--shuying-funasr-runner": "funasr_runner.py",
    "--shuying-fast-asr-runner": "faster_whisper_runner.py",
    "--shuying-startup-dependency-probe": "startup_dependency_probe.py",
}


def resolve_embedded_runner_request(argv) -> tuple[str, list[str]] | None:
    args = list(argv or ())
    if not args:
        return None
    script_name = RUNNER_FLAGS.get(str(args[0] or ""))
    if not script_name:
        return None
    return script_name, args[1:]


def runner_candidates(script_name: str) -> list[Path]:
    source_root = Path(__file__).resolve().parents[2]
    bundle_root = Path(getattr(sys, "_MEIPASS", source_root))
    executable_root = Path(sys.executable).resolve().parent
    return [
        bundle_root / script_name,
        executable_root / "_internal" / script_name,
        source_root / script_name,
    ]


def find_runner(script_name: str) -> Path | None:
    seen = set()
    for candidate in runner_candidates(script_name):
        try:
            resolved = candidate.resolve()
        except OSError:
            resolved = candidate
        key = str(resolved).casefold()
        if key in seen:
            continue
        seen.add(key)
        if resolved.is_file():
            return resolved
    return None


def dispatch_embedded_runner(argv) -> int | None:
    request = resolve_embedded_runner_request(argv)
    if request is None:
        return None
    script_name, runner_args = request
    runner_path = find_runner(script_name)
    if runner_path is None:
        message = f"缺少后台运行文件 {script_name}。"
        if script_name == "subocr_runner.py":
            print(json.dumps({"event": "error", "message": message}, ensure_ascii=True), flush=True)
        else:
            print(message, file=sys.stderr, flush=True)
        return 1
    spec = importlib.util.spec_from_file_location(f"shuying_early_{runner_path.stem}", str(runner_path))
    if spec is None or spec.loader is None:
        print(f"无法加载后台运行文件 {runner_path.name}。", file=sys.stderr, flush=True)
        return 1
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return int(module.main(runner_args) or 0)
