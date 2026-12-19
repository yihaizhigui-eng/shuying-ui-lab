# -*- coding: utf-8 -*-
"""Embedded runner flags and runner script paths."""

from __future__ import annotations

from .app_config_paths import BASE_DIR

SUBOCR_RUNNER_FLAG = "--shuying-subocr-runner"
FUNASR_RUNNER_FLAG = "--shuying-funasr-runner"
FAST_ASR_RUNNER_FLAG = "--shuying-fast-asr-runner"
FUNASR_RUNNER_PATH = BASE_DIR / "funasr_runner.py"
FAST_ASR_RUNNER_PATH = BASE_DIR / "faster_whisper_runner.py"
