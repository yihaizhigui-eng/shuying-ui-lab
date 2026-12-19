# -*- coding: utf-8 -*-
"""Local IndexTTS 1.5 backend wrapper for the voice clone UI."""

from __future__ import annotations

import atexit
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from shuying_app.config import paths as modular_paths
from shuying_app.features.voice_clone.text_normalize import (
    build_voice_clone_tts_plan,
    clean_voice_clone_tts_text,
    normalize_voice_clone_tts_text,
)


EVENT_PREFIX = "__SHUYING_VOICE_CLONE_EVENT__"
ANY_DAEMON_PROCESS = object()
ANY_PROGRESS_CALLBACK = object()
RUNTIME_ENV_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ShuYingAI" / "voice_clone_indextts1" / "index-tts"
RUNNER_NAME = "shuying_indextts1_runner.py"
INDEXTTS1_RUNNER_NAME = "shuying_indextts1_runner.py"
INDEXTTS1_ENGINE_NAME = "indextts1"
PORTABLE_PYTHON_DIRNAME = "python310"
NATIVE_RUNTIME_REVISION = "20260718-indextts1-runtime-v1"
IMPORT_PROBE_REVISION = "20260718-indextts1-import-v1"
FAST_NATIVE_CACHE_REVISION = "20260718-indextts1-native-cache-v1"
FAST_ACCELERATION_CACHE_REVISION = "20260718-indextts1-acceleration-cache-v1"
NATIVE_REVISION_FILENAME = ".shuying_native_runtime_revision"
IMPORT_PROBE_FILENAME = ".shuying_tts_import_probe.json"
BAD_RUNTIME_FILENAME = ".shuying_runtime_bad.json"


def public_voice_clone_text(value: object) -> str:
    text = str(value or "")
    text = re.sub(r"IndexTTS(?:2|\s*1\.5)?", "声音克隆", text, flags=re.IGNORECASE)
    text = re.sub(r"(^|[^A-Za-z])TTS(?![A-Za-z])", r"\1声音克隆", text, flags=re.IGNORECASE)
    text = re.sub(r"声音克隆\s+(?=[\u4e00-\u9fff])", "声音克隆", text)
    replacements = {
        "声音克隆 快速": "声音克隆",
        "声音克隆 后端": "声音克隆后台",
        "声音克隆 辅助进程": "声音克隆后台",
        "声音克隆 模型": "声音克隆模型",
        "声音克隆 运行环境": "声音克隆运行环境",
        "声音克隆克隆": "声音克隆",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text


def _source_tree_root() -> Path:
    configured = os.environ.get("SHUYING_PC_ROOT", "").strip()
    if configured:
        return Path(configured).expanduser()
    resolved = Path(__file__).resolve()
    try:
        return resolved.parents[5]
    except IndexError:
        return modular_paths.base_dir()


def project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _customer_package_root_candidates() -> list[Path]:
    candidates: list[Path] = []
    for base in (project_root(), modular_paths.base_dir(), modular_paths.bundle_dir(), Path.cwd()):
        current = Path(base)
        candidates.append(current)
        candidates.extend(current.parents[:4])
    return candidates


def _indextts1_packaged_root_candidates() -> list[Path]:
    root = _source_tree_root()
    candidates: list[Path] = []
    for package_root in _customer_package_root_candidates():
        candidates.extend([
            package_root / "v" / "index-tts",
            package_root / "vc" / "index-tts",
            package_root / "_internal" / "vc" / "index-tts",
        ])
    candidates.extend([
        root / "runtime_local" / "voice_clone_indextts1" / "index-tts",
        Path.cwd() / "runtime_local" / "voice_clone_indextts1" / "index-tts",
        modular_paths.runtime_local_dir() / "voice_clone_indextts1" / "index-tts",
        modular_paths.bundle_dir() / "runtime_local" / "voice_clone_indextts1" / "index-tts",
        modular_paths.bundle_dir() / "vc" / "index-tts",
    ])
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate).casefold() if os.name == "nt" else str(candidate)
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def _default_indextts1_root() -> Path:
    candidates = _indextts1_packaged_root_candidates()
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


INDEXTTS1_DEFAULT_ROOT = _default_indextts1_root()


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(float(os.environ.get(name, "") or default))
    except (TypeError, ValueError):
        value = default
    return max(int(minimum), min(int(value), int(maximum)))


ACTIVE_VOICE_CLONE_ENGINE = INDEXTTS1_ENGINE_NAME
INDEXTTS1_MODEL_LOAD_TIMEOUT_SECONDS = env_int("SHUYING_INDEXTTS1_MODEL_LOAD_TIMEOUT_SECONDS", 3 * 60, 30, 20 * 60)
MODEL_LOAD_TIMEOUT_SECONDS = env_int("SHUYING_TTS_MODEL_LOAD_TIMEOUT_SECONDS", 4 * 60, 90, 30 * 60)
PREVIEW_TIMEOUT_SECONDS = 45 * 60
JOB_TIMEOUT_SECONDS = 6 * 60 * 60
JOB_TIMEOUT_SECONDS_PER_CHARACTER = 10
JOB_PROGRESS_TIMEOUT_SECONDS = 4 * 60 * 60
MAX_JOB_TIMEOUT_SECONDS = 48 * 60 * 60
VOICE_CLONE_ENGINES = {
    INDEXTTS1_ENGINE_NAME: {
        "label": "声音克隆引擎",
        "repo": "index-tts/index-tts",
        "model": "声音克隆",
    },
}
INDEXTTS1_REQUIRED_FILE_MIN_SIZES = {
    "python310/python.exe": 32 * 1024,
    "indextts/infer.py": 8 * 1024,
    "checkpoints/config.yaml": 1024,
    "checkpoints/gpt.pth": 500 * 1024 * 1024,
    "checkpoints/bigvgan_generator.pth": 100 * 1024 * 1024,
    "checkpoints/bpe.model": 100 * 1024,
}
REQUIRED_CHECKPOINT_MIN_SIZES = {
    "checkpoints/config.yaml": 1024,
    "checkpoints/gpt.pth": 500 * 1024 * 1024,
    "checkpoints/bigvgan_generator.pth": 100 * 1024 * 1024,
    "checkpoints/bpe.model": 100 * 1024,
}
REQUIRED_CHECKPOINTS = tuple(REQUIRED_CHECKPOINT_MIN_SIZES)
REQUIRED_NATIVE_FILE_MIN_SIZES = {
    "python310/python.exe": 32 * 1024,
}
REQUIRED_NATIVE_FILES = tuple(REQUIRED_NATIVE_FILE_MIN_SIZES)
CRITICAL_SITE_PACKAGE_FILES = ()
CRITICAL_RUNTIME_FILE_MIN_SIZES = {
    "indextts/infer.py": 8 * 1024,
}
CRITICAL_RUNTIME_FILES = tuple(CRITICAL_RUNTIME_FILE_MIN_SIZES)
ACCELERATION_FILE_MIN_SIZES = {}
ACCELERATION_COPY_ENTRIES = ()
ACCELERATION_SITE_PACKAGE_NAMES = set()
FAST_ACCELERATION_CACHE_LOCK = threading.Lock()


def voice_clone_work_root() -> Path:
    override = os.environ.get("SHUYING_VOICE_CLONE_WORK_DIR", "").strip()
    if override:
        return Path(override)
    return RUNTIME_ENV_DIR.parent / "work"


def file_meets_minimum_size(path: Path, minimum_size: int) -> bool:
    try:
        return path.is_file() and path.stat().st_size >= int(minimum_size)
    except OSError:
        return False


def safe_file_size(path: Path) -> int:
    try:
        return Path(path).stat().st_size if Path(path).is_file() else 0
    except OSError:
        return 0


def runtime_native_payload_is_available(runtime: Path) -> bool:
    runtime = Path(runtime)
    return all(
        file_meets_minimum_size(runtime / relative, minimum_size)
        for relative, minimum_size in REQUIRED_NATIVE_FILE_MIN_SIZES.items()
    )


def runtime_acceleration_payload_is_available(runtime: Path) -> bool:
    runtime = Path(runtime)
    return bool(ACCELERATION_FILE_MIN_SIZES) and all(
        file_meets_minimum_size(runtime / relative, minimum_size)
        for relative, minimum_size in ACCELERATION_FILE_MIN_SIZES.items()
    )


def runtime_acceleration_payload_signature(runtime: Path) -> str:
    if not runtime_acceleration_payload_is_available(runtime):
        return ""
    runtime = Path(runtime)
    digest = hashlib.sha256()
    for relative in sorted(ACCELERATION_FILE_MIN_SIZES):
        path = runtime / relative
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(safe_file_size(path)).encode("ascii"))
        digest.update(b"\0")
    return digest.hexdigest()


def runtime_critical_code_is_available(runtime: Path) -> bool:
    runtime = Path(runtime)
    return all(
        file_meets_minimum_size(runtime / relative, minimum_size)
        for relative, minimum_size in CRITICAL_RUNTIME_FILE_MIN_SIZES.items()
    )


def runtime_checkpoint_payload_is_available(runtime: Path) -> bool:
    runtime = Path(runtime)
    return all(
        file_meets_minimum_size(runtime / relative, minimum_size)
        for relative, minimum_size in REQUIRED_CHECKPOINT_MIN_SIZES.items()
    )


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with Path(path).open("rb") as file_obj:
            for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()


def runtime_native_payload_fingerprint(runtime: Path) -> str:
    runtime = Path(runtime)
    digest = hashlib.sha256()
    for relative in (*REQUIRED_NATIVE_FILES, *CRITICAL_RUNTIME_FILES):
        path = runtime / relative
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        try:
            with path.open("rb") as file_obj:
                for chunk in iter(lambda: file_obj.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError:
            return ""
        digest.update(b"\0")
    acceleration_signature = runtime_acceleration_payload_signature(runtime)
    digest.update(b"acceleration\0")
    digest.update((acceleration_signature or "none").encode("ascii"))
    digest.update(b"\0")
    return digest.hexdigest()


def runtime_is_local_cache(runtime: Path) -> bool:
    try:
        return Path(runtime).resolve() == RUNTIME_ENV_DIR.resolve()
    except OSError:
        return False


def runtime_native_revision_path(runtime: Path) -> Path:
    return Path(runtime) / NATIVE_REVISION_FILENAME


def runtime_bad_marker_path(runtime: Path) -> Path:
    return Path(runtime) / BAD_RUNTIME_FILENAME


def runtime_is_marked_bad(runtime: Path) -> bool:
    if not runtime_is_local_cache(runtime):
        return False
    try:
        payload = json.loads(runtime_bad_marker_path(runtime).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return payload.get("runtime_revision") == NATIVE_RUNTIME_REVISION


def mark_runtime_bad(runtime: Path, reason: str) -> None:
    if not runtime_is_local_cache(runtime):
        return
    marker = runtime_bad_marker_path(runtime)
    marker.parent.mkdir(parents=True, exist_ok=True)
    temporary = marker.with_name(f"{marker.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(
            {
                "runtime_revision": NATIVE_RUNTIME_REVISION,
                "marked_at": time.time(),
                "reason": str(reason or "")[:2000],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    temporary.replace(marker)


def clear_runtime_bad_marker(runtime: Path) -> None:
    if not runtime_is_local_cache(runtime):
        return
    cleanup_job_artifacts(runtime_bad_marker_path(runtime))


def runtime_checkpoints_match_bundle(runtime: Path, bundle: Path) -> bool:
    runtime = Path(runtime)
    bundle = Path(bundle)
    for relative in REQUIRED_CHECKPOINTS:
        runtime_size = safe_file_size(runtime / relative)
        bundle_size = safe_file_size(bundle / relative)
        if runtime_size <= 0 or bundle_size <= 0 or runtime_size != bundle_size:
            return False
    return True


def runtime_native_revision_matches(runtime: Path) -> bool:
    if not runtime_is_local_cache(runtime):
        return True
    try:
        return runtime_native_revision_path(runtime).read_text(
            encoding="utf-8",
            errors="ignore",
        ).strip() == NATIVE_RUNTIME_REVISION
    except OSError:
        return False


def write_runtime_native_revision(runtime: Path) -> None:
    if not runtime_is_local_cache(runtime):
        return
    marker = runtime_native_revision_path(runtime)
    marker.parent.mkdir(parents=True, exist_ok=True)
    tmp = marker.with_name(f"{marker.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(NATIVE_RUNTIME_REVISION + "\n", encoding="utf-8")
    tmp.replace(marker)


def invalidate_runtime_revision(runtime: Path) -> None:
    if not runtime_is_local_cache(runtime):
        return
    clear_runtime_import_probe(runtime)
    try:
        runtime_native_revision_path(runtime).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def clear_runtime_import_probe(runtime: Path) -> None:
    if not runtime_is_local_cache(runtime):
        return
    try:
        (Path(runtime) / IMPORT_PROBE_FILENAME).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def clear_runtime_bytecode_cache(runtime: Path) -> None:
    for relative in CRITICAL_RUNTIME_FILES:
        source_path = Path(runtime) / relative
        cache_dir = source_path.parent / "__pycache__"
        for pattern in (f"{source_path.stem}.*.pyc", f"{source_path.stem}.pyc"):
            for cached_path in cache_dir.glob(pattern):
                cleanup_job_artifacts(cached_path)


def runtime_is_ready(runtime: Path) -> bool:
    if not get_python_path(runtime).exists():
        return False
    if not runtime_site_packages_dir(runtime).exists():
        return False
    if not runtime_python_home_is_available(runtime):
        return False
    if not runtime_native_payload_is_available(runtime):
        return False
    if not runtime_critical_code_is_available(runtime):
        return False
    if runtime_is_marked_bad(runtime):
        return False
    if not runtime_native_revision_matches(runtime):
        return False
    return runtime_checkpoint_payload_is_available(runtime)


def runtime_has_required_payload(runtime: Path) -> bool:
    return (
        (portable_python_home(runtime) / "python.exe").exists()
        and runtime_site_packages_dir(runtime).exists()
        and (runtime / "indextts").exists()
        and runtime_native_payload_is_available(runtime)
        and runtime_critical_code_is_available(runtime)
        and runtime_checkpoint_payload_is_available(runtime)
    )


def path_is_inside(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def process_id_is_alive(process_id: int) -> bool:
    try:
        process_id = int(process_id or 0)
    except (TypeError, ValueError):
        return False
    if process_id <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.OpenProcess(0x00100000, False, process_id)
            if not handle:
                return False
            try:
                return kernel32.WaitForSingleObject(handle, 0) == 0x00000102
            finally:
                kernel32.CloseHandle(handle)
        except (AttributeError, OSError):
            return False
    try:
        os.kill(process_id, 0)
        return True
    except OSError:
        return False


def terminate_process_id_tree(process_id: int, timeout: float = 3.0) -> bool:
    try:
        process_id = int(process_id or 0)
    except (TypeError, ValueError):
        return True
    if process_id <= 0 or process_id == os.getpid():
        return True
    if not process_id_is_alive(process_id):
        return True
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process_id), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags(),
                timeout=max(float(timeout or 3.0), 1.0),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.kill(process_id, 15)
        except OSError:
            pass
    deadline = time.monotonic() + max(float(timeout or 3.0), 0.5)
    while time.monotonic() < deadline:
        if not process_id_is_alive(process_id):
            return True
        time.sleep(0.05)
    return not process_id_is_alive(process_id)


def clear_local_runtime_cache(target: Path = RUNTIME_ENV_DIR) -> None:
    target = Path(target)
    if not target.exists():
        return
    local_root = RUNTIME_ENV_DIR.parent
    if target.resolve() == local_root.resolve() or not path_is_inside(target, local_root):
        raise RuntimeError(f"声音克隆缓存路径不安全，已拒绝清理：{target}")
    shutil.rmtree(target, ignore_errors=True)


def copy_runtime_to_local(source: Path, target: Path = RUNTIME_ENV_DIR) -> None:
    if not source.exists() or not runtime_has_required_payload(source):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    invalidate_runtime_revision(target)
    ignore = shutil.ignore_patterns(
        ".git",
        ".github",
        "__pycache__",
        "*.pyc",
        "archive",
        "assets",
        "cli_tests",
        "docs",
        "examples",
        "tests",
        "daemon",
        "jobs",
        IMPORT_PROBE_FILENAME,
    )
    try:
        shutil.copytree(source, target, dirs_exist_ok=True, ignore=ignore)
        clear_runtime_bytecode_cache(target)
        repair_portable_runtime(target)
        if not runtime_has_required_payload(target):
            raise RuntimeError("声音克隆运行库复制不完整")
        if runtime_native_payload_fingerprint(source) != runtime_native_payload_fingerprint(target):
            raise RuntimeError("声音克隆运行库复制校验失败")
        write_runtime_native_revision(target)
    except Exception:
        invalidate_runtime_revision(target)
        raise


def sync_acceleration_runtime_from_bundle(source: Path, target: Path) -> None:
    source = Path(source)
    target = Path(target)
    if not runtime_acceleration_payload_is_available(source):
        return
    if runtime_acceleration_payload_signature(source) == runtime_acceleration_payload_signature(target):
        return
    for relative in ACCELERATION_COPY_ENTRIES:
        source_path = source / relative
        target_path = target / relative
        if source_path.is_dir():
            shutil.copytree(
                source_path,
                target_path,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
            continue
        target_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = target_path.with_name(f"{target_path.name}.{uuid.uuid4().hex}.tmp")
        try:
            shutil.copy2(source_path, temporary)
            temporary.replace(target_path)
        finally:
            cleanup_job_artifacts(temporary)


def sync_native_runtime_from_bundle(
    source: Path,
    target: Path = RUNTIME_ENV_DIR,
    force: bool = False,
) -> bool:
    source = Path(source)
    target = Path(target)
    if not runtime_has_required_payload(source):
        return False
    acceleration_needs_sync = (
        runtime_acceleration_payload_is_available(source)
        and runtime_acceleration_payload_signature(source)
        != runtime_acceleration_payload_signature(target)
    )
    needs_sync = (
        force
        or not runtime_native_payload_is_available(target)
        or not runtime_critical_code_is_available(target)
        or not runtime_native_revision_matches(target)
        or not runtime_python_home_is_available(target)
        or runtime_native_payload_fingerprint(source) != runtime_native_payload_fingerprint(target)
        or acceleration_needs_sync
    )
    if not needs_sync:
        clear_runtime_bytecode_cache(target)
        repair_portable_runtime(target)
        return runtime_native_payload_fingerprint(source) == runtime_native_payload_fingerprint(target)

    target.parent.mkdir(parents=True, exist_ok=True)
    invalidate_runtime_revision(target)
    try:
        shutil.copytree(
            portable_python_home(source),
            portable_python_home(target),
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        for relative in (*CRITICAL_SITE_PACKAGE_FILES, *CRITICAL_RUNTIME_FILES):
            source_file = source / relative
            target_file = target / relative
            target_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = target_file.with_name(f"{target_file.name}.{uuid.uuid4().hex}.tmp")
            try:
                shutil.copy2(source_file, temporary)
                temporary.replace(target_file)
            finally:
                try:
                    temporary.unlink()
                except FileNotFoundError:
                    pass
        sync_acceleration_runtime_from_bundle(source, target)
        clear_runtime_bytecode_cache(target)
        repair_portable_runtime(target)
        source_fingerprint = runtime_native_payload_fingerprint(source)
        target_fingerprint = runtime_native_payload_fingerprint(target)
        if not source_fingerprint or source_fingerprint != target_fingerprint:
            return False
        if not runtime_native_payload_is_available(target) or not runtime_critical_code_is_available(target):
            return False
        if acceleration_needs_sync and (
            runtime_acceleration_payload_signature(source)
            != runtime_acceleration_payload_signature(target)
        ):
            return False
        write_runtime_native_revision(target)
        return True
    except Exception:
        invalidate_runtime_revision(target)
        raise


def refresh_local_runtime_from_bundle() -> Path | None:
    for candidate in bundled_runtime_candidates():
        if not runtime_has_required_payload(candidate):
            continue
        try:
            clear_local_runtime_cache(RUNTIME_ENV_DIR)
            copy_runtime_to_local(candidate, RUNTIME_ENV_DIR)
        except (OSError, RuntimeError):
            continue
        if runtime_is_ready(RUNTIME_ENV_DIR):
            return RUNTIME_ENV_DIR
    return None


def ensure_local_runtime_available() -> Path | None:
    # Only repair a complete legacy cache. Fresh installations run directly
    # from the bundled runtime so Boot Camp users do not need a second ~18 GB
    # copy on a small Windows partition.
    if not runtime_checkpoint_payload_is_available(RUNTIME_ENV_DIR):
        return None
    if runtime_is_marked_bad(RUNTIME_ENV_DIR):
        return None
    saw_valid_bundle = False
    for candidate in bundled_runtime_candidates():
        if not runtime_has_required_payload(candidate):
            continue
        saw_valid_bundle = True
        if not runtime_checkpoints_match_bundle(RUNTIME_ENV_DIR, candidate):
            continue
        try:
            sync_native_runtime_from_bundle(candidate, RUNTIME_ENV_DIR)
        except (OSError, RuntimeError):
            continue
        if runtime_is_ready(RUNTIME_ENV_DIR):
            return RUNTIME_ENV_DIR
    if saw_valid_bundle:
        return None
    if runtime_is_ready(RUNTIME_ENV_DIR):
        repair_portable_runtime(RUNTIME_ENV_DIR)
        return RUNTIME_ENV_DIR
    return None


def parse_pyvenv_home(runtime: Path) -> str:
    cfg = runtime / ".venv" / "pyvenv.cfg"
    try:
        for raw_line in cfg.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if line.lower().startswith("home"):
                return line.split("=", 1)[1].strip()
    except OSError:
        return ""
    return ""


def portable_python_home(runtime: Path) -> Path:
    return runtime / PORTABLE_PYTHON_DIRNAME


def runtime_site_packages_dir(runtime: Path) -> Path:
    return runtime / "python310" / "Lib" / "site-packages"


def runtime_python_home_is_available(runtime: Path) -> bool:
    portable_home = portable_python_home(runtime)
    if (portable_home / "python.exe").exists() and (
        (portable_home / "python310.dll").exists()
        or any(portable_home.glob("python3*.dll"))
    ):
        return True
    if os.environ.get("SHUYING_VOICE_CLONE_ALLOW_EXTERNAL_PYTHON", "").strip().lower() not in {
        "1",
        "true",
        "yes",
    }:
        return False
    configured_home = parse_pyvenv_home(runtime)
    if not configured_home:
        return False
    return Path(configured_home).exists()


def repair_portable_runtime(runtime: Path) -> None:
    portable_home = portable_python_home(runtime)
    cfg = runtime / ".venv" / "pyvenv.cfg"
    if (portable_home / "python.exe").exists() and cfg.exists():
        try:
            lines = cfg.read_text(encoding="utf-8", errors="ignore").splitlines()
            patched = []
            has_home = False
            for line in lines:
                if line.strip().lower().startswith("home"):
                    patched.append(f"home = {portable_home}")
                    has_home = True
                else:
                    patched.append(line)
            if not has_home:
                patched.insert(0, f"home = {portable_home}")
            new_text = "\n".join(patched).strip() + "\n"
            if cfg.read_text(encoding="utf-8", errors="ignore") != new_text:
                cfg.write_text(new_text, encoding="utf-8")
        except OSError:
            pass
    pth = runtime / ".venv" / "Lib" / "site-packages" / "_editable_impl_indextts.pth"
    if pth.parent.exists():
        try:
            wanted = str(runtime) + "\n"
            if not pth.exists() or pth.read_text(encoding="utf-8", errors="ignore") != wanted:
                pth.write_text(wanted, encoding="utf-8")
        except OSError:
            pass


def runtime_python_smoke_test(runtime: Path) -> tuple[bool, str]:
    python_path = get_python_path(runtime)
    probe_marker = Path(runtime) / IMPORT_PROBE_FILENAME
    payload_fingerprint = runtime_native_payload_fingerprint(runtime)
    if runtime_is_local_cache(runtime):
        try:
            cached = json.loads(probe_marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            cached = {}
        if (
            cached.get("ok") is True
            and cached.get("native_revision") == NATIVE_RUNTIME_REVISION
            and cached.get("probe_revision") == IMPORT_PROBE_REVISION
            and cached.get("payload_fingerprint") == payload_fingerprint
            and bool(payload_fingerprint)
            and runtime_native_payload_is_available(runtime)
            and runtime_critical_code_is_available(runtime)
        ):
            return True, ""
    if not python_path.exists():
        return False, f"缺少 Python：{python_path}"
    env = build_runtime_python_env(runtime)
    try:
        process = subprocess.run(
            [
                str(python_path),
                "-X",
                "utf8",
                "-c",
                (
                    "import torch; "
                    "from indextts.infer import IndexTTS; "
                    "assert IndexTTS is not None; "
                    "print('ok', torch.__version__)"
                ),
            ],
            cwd=str(runtime),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creation_flags(),
            timeout=180,
            check=False,
        )
    except Exception as error:
        clear_runtime_import_probe(runtime)
        return False, str(error)
    if process.returncode == 0:
        if runtime_is_local_cache(runtime):
            try:
                temporary = probe_marker.with_name(f"{probe_marker.name}.{uuid.uuid4().hex}.tmp")
                temporary.write_text(
                    json.dumps(
                        {
                            "ok": True,
                            "native_revision": NATIVE_RUNTIME_REVISION,
                            "probe_revision": IMPORT_PROBE_REVISION,
                            "payload_fingerprint": payload_fingerprint,
                            "checked_at": time.time(),
                        },
                        ensure_ascii=True,
                    ),
                    encoding="utf-8",
                )
                temporary.replace(probe_marker)
            except OSError:
                pass
        return True, ""
    clear_runtime_import_probe(runtime)
    detail = "\n".join(part for part in (process.stdout, process.stderr) if part).strip()
    return False, detail or f"Python 自检退出码：{process.returncode}"


def bundled_runtime_candidates() -> list[Path]:
    root = project_root()
    candidates: list[Path] = []
    for package_root in _customer_package_root_candidates():
        candidates.extend([
            package_root / "v" / "index-tts",
            package_root / "vc" / "index-tts",
            package_root / "_internal" / "vc" / "index-tts",
        ])
    candidates.extend([
        root / "vc" / "index-tts",
        root / "runtime_local" / "voice_clone_indextts1" / "index-tts",
        modular_paths.runtime_local_dir() / "voice_clone_indextts1" / "index-tts",
        modular_paths.bundle_dir() / "runtime_local" / "voice_clone_indextts1" / "index-tts",
    ])
    unique: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        key = str(candidate).casefold() if os.name == "nt" else str(candidate)
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def bundled_runtime_dir() -> Path:
    for candidate in bundled_runtime_candidates():
        if candidate.exists():
            return candidate
    return bundled_runtime_candidates()[0]


def get_indextts1_root() -> Path:
    configured = (
        os.environ.get("SHUYING_INDEXTTS1_ROOT", "").strip()
        or os.environ.get("SHUYING_FAST_INDEXTTS1_ROOT", "").strip()
        or os.environ.get("SHUYING_VOICE_CLONE_INDEXTTS1_ROOT", "").strip()
    )
    return Path(configured).expanduser() if configured else INDEXTTS1_DEFAULT_ROOT


def get_indextts1_python_path(root: Path | None = None) -> Path:
    runtime = Path(root or get_indextts1_root())
    return runtime / "python310" / "python.exe"


def get_indextts1_ffmpeg_path(root: Path | None = None) -> str:
    runtime = Path(root or get_indextts1_root())
    candidate = runtime / "python310" / "ffmpeg" / "bin" / "ffmpeg.exe"
    if candidate.exists():
        return str(candidate)
    return find_ffmpeg_path()


def python_runner_variants(path: Path) -> tuple[Path, ...]:
    path = Path(path)
    variants = [path]
    if path.suffix.lower() == ".py":
        variants.append(path.with_suffix(".pyc"))
        cache_dir = path.parent / "__pycache__"
        try:
            variants.extend(
                sorted(
                    cache_dir.glob(f"{path.stem}.*.pyc"),
                    key=lambda item: item.stat().st_mtime,
                    reverse=True,
                )
            )
        except OSError:
            pass
    return tuple(variants)


def find_packaged_runner(base: Path, names: tuple[str, ...]) -> Path:
    for name in names:
        for candidate in python_runner_variants(base / name):
            if candidate.is_file() and candidate.suffix.lower() in {".py", ".pyc"}:
                return candidate
    raise FileNotFoundError(f"缺少兼容的声音克隆运行脚本：{base}")


def runner_copy_target(runtime: Path, source: Path) -> Path:
    if Path(source).suffix.lower() == ".pyc":
        return Path(runtime) / str(Path(RUNNER_NAME).with_suffix(".pyc"))
    return Path(runtime) / RUNNER_NAME


def get_indextts1_runner_source() -> Path:
    base = Path(__file__).resolve().parent
    return find_packaged_runner(base, ("indextts1_runner.py", INDEXTTS1_RUNNER_NAME))
    raise FileNotFoundError(f"缺少兼容的声音克隆运行脚本：{base}")


def indextts1_status(root: Path | None = None) -> dict:
    runtime = Path(root or get_indextts1_root())
    python_path = get_indextts1_python_path(runtime)
    missing = []
    for relative, minimum_size in INDEXTTS1_REQUIRED_FILE_MIN_SIZES.items():
        candidate = runtime / relative
        if not file_meets_minimum_size(candidate, minimum_size):
            missing.append(str(candidate))
    return {
        "engine": INDEXTTS1_ENGINE_NAME,
        **VOICE_CLONE_ENGINES[INDEXTTS1_ENGINE_NAME],
        "runtime_dir": str(runtime),
        "model_dir": str(runtime / "checkpoints"),
        "python_path": str(python_path),
        "ffmpeg_path": get_indextts1_ffmpeg_path(runtime),
        "ready": not missing,
        "missing": missing,
    }


def voice_clone_engine_is_auto(value: str | None = None) -> bool:
    return str(value or "").strip().lower() in {
        "",
        "auto",
        "automatic",
        "default",
        "ready",
        "available",
        "best",
    }


def resolve_voice_clone_default_engine(status: dict | None = None, preferred: str | None = None) -> str:
    del status, preferred
    return INDEXTTS1_ENGINE_NAME


def voice_clone_engine_status() -> dict:
    fast_status = indextts1_status()
    return {
        "default": INDEXTTS1_ENGINE_NAME,
        "engines": {INDEXTTS1_ENGINE_NAME: fast_status},
    }


def get_runtime_dir() -> Path:
    override = os.environ.get("SHUYING_VOICE_CLONE_RUNTIME", "").strip()
    if override:
        return Path(override)
    local_runtime = ensure_local_runtime_available()
    if local_runtime is not None:
        return local_runtime
    for candidate in bundled_runtime_candidates():
        if runtime_is_ready(candidate):
            return candidate
    return RUNTIME_ENV_DIR


def get_runner_source() -> Path:
    base = Path(__file__).resolve().parent
    return find_packaged_runner(base, ("indextts1_runner.py", RUNNER_NAME))
    raise FileNotFoundError(f"缺少兼容的声音克隆运行脚本：{base}")


def get_python_path(runtime_dir: Path | None = None) -> Path:
    runtime = runtime_dir or get_runtime_dir()
    portable_python = portable_python_home(runtime) / "python.exe"
    if portable_python.exists():
        return portable_python
    venv_python = runtime / ".venv" / "Scripts" / "python.exe"
    if venv_python.exists():
        return venv_python
    return portable_python


def fast_native_cache_root() -> Path:
    return Path.home() / ".shuying_runtime" / "voice_clone_indextts1" / FAST_NATIVE_CACHE_REVISION


def fast_acceleration_cache_root() -> Path:
    return (
        Path.home()
        / ".shuying_runtime"
        / "voice_clone_indextts1"
        / FAST_ACCELERATION_CACHE_REVISION
    )


def paths_share_volume(first: Path, second: Path) -> bool:
    try:
        first_drive = Path(first).resolve().drive.lower()
        second_drive = Path(second).resolve().drive.lower()
    except OSError:
        return False
    return bool(first_drive and second_drive and first_drive == second_drive)


def acceleration_cache_target(cache_root: Path, runtime_relative: str) -> Path:
    normalized = str(runtime_relative).replace("\\", "/").lstrip("/")
    site_prefix = ".venv/Lib/site-packages/"
    if normalized.startswith(site_prefix):
        return Path(cache_root) / "site-packages" / normalized[len(site_prefix):]
    return Path(cache_root) / normalized


def acceleration_cache_file_manifest(runtime: Path) -> list[dict]:
    runtime = Path(runtime)
    if not runtime_acceleration_payload_is_available(runtime):
        return []
    files: dict[str, dict] = {}
    for entry in ACCELERATION_COPY_ENTRIES:
        source_entry = runtime / entry
        if source_entry.is_file():
            candidates = (source_entry,)
        elif source_entry.is_dir():
            candidates = source_entry.rglob("*")
        else:
            continue
        for source in candidates:
            if not source.is_file():
                continue
            if "__pycache__" in source.parts or source.suffix.lower() in {".pyc", ".pyo"}:
                continue
            try:
                stat = source.stat()
                relative = source.relative_to(runtime).as_posix()
            except (OSError, ValueError):
                continue
            target = acceleration_cache_target(Path("."), relative)
            files[relative] = {
                "relative": relative,
                "target_relative": target.as_posix().lstrip("./"),
                "size": stat.st_size,
            }
    return [files[key] for key in sorted(files)]


def fast_acceleration_cache_if_ready(runtime: Path) -> Path | None:
    runtime = Path(runtime)
    if not runtime_acceleration_payload_is_available(runtime):
        return None
    cache_root = fast_acceleration_cache_root()
    marker_path = cache_root / "manifest.json"
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if marker.get("revision") != FAST_ACCELERATION_CACHE_REVISION:
        return None
    if marker.get("runtime") != str(runtime.resolve()):
        return None
    if marker.get("payload_signature") != runtime_acceleration_payload_signature(runtime):
        return None
    files = marker.get("files")
    if not isinstance(files, list) or not files:
        return None
    for item in files:
        if not isinstance(item, dict):
            return None
        relative = str(item.get("target_relative") or "")
        try:
            size = int(item.get("size"))
        except (TypeError, ValueError):
            return None
        if not relative or safe_file_size(cache_root / relative) != size:
            return None
    site_packages = cache_root / "site-packages"
    if not site_packages.is_dir():
        return None
    return site_packages


def prepare_fast_acceleration_cache(runtime: Path, progress_callback=None) -> Path | None:
    runtime = Path(runtime)
    if not runtime_acceleration_payload_is_available(runtime):
        return None
    cache_root = fast_acceleration_cache_root()
    if paths_share_volume(runtime, cache_root):
        return None
    with FAST_ACCELERATION_CACHE_LOCK:
        ready = fast_acceleration_cache_if_ready(runtime)
        if ready is not None:
            return ready
        manifest = acceleration_cache_file_manifest(runtime)
        if not manifest:
            return None
        bytes_to_copy = sum(
            int(item["size"])
            for item in manifest
            if safe_file_size(cache_root / item["target_relative"]) != int(item["size"])
        )
        try:
            cache_root.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(cache_root).free < bytes_to_copy + 512 * 1024 * 1024:
                return None
        except OSError:
            return None

        marker_path = cache_root / "manifest.json"
        cleanup_job_artifacts(marker_path)
        copied_bytes = 0
        last_progress = -1
        for item in manifest:
            source = runtime / item["relative"]
            target = cache_root / item["target_relative"]
            expected_size = int(item["size"])
            if safe_file_size(target) == expected_size:
                continue
            if progress_callback and bytes_to_copy:
                progress = int(copied_bytes * 100 / bytes_to_copy)
                if progress != last_progress:
                    try:
                        progress_callback(
                            "\u6b63\u5728\u9996\u6b21\u51c6\u5907\u58f0\u97f3\u514b\u9686\u9ad8\u901f\u52a0\u901f\u5e93"
                            f" {progress}%"
                        )
                    except Exception:
                        pass
                    last_progress = progress
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
            try:
                shutil.copy2(source, temporary)
                if safe_file_size(temporary) != expected_size:
                    raise RuntimeError(f"声音克隆高速加速库复制不完整：{source.name}")
                temporary.replace(target)
            except (OSError, RuntimeError):
                cleanup_job_artifacts(temporary)
                return None
            copied_bytes += expected_size

        marker = {
            "revision": FAST_ACCELERATION_CACHE_REVISION,
            "runtime": str(runtime.resolve()),
            "payload_signature": runtime_acceleration_payload_signature(runtime),
            "files": manifest,
        }
        temporary_marker = marker_path.with_name(f"{marker_path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary_marker.write_text(
                json.dumps(marker, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary_marker.replace(marker_path)
        except OSError:
            cleanup_job_artifacts(temporary_marker)
            return None
        ready = fast_acceleration_cache_if_ready(runtime)
        if ready is not None and progress_callback:
            try:
                progress_callback("声音克隆高速加速库已准备完成")
            except Exception:
                pass
        return ready


def native_dll_source_groups(runtime: Path) -> tuple[tuple[str, Path], ...]:
    site_packages = runtime_site_packages_dir(runtime)
    return (
        ("torch", site_packages / "torch" / "lib"),
        ("torchaudio", site_packages / "torchaudio" / "lib"),
        ("kaldifst-bin", site_packages / "kaldifst" / "bin"),
        ("kaldifst-lib", site_packages / "kaldifst" / "lib"),
        ("python", portable_python_home(runtime)),
    )


def native_dll_manifest(runtime: Path) -> list[dict]:
    manifest = []
    for group, source_dir in native_dll_source_groups(runtime):
        if not source_dir.is_dir():
            continue
        for source in sorted(source_dir.glob("*.dll"), key=lambda path: path.name.lower()):
            try:
                stat = source.stat()
            except OSError:
                continue
            manifest.append(
                {
                    "group": group,
                    "name": source.name,
                    "source": str(source),
                    "size": stat.st_size,
                    "mtime_ns": stat.st_mtime_ns,
                }
            )
    return manifest


def write_fast_torch_shadow_package(runtime: Path, cache_root: Path) -> Path | None:
    source_init = runtime_site_packages_dir(runtime) / "torch" / "__init__.py"
    shadow_root = Path(cache_root) / "shadow"
    target_init = shadow_root / "torch" / "__init__.py"
    try:
        source_text = source_init.read_text(encoding="utf-8")
    except OSError:
        return None
    needle = '        th_dll_path = os.path.join(os.path.dirname(__file__), "lib")'
    if needle not in source_text:
        return None
    bootstrap = (
        "\nimport os as _shuying_bootstrap_os\n"
        "_shuying_original_torch = _shuying_bootstrap_os.environ.get(\"SHUYING_ORIGINAL_TORCH_PACKAGE\", \"\")\n"
        "if _shuying_original_torch and _shuying_original_torch not in __path__:\n"
        "    __path__.append(_shuying_original_torch)\n\n"
    )
    insertion_point = source_text.find("import builtins")
    if insertion_point < 0:
        return None
    patched = source_text[:insertion_point] + bootstrap + source_text[insertion_point:]
    patched = patched.replace(
        needle,
        '        th_dll_path = os.environ.get("SHUYING_TORCH_DLL_DIR") or os.path.join(os.path.dirname(__file__), "lib")',
        1,
    )
    eager_dll_scan = '        dlls = glob.glob(os.path.join(th_dll_path, "*.dll"))'
    lazy_dll_scan = (
        "        _shuying_core_dll_names = (\n"
        "            \"c10.dll\",\n"
        "            \"torch_cpu.dll\",\n"
        "            \"torch_python.dll\",\n"
        "            \"c10_cuda.dll\",\n"
        "            \"torch_cuda.dll\",\n"
        "        )\n"
        "        dlls = [\n"
        "            os.path.join(th_dll_path, name)\n"
        "            for name in _shuying_core_dll_names\n"
        "            if os.path.exists(os.path.join(th_dll_path, name))\n"
        "        ]"
    )
    if eager_dll_scan not in patched:
        return None
    patched = patched.replace(eager_dll_scan, lazy_dll_scan, 1)
    temporary = None
    try:
        target_init.parent.mkdir(parents=True, exist_ok=True)
        temporary = target_init.with_name(f"{target_init.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_text(patched, encoding="utf-8")
        temporary.replace(target_init)
    except OSError:
        if temporary is not None:
            cleanup_job_artifacts(temporary)
        return None
    return shadow_root


def prepare_fast_native_dll_cache(runtime: Path, progress_callback=None) -> list[Path]:
    runtime = Path(runtime)
    cache_root = fast_native_cache_root()
    try:
        runtime_drive = runtime.resolve().drive.lower()
        cache_drive = cache_root.parent.resolve().drive.lower()
    except OSError:
        return []
    same_volume = bool(runtime_drive and cache_drive and runtime_drive == cache_drive)

    manifest = native_dll_manifest(runtime)
    if not manifest:
        return []
    total_size = sum(int(item["size"]) for item in manifest)
    try:
        cache_root.mkdir(parents=True, exist_ok=True)
        free_space = shutil.disk_usage(cache_root).free
    except OSError:
        return []
    required_free = 512 * 1024 * 1024 if same_volume else total_size + 2 * 1024 * 1024 * 1024
    if free_space < required_free:
        return []

    marker_path = cache_root / "manifest.json"
    expected_marker = {
        "revision": FAST_NATIVE_CACHE_REVISION,
        "shadow_revision": "torch-dll-redirect-v2",
        "runtime": str(runtime.resolve()),
        "files": [
            {
                "group": item["group"],
                "name": item["name"],
                "size": item["size"],
                "mtime_ns": item["mtime_ns"],
            }
            for item in manifest
        ],
    }
    try:
        current_marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        current_marker = {}

    cache_dirs = [cache_root / group for group, _source in native_dll_source_groups(runtime)]
    cache_ready = current_marker == expected_marker
    if cache_ready:
        for item in manifest:
            target = cache_root / item["group"] / item["name"]
            if safe_file_size(target) != int(item["size"]):
                cache_ready = False
                break
    if cache_ready:
        shadow_root = write_fast_torch_shadow_package(runtime, cache_root)
        if shadow_root is None:
            return []
        return [path for path in cache_dirs if path.is_dir()]

    copied = 0
    for item in manifest:
        source = Path(item["source"])
        target = cache_root / item["group"] / item["name"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if safe_file_size(target) == int(item["size"]):
            copied += 1
            continue
        if progress_callback:
            try:
                progress_callback(f"正在准备声音克隆高速运行库 {copied + 1}/{len(manifest)}")
            except Exception:
                pass
        temporary = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            if same_volume:
                try:
                    os.link(source, temporary)
                except OSError:
                    shutil.copyfile(source, temporary)
            else:
                shutil.copyfile(source, temporary)
            if safe_file_size(temporary) != int(item["size"]):
                raise RuntimeError(f"声音克隆高速运行库复制不完整：{source.name}")
            temporary.replace(target)
        except (OSError, RuntimeError):
            cleanup_job_artifacts(temporary)
            return []
        copied += 1

    shadow_root = write_fast_torch_shadow_package(runtime, cache_root)
    if shadow_root is None:
        return []
    temporary_marker = marker_path.with_name(f"{marker_path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary_marker.write_text(
            json.dumps(expected_marker, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary_marker.replace(marker_path)
    except OSError:
        cleanup_job_artifacts(temporary_marker)
        return []
    return [path for path in cache_dirs if path.is_dir()]


def checkpoint_file_manifest(runtime: Path) -> list[dict]:
    source_root = Path(runtime) / "checkpoints"
    manifest = []
    if not source_root.is_dir():
        return manifest
    for source in sorted(source_root.rglob("*"), key=lambda path: str(path).lower()):
        if not source.is_file():
            continue
        try:
            stat = source.stat()
            relative = source.relative_to(source_root)
        except (OSError, ValueError):
            continue
        manifest.append(
            {
                "relative": relative.as_posix(),
                "source": str(source),
                "size": stat.st_size,
                "mtime_ns": stat.st_mtime_ns,
            }
        )
    return manifest


def prepare_fast_checkpoint_cache(
    runtime: Path,
    progress_callback=None,
    populate: bool = True,
) -> Path | None:
    runtime = Path(runtime)
    cache_root = fast_native_cache_root() / "checkpoints"
    try:
        runtime_drive = runtime.resolve().drive.lower()
        cache_drive = cache_root.parent.resolve().drive.lower()
    except OSError:
        return None
    if runtime_drive and cache_drive and runtime_drive == cache_drive:
        return None

    manifest = checkpoint_file_manifest(runtime)
    if not manifest:
        return None
    total_size = sum(int(item["size"]) for item in manifest)
    try:
        cache_root.mkdir(parents=True, exist_ok=True)
        free_space = shutil.disk_usage(cache_root).free
    except OSError:
        return None
    if free_space < total_size + 4 * 1024 * 1024 * 1024:
        return None

    marker_path = cache_root.parent / "checkpoints_manifest.json"
    expected_marker = {
        "revision": FAST_NATIVE_CACHE_REVISION,
        "runtime": str(runtime.resolve()),
        "files": [
            {
                "relative": item["relative"],
                "size": item["size"],
                "mtime_ns": item["mtime_ns"],
            }
            for item in manifest
        ],
    }
    try:
        current_marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        current_marker = {}
    cache_ready = current_marker == expected_marker
    if cache_ready:
        for item in manifest:
            if safe_file_size(cache_root / Path(item["relative"])) != int(item["size"]):
                cache_ready = False
                break
    if cache_ready and runtime_checkpoint_payload_is_available(cache_root.parent):
        return cache_root
    if not populate:
        return None

    copied = 0
    for item in manifest:
        source = Path(item["source"])
        target = cache_root / Path(item["relative"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if safe_file_size(target) == int(item["size"]):
            copied += 1
            continue
        if progress_callback:
            try:
                progress_callback(f"正在准备声音克隆高速模型 {copied + 1}/{len(manifest)}")
            except Exception:
                pass
        temporary = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            shutil.copyfile(source, temporary)
            if safe_file_size(temporary) != int(item["size"]):
                raise RuntimeError(f"声音克隆高速模型复制不完整：{source.name}")
            temporary.replace(target)
        except (OSError, RuntimeError):
            cleanup_job_artifacts(temporary)
            return None
        copied += 1

    temporary_marker = marker_path.with_name(f"{marker_path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary_marker.write_text(
            json.dumps(expected_marker, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary_marker.replace(marker_path)
    except OSError:
        cleanup_job_artifacts(temporary_marker)
        return None
    if not runtime_checkpoint_payload_is_available(cache_root.parent):
        return None
    return cache_root


def fast_python_module_cache_if_ready(runtime: Path) -> tuple[Path, Path] | None:
    cache_root = fast_native_cache_root() / "modules"
    marker_path = cache_root / "manifest.json"
    try:
        marker = json.loads(marker_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if marker != {
        "revision": FAST_NATIVE_CACHE_REVISION,
        "runtime": str(Path(runtime).resolve()),
    }:
        return None
    runtime_root = cache_root / "runtime"
    site_packages = cache_root / "site-packages"
    required = (
        runtime_root / "indextts" / "infer.py",
        site_packages / "torch" / "__init__.py",
        site_packages / "numpy" / "__init__.py",
        site_packages / "scipy" / "__init__.py",
        site_packages / "transformers" / "__init__.py",
    )
    if not all(file_meets_minimum_size(path, 32) for path in required):
        return None
    return runtime_root, site_packages


def prepare_fast_python_module_cache(runtime: Path) -> tuple[Path, Path] | None:
    runtime = Path(runtime)
    cache_root = fast_native_cache_root() / "modules"
    try:
        runtime_drive = runtime.resolve().drive.lower()
        cache_drive = cache_root.parent.resolve().drive.lower()
    except OSError:
        return None
    if runtime_drive and cache_drive and runtime_drive == cache_drive:
        return None
    ready = fast_python_module_cache_if_ready(runtime)
    if ready is not None:
        return ready
    try:
        cache_root.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(cache_root).free < 3 * 1024 * 1024 * 1024:
            return None
    except OSError:
        return None

    source_site_packages = runtime_site_packages_dir(runtime)
    source_indextts = runtime / "indextts"
    target_runtime = cache_root / "runtime"
    target_site_packages = cache_root / "site-packages"
    target_indextts = target_runtime / "indextts"

    def ignore_runtime_noise(directory, names):
        directory_path = Path(directory)
        ignored = {
            name
            for name in names
            if name in {"__pycache__", ".git", ".github"}
            or name.endswith((".pyc", ".pyo", ".lib"))
            or (
                directory_path.name.lower() == "torch"
                and name.lower() == "lib"
            )
            or (
                directory_path == source_site_packages
                and name in ACCELERATION_SITE_PACKAGE_NAMES
            )
        }
        return ignored

    try:
        shutil.copytree(
            source_site_packages,
            target_site_packages,
            dirs_exist_ok=True,
            ignore=ignore_runtime_noise,
        )
        shutil.copytree(
            source_indextts,
            target_indextts,
            dirs_exist_ok=True,
            ignore=ignore_runtime_noise,
        )
    except OSError:
        return None

    marker = {
        "revision": FAST_NATIVE_CACHE_REVISION,
        "runtime": str(runtime.resolve()),
    }
    marker_path = cache_root / "manifest.json"
    temporary = marker_path.with_name(f"{marker_path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(marker, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(marker_path)
    except OSError:
        cleanup_job_artifacts(temporary)
        return None
    return fast_python_module_cache_if_ready(runtime)


def build_runtime_python_env(
    runtime: Path,
    base_env: dict | None = None,
    fast_dll_dirs: list[Path] | tuple[Path, ...] | None = None,
    fast_checkpoint_dir: Path | None = None,
    fast_module_dirs: tuple[Path, Path] | None = None,
    fast_acceleration_site_packages: Path | None = None,
) -> dict:
    env = dict(base_env or os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env["PYTHONNOUSERSITE"] = "1"
    env.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"
    env["HF_DATASETS_OFFLINE"] = "1"
    env["MODELSCOPE_OFFLINE"] = "1"
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    env.setdefault("CUDA_MODULE_LOADING", "LAZY")
    env.setdefault(
        "PYTORCH_CUDA_ALLOC_CONF",
        "expandable_segments:True,garbage_collection_threshold:0.8,max_split_size_mb:64",
    )
    env.pop("PYTHONHOME", None)
    site_packages = runtime_site_packages_dir(runtime)
    python_home = portable_python_home(runtime)
    acceleration_available = runtime_acceleration_payload_is_available(runtime)
    # Customer-facing startup has to finish quickly. When the packaged
    # acceleration payload is present, let the runner decide by real CUDA
    # capability/VRAM checks instead of leaving the fast path opt-in only.
    env.setdefault("SHUYING_TTS_FLASH_ATTENTION", "1" if acceleration_available else "0")
    env.setdefault("SHUYING_TTS_DEEPSPEED", "0")
    env.setdefault("SHUYING_TTS_TF32", "1")
    env.setdefault("SHUYING_TTS_FLASH_MIN_VRAM_GB", "11")
    env.setdefault("SHUYING_TTS_LOW_VRAM_GB", "6")
    env.setdefault("SHUYING_TTS_CUDNN_BENCHMARK", "0")
    default_cpu_threads = str(max(2, min(int(os.cpu_count() or 4), 4)))
    env.setdefault("SHUYING_TTS_CPU_THREADS", default_cpu_threads)
    env.setdefault("OMP_NUM_THREADS", env["SHUYING_TTS_CPU_THREADS"])
    env.setdefault("MKL_NUM_THREADS", env["SHUYING_TTS_CPU_THREADS"])
    env.setdefault("OPENBLAS_NUM_THREADS", env["SHUYING_TTS_CPU_THREADS"])
    env.setdefault("NUMEXPR_NUM_THREADS", env["SHUYING_TTS_CPU_THREADS"])
    env.setdefault("OMP_WAIT_POLICY", "PASSIVE")
    env.setdefault("KMP_BLOCKTIME", "0")
    env.setdefault("SHUYING_TTS_FORCE_CPU", "0")
    env.setdefault("SHUYING_TTS_FORCE_CUDA", "0")
    acceleration_site_packages = None
    if fast_acceleration_site_packages is not None:
        candidate = Path(fast_acceleration_site_packages)
        if candidate.is_dir():
            acceleration_site_packages = candidate
    if acceleration_available:
        acceleration_package_root = acceleration_site_packages or site_packages
        tinycc = acceleration_package_root / "triton" / "runtime" / "tcc" / "tcc.exe"
        env.setdefault("CC", str(tinycc))
        env.setdefault(
            "TRITON_CACHE_DIR",
            str(RUNTIME_ENV_DIR.parent / "triton_cache"),
        )
    fast_dll_dirs = list(fast_dll_dirs or ())
    python_paths = []
    if acceleration_site_packages is not None:
        python_paths.append(str(acceleration_site_packages))
    if fast_dll_dirs:
        cache_root = Path(fast_dll_dirs[0]).parent
        shadow_root = cache_root / "shadow"
        if shadow_root.is_dir():
            python_paths.append(str(shadow_root))
            env["SHUYING_TORCH_DLL_DIR"] = str(cache_root / "torch")
            original_torch_root = site_packages / "torch"
            if fast_module_dirs is not None:
                cached_torch_root = Path(fast_module_dirs[1]) / "torch"
                if cached_torch_root.is_dir():
                    original_torch_root = cached_torch_root
            env["SHUYING_ORIGINAL_TORCH_PACKAGE"] = str(original_torch_root)
    if fast_checkpoint_dir is not None and Path(fast_checkpoint_dir).is_dir():
        env["SHUYING_TTS_CHECKPOINTS_DIR"] = str(fast_checkpoint_dir)
    if fast_module_dirs is not None:
        fast_runtime_root, fast_site_packages = fast_module_dirs
        if Path(fast_runtime_root).is_dir():
            python_paths.append(str(fast_runtime_root))
        if Path(fast_site_packages).is_dir():
            python_paths.append(str(fast_site_packages))
    python_paths.append(str(runtime))
    if site_packages.exists():
        python_paths.append(str(site_packages))
    env["PYTHONPATH"] = os.pathsep.join(python_paths)
    path_entries = [
        *fast_dll_dirs,
        *(
            (
                acceleration_site_packages,
                acceleration_site_packages / "triton" / "_C",
                acceleration_site_packages / "triton" / "runtime" / "tcc",
                acceleration_site_packages / "triton" / "backends" / "nvidia" / "bin",
            )
            if acceleration_site_packages is not None
            else ()
        ),
        python_home,
        python_home / "DLLs",
        python_home / "Scripts",
        site_packages,
        site_packages / "kaldifst" / "bin",
        site_packages / "kaldifst" / "lib",
        site_packages / "torch" / "lib",
    ]
    venv_scripts = runtime / ".venv" / "Scripts"
    if venv_scripts.exists():
        path_entries.append(venv_scripts)
    normalized_entries = []
    seen_entries = set()
    for entry in path_entries:
        if not Path(entry).exists():
            continue
        text = str(entry)
        key = os.path.normcase(os.path.normpath(text))
        if key in seen_entries:
            continue
        seen_entries.add(key)
        normalized_entries.append(text)
    if env.get("PATH"):
        normalized_entries.append(env["PATH"])
    env["PATH"] = os.pathsep.join(normalized_entries)
    return env


def find_ffmpeg_path() -> str:
    for env_name in ("SHUYING_FFMPEG_PATH", "FFMPEG_PATH"):
        configured = os.environ.get(env_name, "").strip()
        if configured and Path(configured).exists():
            return str(Path(configured))
    candidates = [
        modular_paths.runtime_resources_dir() / "extra_resources" / "ffmpeg" / "ffmpeg.exe",
        project_root() / "runtime_local" / "resources" / "extra_resources" / "ffmpeg" / "ffmpeg.exe",
        project_root() / "runtime_local" / "extra_resources" / "ffmpeg" / "ffmpeg.exe",
        project_root() / "extra_resources" / "ffmpeg" / "ffmpeg.exe",
        project_root() / "vendor" / "ffmpeg" / "bin" / "ffmpeg.exe",
        Path.cwd() / "extra_resources" / "ffmpeg" / "ffmpeg.exe",
        bundled_runtime_dir().parents[1] / "ffmpeg" / "ffmpeg.exe",
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    found = shutil.which("ffmpeg")
    return found or ""


def creation_flags() -> int:
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0


def copy_runner(runtime_dir: Path | None = None) -> Path:
    runtime = runtime_dir or get_runtime_dir()
    source = get_runner_source()
    try:
        runtime.mkdir(parents=True, exist_ok=True)
        target = runner_copy_target(runtime, source)
        source_hash = file_sha256(source)
        target_hash = file_sha256(target) if target.exists() else ""
        if not source_hash:
            raise RuntimeError(f"无法读取声音克隆运行脚本：{source}")
        if source_hash != target_hash:
            temporary = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
            try:
                shutil.copy2(source, temporary)
                if file_sha256(temporary) != source_hash:
                    raise RuntimeError("声音克隆运行脚本复制校验失败")
                temporary.replace(target)
            finally:
                try:
                    temporary.unlink()
                except FileNotFoundError:
                    pass
        return target
    except OSError:
        if source.exists():
            return source
        raise


def runtime_status(runtime_dir: Path | None = None) -> dict:
    runtime = runtime_dir or get_runtime_dir()
    repair_portable_runtime(runtime)
    python_path = get_python_path(runtime)
    missing = []
    if not python_path.exists():
        missing.append(str(python_path))
    site_packages = runtime_site_packages_dir(runtime)
    if not site_packages.exists():
        missing.append(str(site_packages))
    if not runtime_python_home_is_available(runtime):
        portable_home = portable_python_home(runtime)
        configured_home = parse_pyvenv_home(runtime)
        missing.append(
            "Python 基础运行时不可用："
            f"portable={portable_home}; pyvenv_home={configured_home or '未配置'}"
        )
    for relative, minimum_size in REQUIRED_NATIVE_FILE_MIN_SIZES.items():
        path = runtime / relative
        if not file_meets_minimum_size(path, minimum_size):
            actual_size = safe_file_size(path)
            missing.append(f"{path}（文件不完整：{actual_size} / 至少 {minimum_size} 字节）")
    for relative, minimum_size in CRITICAL_RUNTIME_FILE_MIN_SIZES.items():
        path = runtime / relative
        if not file_meets_minimum_size(path, minimum_size):
            actual_size = safe_file_size(path)
            missing.append(f"{path}（运行时代码不完整：{actual_size} / 至少 {minimum_size} 字节）")
    if not runtime_native_revision_matches(runtime):
        missing.append(str(runtime_native_revision_path(runtime)))
    if runtime_is_marked_bad(runtime):
        missing.append(f"{runtime_bad_marker_path(runtime)}（本地缓存已标记为异常，将改用安装包 Runtime）")
    for relative, minimum_size in REQUIRED_CHECKPOINT_MIN_SIZES.items():
        path = runtime / relative
        if not file_meets_minimum_size(path, minimum_size):
            actual_size = safe_file_size(path)
            missing.append(f"{path}（模型不完整：{actual_size} / 至少 {minimum_size} 字节）")
    return {
        "runtime_dir": str(runtime),
        "python_path": str(python_path),
        "site_packages": str(site_packages),
        "python_home": str(portable_python_home(runtime) if (portable_python_home(runtime) / "python.exe").exists() else parse_pyvenv_home(runtime)),
        "native_revision": NATIVE_RUNTIME_REVISION,
        "ready": not missing,
        "missing": missing,
        "ffmpeg_path": find_ffmpeg_path(),
    }


def ensure_ready(validate_imports: bool = True) -> dict:
    status = runtime_status()
    if not status["ready"]:
        missing_preview = "\n".join(status["missing"][:5])
        raise RuntimeError(
            "声音克隆后台未就绪，请确认模型和运行环境已安装。\n"
            f"运行目录：{status['runtime_dir']}\n"
            f"缺少：\n{missing_preview}"
        )
    runtime = Path(status["runtime_dir"])
    repair_portable_runtime(runtime)
    if not validate_imports:
        copy_runner(runtime)
        return status
    ok, detail = runtime_python_smoke_test(runtime)
    if not ok and runtime_is_local_cache(runtime):
        for candidate in bundled_runtime_candidates():
            if not runtime_has_required_payload(candidate):
                continue
            try:
                sync_native_runtime_from_bundle(
                    candidate,
                    RUNTIME_ENV_DIR,
                    force=True,
                )
            except (OSError, RuntimeError):
                continue
            status = runtime_status(RUNTIME_ENV_DIR)
            if not status["ready"]:
                continue
            runtime = Path(status["runtime_dir"])
            ok, detail = runtime_python_smoke_test(runtime)
            break
    if not ok:
        # A damaged legacy AppData cache must never force an 18+ GB rebuild.
        # Fall back to the read-only bundled runtime after validating its real
        # native import chain.
        for candidate in bundled_runtime_candidates():
            if runtime_is_local_cache(candidate) or not runtime_has_required_payload(candidate):
                continue
            repair_portable_runtime(candidate)
            candidate_ok, candidate_detail = runtime_python_smoke_test(candidate)
            if candidate_ok:
                runtime = candidate
                status = runtime_status(candidate)
                ok, detail = True, ""
                break
            if not detail:
                detail = candidate_detail
    if not ok:
        raise RuntimeError(
            "声音克隆运行环境启动失败。\n"
            f"运行目录：{runtime}\n"
            f"Python：{status['python_path']}\n"
            f"原因：{detail[:1200]}"
        )
    copy_runner(runtime)
    return status


def make_job_dir(mode: str) -> Path:
    stamp = time.strftime("%y%m%d_%H%M%S")
    safe_mode = "".join(character for character in str(mode or "generate") if character.isalnum() or character in "-_")
    safe_mode = safe_mode[:8] or "generate"
    base = voice_clone_work_root() / "jobs" / f"{safe_mode}_{stamp}_{uuid.uuid4().hex[:8]}"
    base.mkdir(parents=True, exist_ok=True)
    return base


def prepare_voice_clone_tts_request(request: dict) -> dict:
    request = dict(request)
    request["engine"] = INDEXTTS1_ENGINE_NAME
    text = clean_voice_clone_tts_text(request.get("text") or "")
    if str(request.get("mode") or "").lower() == "preview" and len(text) > 180:
        text = text[:180]
    request["text"] = text
    if isinstance(request.get("text_segments"), list):
        return request

    request.pop("text_segments", None)
    request.pop("text_pause_plan", None)
    plan = build_voice_clone_tts_plan(text)
    segments = plan.get("segments")
    if segments:
        request["text_segments"] = segments
        request["text_pause_plan"] = {
            "version": plan.get("version"),
            "text": str(plan.get("text") or text),
            "uses_cjk": bool(plan.get("uses_cjk")),
            "segment_count": len(segments),
        }
    return request


def job_timeout_for_request(request: dict) -> float:
    configured = request.get("timeout_seconds")
    if configured is not None:
        try:
            return max(1.0, min(float(configured), float(MAX_JOB_TIMEOUT_SECONDS)))
        except (TypeError, ValueError):
            pass
    if str(request.get("mode") or "").lower() == "preview":
        return float(PREVIEW_TIMEOUT_SECONDS)
    text_length = len(str(request.get("text") or ""))
    # The bundled voice clone engine can be dramatically slower without CUDA (for example on an
    # Intel Mac running Windows through Boot Camp).  Keep a generous total
    # wall-clock budget so a healthy but slow CPU movie job is not killed by
    # the timeout that was originally sized for a desktop GPU.
    adaptive = max(
        float(JOB_TIMEOUT_SECONDS),
        float(text_length * JOB_TIMEOUT_SECONDS_PER_CHARACTER),
    )
    return min(adaptive, float(MAX_JOB_TIMEOUT_SECONDS))


def job_progress_timeout_for_request(request: dict, total_timeout: float | None = None) -> float:
    if total_timeout is None:
        total_timeout = job_timeout_for_request(request)
    total_timeout = max(1.0, min(float(total_timeout), float(MAX_JOB_TIMEOUT_SECONDS)))
    configured = request.get("progress_timeout_seconds")
    if configured is not None:
        try:
            return max(1.0, min(float(configured), total_timeout))
        except (TypeError, ValueError):
            pass
    if str(request.get("mode") or "").lower() == "preview":
        return min(float(PREVIEW_TIMEOUT_SECONDS), total_timeout)
    return min(float(JOB_PROGRESS_TIMEOUT_SECONDS), total_timeout)


def format_timeout_seconds(seconds: float) -> str:
    seconds = max(1, int(round(float(seconds or 0))))
    if seconds < 60:
        return f"{seconds} 秒"
    minutes = seconds / 60.0
    if minutes < 60:
        text = f"{minutes:.1f}".rstrip("0").rstrip(".")
        return f"{text} 分钟"
    hours = minutes / 60.0
    text = f"{hours:.1f}".rstrip("0").rstrip(".")
    return f"{text} 小时"


def runtime_failure_should_use_bundle(message: str) -> bool:
    detail = str(message or "")
    lowered = detail.lower()
    if any(token in lowered for token in ("out of memory", "cuda out", "1455", "page file", "页面文件", "内存不足")):
        return False
    corruption_tokens = (
        "pytorchstreamreader",
        "failed finding central directory",
        "unexpected eof",
        "invalidheader",
        "safetensor",
        "pickle",
        "size mismatch",
        "no such file",
        "file not found",
        "cannot open",
        "dll load failed",
        "winerror 126",
        "winerror 193",
        "_kaldifst",
        "error(s) in loading state_dict",
        "checkpoint is corrupted",
    )
    if any(token in lowered for token in corruption_tokens):
        return True
    return "文件" in detail and any(token in detail for token in ("损坏", "不完整", "找不到", "无法打开"))


def nearest_existing_parent(path: Path) -> Path:
    candidate = Path(path)
    while not candidate.exists() and candidate != candidate.parent:
        candidate = candidate.parent
    return candidate


def ensure_voice_clone_disk_capacity(request: dict) -> None:
    text_length = len(str(request.get("text") or ""))
    estimated_seconds = max(10.0, text_length / 3.5)
    # 22.05 kHz mono PCM plus chunk/atomic-output overhead and a safety margin.
    required_bytes = max(512 * 1024 * 1024, int(estimated_seconds * 44100 * 4 + 256 * 1024 * 1024))
    locations = {nearest_existing_parent(voice_clone_work_root())}
    output_value = str(request.get("output_path") or "").strip()
    if output_value:
        locations.add(nearest_existing_parent(Path(output_value).parent))
    for location in locations:
        try:
            free_bytes = shutil.disk_usage(location).free
        except OSError:
            continue
        if free_bytes < required_bytes:
            raise RuntimeError(
                "声音克隆可用磁盘空间不足。"
                f"需要至少约 {required_bytes / (1024 ** 3):.1f} GB，"
                f"当前位置仅剩 {free_bytes / (1024 ** 3):.1f} GB：{location}。"
                "请先清理 Windows 分区空间；电影工程和已有音频尚未被修改。"
            )


def cleanup_stale_voice_clone_work(max_age_seconds: float = 7 * 24 * 60 * 60) -> None:
    root = voice_clone_work_root()
    cutoff = time.time() - max_age_seconds
    candidates = []
    jobs_root = root / "jobs"
    if jobs_root.is_dir():
        candidates.extend(path for path in jobs_root.iterdir() if path.is_dir())
    outputs_root = root / "outputs"
    if outputs_root.is_dir():
        candidates.extend(outputs_root.glob(".*.partial.wav"))
        candidates.extend(outputs_root.glob(".*.partial.speed.wav"))
    daemon_root = root / "daemon"
    if daemon_root.is_dir():
        candidates.extend(path for path in daemon_root.iterdir() if path.is_dir())
    for path in candidates:
        try:
            if path.stat().st_mtime < cutoff:
                cleanup_job_artifacts(path)
        except OSError:
            continue


def cleanup_orphan_voice_clone_daemons() -> int:
    daemon_root = voice_clone_work_root() / "daemon"
    if not daemon_root.is_dir():
        return 0
    killed = 0
    try:
        daemon_dirs = [path for path in daemon_root.iterdir() if path.is_dir()]
    except OSError:
        daemon_dirs = []
    for daemon_dir in daemon_dirs:
        payload = {}
        for marker_name in ("state.json", "ready.json", "fatal.json"):
            marker = daemon_dir / marker_name
            try:
                payload = json.loads(marker.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if payload:
                break
        daemon_pid = payload.get("pid")
        parent_pid = payload.get("parent_pid")
        if daemon_pid and process_id_is_alive(daemon_pid) and not process_id_is_alive(parent_pid):
            if terminate_process_id_tree(int(daemon_pid), timeout=3.0):
                killed += 1
        try:
            if not daemon_pid or not process_id_is_alive(daemon_pid):
                cleanup_job_artifacts(daemon_dir)
        except Exception:
            pass
    owner_path = daemon_root / "tts.owner.json"
    owner = {}
    try:
        owner = json.loads(owner_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        owner = {}
    owner_pid = owner.get("pid")
    if owner_pid and not process_id_is_alive(owner_pid):
        cleanup_job_artifacts(owner_path, daemon_root / "tts.lock")
    return killed


def cleanup_voice_clone_transient_cache(*, clear_outputs: bool = False, clear_persistent: bool = False) -> dict:
    root = voice_clone_work_root()
    deleted_targets = []
    for name in (
        "daemon",
        "daemon_indextts1",
        "jobs",
        "results",
        "reference_cache",
        "generation_cache",
        "warmup",
    ):
        target = root / name
        if target.exists():
            cleanup_job_artifacts(target)
            deleted_targets.append(str(target))

    outputs_root = root / "outputs"
    if clear_outputs:
        if outputs_root.exists():
            cleanup_job_artifacts(outputs_root)
            deleted_targets.append(str(outputs_root))
    elif outputs_root.is_dir():
        for pattern in ("*.partial.wav", "*.partial.speed.wav", ".*.partial.wav", ".*.partial.speed.wav"):
            for path in outputs_root.glob(pattern):
                cleanup_job_artifacts(path)
                deleted_targets.append(str(path))

    clear_runtime_import_probe(RUNTIME_ENV_DIR)
    clear_runtime_bad_marker(RUNTIME_ENV_DIR)
    cleanup_job_artifacts(RUNTIME_ENV_DIR.parent / "triton_cache")

    if clear_persistent:
        for target in (fast_native_cache_root(), fast_acceleration_cache_root()):
            cleanup_job_artifacts(target)
            deleted_targets.append(str(target))

    return {
        "ok": True,
        "work_root": str(root),
        "deleted_targets": deleted_targets,
        "clear_outputs": bool(clear_outputs),
        "clear_persistent": bool(clear_persistent),
    }


def cleanup_job_artifacts(*paths: Path) -> None:
    for raw_path in paths:
        if not raw_path:
            continue
        path = Path(raw_path)
        try:
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass


def request_partial_output_paths(request: dict) -> tuple[Path, ...]:
    output_value = str(request.get("output_path") or "").strip()
    job_id = str(request.get("job_id") or "")
    if not output_value or not job_id:
        return ()
    output_path = Path(output_value)
    safe_output_stem = "".join(
        character if character.isascii() and (character.isalnum() or character in "-_") else "_"
        for character in output_path.stem
    ).strip("_")[:40] or "tts"
    output_token = hashlib.sha256(output_path.name.encode("utf-8", errors="surrogatepass")).hexdigest()[:12]
    job_token = hashlib.sha256(job_id.encode("utf-8", errors="surrogatepass")).hexdigest()[:12]
    partial = output_path.with_name(
        f".{safe_output_stem}.{output_token}.{job_token}.partial.wav"
    )
    speed = partial.with_name(f"{partial.stem}.speed.wav")
    return partial, speed


def commit_voice_clone_result(result: dict) -> dict:
    result = dict(result or {})
    output_value = str(result.get("output_path") or "").strip()
    staged_value = str(result.get("staged_output_path") or "").strip()
    if not output_value:
        raise RuntimeError("声音克隆返回结果缺少目标音频路径。")
    output_path = Path(output_value)
    if not staged_value:
        if not output_path.is_file() or safe_file_size(output_path) < 44:
            raise RuntimeError("声音克隆返回成功，但目标音频不存在或不完整。")
        return result

    staged_path = Path(staged_value)
    try:
        same_parent = staged_path.parent.resolve() == output_path.parent.resolve()
    except OSError:
        same_parent = False
    safe_output_stem = "".join(
        character if character.isascii() and (character.isalnum() or character in "-_") else "_"
        for character in output_path.stem
    ).strip("_")[:40] or "tts"
    output_token = hashlib.sha256(output_path.name.encode("utf-8", errors="surrogatepass")).hexdigest()[:12]
    expected_prefix = f".{safe_output_stem}.{output_token}."
    if (
        not same_parent
        or not staged_path.name.startswith(expected_prefix)
        or not staged_path.name.endswith(".partial.wav")
    ):
        raise RuntimeError("声音克隆返回了不安全的临时音频路径，已拒绝覆盖目标文件。")
    if not staged_path.is_file() or safe_file_size(staged_path) < 44:
        raise RuntimeError("声音克隆临时音频不存在或不完整，原音频未被修改。")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    staged_path.replace(output_path)
    result.pop("staged_output_path", None)
    result["size"] = safe_file_size(output_path)
    return result


def terminate_process_tree(process, graceful_timeout: float = 3.0) -> bool:
    if process is None or process.poll() is not None:
        return True
    if os.name == "nt" and getattr(process, "pid", None):
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags(),
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            process.wait(timeout=max(0.1, graceful_timeout))
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            process.terminate()
            process.wait(timeout=max(0.1, graceful_timeout))
            return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    if process.poll() is None:
        try:
            process.kill()
        except OSError:
            pass
        try:
            process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return process.poll() is not None



def get_daemon():
    return get_indextts1_daemon()


def stop_daemon(*, force: bool = True, cleanup_cache: bool = True) -> bool:
    return stop_indextts1_daemon(force=force, cleanup_cache=cleanup_cache)


def _stop_daemon_at_exit():
    stop_indextts1_daemon(force=True, cleanup_cache=False)


atexit.register(_stop_daemon_at_exit)


def build_indextts1_python_env(status: dict) -> dict:
    runtime = Path(status["runtime_dir"])
    python_root = runtime / "python310"
    scripts = python_root / "Scripts"
    ffmpeg_dir = python_root / "ffmpeg" / "bin"
    env = dict(os.environ)
    env["SHUYING_INDEXTTS1_ROOT"] = str(runtime)
    env["PYTHONNOUSERSITE"] = "1"
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("HF_HUB_OFFLINE", "1")
    env.setdefault("TRANSFORMERS_OFFLINE", "1")
    env.setdefault("HF_DATASETS_OFFLINE", "1")
    env.setdefault("MODELSCOPE_OFFLINE", "1")
    env.setdefault("TOKENIZERS_PARALLELISM", "false")
    env.setdefault("CUDA_MODULE_LOADING", "LAZY")
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONEXECUTABLE", None)
    path_parts = [str(path) for path in (python_root, scripts, ffmpeg_dir) if path.exists()]
    env["PATH"] = os.pathsep.join(path_parts + [env.get("PATH", "")])
    return env


class FastIndexTTS1Daemon:
    def __init__(self):
        self.process = None
        self.reader_thread = None
        self.ready_event = threading.Event()
        self.job_lock = threading.Lock()
        self.start_lock = threading.Lock()
        self.process_state_lock = threading.RLock()
        self.process_generation = 0
        self.output_tail = []
        self.output_sequence = 0
        self.log_callback = None
        self.load_error = ""
        self.session_id = f"indextts1_{os.getpid()}_{uuid.uuid4().hex}"
        self.work_root = voice_clone_work_root()
        self.daemon_root = self.work_root / "daemon_indextts1"
        self.daemon_dir = self.daemon_root / self.session_id
        self.jobs_dir = self.daemon_dir / "jobs"
        self.results_dir = self.daemon_dir / "results"
        self.ready_path = self.daemon_dir / "ready.json"
        self.fatal_path = self.daemon_dir / "fatal.json"
        self.state_path = self.daemon_dir / "state.json"
        self.watchdog_process = None
        self._stopping = False
        self.stop_failed = False

    def is_alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def _prepare_daemon_dir(self) -> None:
        for folder in (self.daemon_dir, self.jobs_dir, self.results_dir):
            folder.mkdir(parents=True, exist_ok=True)
        for stale_path in (self.ready_path, self.fatal_path, self.state_path, self.daemon_dir / "stop.flag"):
            try:
                stale_path.unlink()
            except FileNotFoundError:
                pass
        for pattern in ("*.json", "*.tmp", "*.running"):
            for path in self.jobs_dir.glob(pattern):
                try:
                    path.unlink()
                except OSError:
                    pass

    def _read_json_file(self, path: Path) -> dict:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_json_file(self, path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(path)

    def _notify_progress(self, message: str, callback=ANY_PROGRESS_CALLBACK) -> None:
        if callback is ANY_PROGRESS_CALLBACK:
            with self.process_state_lock:
                callback = self.log_callback
        if not message or callback is None:
            return
        try:
            callback(public_voice_clone_text(message))
        except Exception:
            pass

    def _stop_watchdog(self) -> None:
        watchdog = self.watchdog_process
        self.watchdog_process = None
        if watchdog is None:
            return
        try:
            watchdog.wait(timeout=2)
            return
        except (OSError, subprocess.TimeoutExpired):
            pass
        terminate_process_tree(watchdog, graceful_timeout=0.5)

    def start(self, progress_callback=None, process_started=None):
        with self.start_lock:
            if self.is_alive():
                if progress_callback:
                    with self.process_state_lock:
                        self.log_callback = progress_callback
                if process_started:
                    try:
                        process_started(self.process)
                    except Exception:
                        pass
                return self.process
            cleanup_orphan_voice_clone_daemons()
            status = indextts1_status()
        if not status.get("ready"):
            missing_preview = "\n".join(str(item) for item in status.get("missing", [])[:6])
            raise RuntimeError(
                "声音克隆运行库未就绪，请确认软件内置运行库已安装完整。\n"
                f"运行目录：{status.get('runtime_dir')}\n"
                f"缺少：\n{missing_preview}"
            )
        self._prepare_daemon_dir()
        runner = get_indextts1_runner_source()
        env = build_indextts1_python_env(status)
        python_path = status["python_path"]
        runtime = Path(status["runtime_dir"])
        ready_event = threading.Event()
        process = subprocess.Popen(
            [
                python_path,
                "-s",
                str(runner),
                "--daemon",
                str(self.daemon_dir),
                "--parent-pid",
                str(os.getpid()),
            ],
            cwd=str(runtime),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            creationflags=creation_flags(),
        )
        watchdog_process = None
        try:
            watchdog_process = subprocess.Popen(
                [
                    python_path,
                    "-s",
                    str(runner),
                    "--watchdog",
                    str(os.getpid()),
                    str(process.pid),
                ],
                cwd=str(runtime),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                creationflags=creation_flags(),
            )
        except Exception:
            watchdog_process = None
        with self.process_state_lock:
            self.process_generation += 1
            process_generation = self.process_generation
            self.process = process
            self.reader_thread = None
            self.ready_event = ready_event
            self.load_error = ""
            self.output_tail = []
            self.output_sequence = 0
            self.log_callback = progress_callback
            self.watchdog_process = watchdog_process
            self._stopping = False
        if process_started:
            try:
                process_started(process)
            except Exception:
                pass
        self.reader_thread = threading.Thread(
            target=self._reader,
            args=(process, ready_event, process_generation),
            daemon=True,
        )
        self.reader_thread.start()
        return process

    def _reader(self, process, ready_event: threading.Event, process_generation: int) -> None:
        try:
            if process.stdout is None:
                return
            for raw_line in process.stdout:
                line = raw_line.rstrip()
                if not line:
                    continue
                with self.process_state_lock:
                    if process is not self.process or process_generation != self.process_generation:
                        break
                    self.output_tail.append(line)
                    self.output_tail = self.output_tail[-80:]
                    self.output_sequence += 1
                    callback = self.log_callback
                try:
                    self.daemon_dir.mkdir(parents=True, exist_ok=True)
                    with (self.daemon_dir / "startup.log").open("a", encoding="utf-8", errors="ignore") as log_file:
                        log_file.write(line + "\n")
                except OSError:
                    pass
                if line.startswith(EVENT_PREFIX):
                    try:
                        event = json.loads(line[len(EVENT_PREFIX):])
                    except json.JSONDecodeError:
                        event = {"type": "log", "message": line}
                    event_type = event.get("type")
                    if event_type == "ready":
                        ready_event.set()
                    elif event_type == "fatal":
                        with self.process_state_lock:
                            if process is self.process and process_generation == self.process_generation:
                                self.load_error = public_voice_clone_text(event.get("message") or "声音克隆后台启动失败")
                    message = event.get("message") or ""
                    self._notify_progress(message, callback=callback)
                elif "IndexTTS" in line or ">>" in line:
                    self._notify_progress(line, callback=callback)
        finally:
            with self.process_state_lock:
                if process is self.process and process_generation == self.process_generation:
                    try:
                        process_exited = process.poll() is not None
                    except Exception:
                        process_exited = False
                    if process_exited and not self._stopping and not self.load_error:
                        self.load_error = self.format_startup_error("声音克隆后台进程已退出")

    def format_startup_error(self, fallback: str) -> str:
        detail = "\n".join(str(line or "") for line in self.output_tail[-16:] if str(line or "").strip()).strip()
        return public_voice_clone_text(f"{fallback}：{detail[:900]}" if detail else fallback)

    def wait_ready(self, progress_callback=None, process_started=None, timeout=INDEXTTS1_MODEL_LOAD_TIMEOUT_SECONDS, should_cancel=None):
        if should_cancel and should_cancel():
            raise RuntimeError("用户已停止声音克隆；声音克隆未启动，电影工程和素材未受影响。")
        self.start(progress_callback=progress_callback, process_started=process_started)
        started = time.monotonic()
        last_message = ""
        while not self.ready_event.is_set() and not self.ready_path.exists():
            if should_cancel and should_cancel():
                self.stop(force=True, cleanup_cache=True)
                raise RuntimeError("用户已停止声音克隆；只结束了声音克隆后台，电影工程和素材未受影响。")
            if self.load_error:
                self.stop(force=True, cleanup_cache=True)
                raise RuntimeError(self.load_error)
            if self.fatal_path.exists():
                fatal = self._read_json_file(self.fatal_path)
                self.stop(force=True, cleanup_cache=True)
                raise RuntimeError(public_voice_clone_text(fatal.get("message") or "声音克隆后台启动失败"))
            state = self._read_json_file(self.state_path)
            message = state.get("message") or ""
            if message and message != last_message:
                self._notify_progress(message)
                last_message = message
            if self.process is not None and self.process.poll() is not None:
                message = self.load_error or self.format_startup_error("声音克隆后台进程已退出")
                self.stop(force=True, cleanup_cache=True)
                raise RuntimeError(message)
            if time.monotonic() - started > float(timeout):
                self.stop(force=True, cleanup_cache=True)
                raise TimeoutError(f"声音克隆模型启动超过 {format_timeout_seconds(timeout)}，已停止后台进程。")
            time.sleep(0.2)
        self.ready_event.set()

    def run(self, request, progress_callback=None, should_cancel=None, timeout=None, process_started=None) -> dict:
        self.wait_ready(
            progress_callback=progress_callback,
            process_started=process_started,
            should_cancel=should_cancel,
        )
        with self.job_lock:
            if self.process is None or self.process.poll() is not None:
                raise RuntimeError("声音克隆后台未运行")
            status = indextts1_status()
            request = prepare_voice_clone_tts_request(request)
            job_id = f"indextts1_{int(time.time() * 1000)}_{os.getpid()}_{uuid.uuid4().hex[:8]}"
            timeout = float(job_timeout_for_request(request) if timeout is None else timeout)
            progress_timeout = job_progress_timeout_for_request(request, timeout)
            ensure_voice_clone_disk_capacity(request)
            job_dir = make_job_dir(str(request.get("mode") or "generate"))
            request["job_id"] = job_id
            request["parent_commit"] = True
            request.setdefault("ffmpeg_path", status.get("ffmpeg_path") or "")
            request["job_dir"] = str(job_dir)
            job_path = self.jobs_dir / f"{job_id}.json"
            result_path = self.results_dir / f"{job_id}.json"
            self._write_json_file(job_path, request)
            last_message = ""
            started = time.monotonic()
            last_progress_at = started
            last_output_sequence = self.output_sequence
            try:
                while True:
                    if self.process.poll() is not None:
                        raise RuntimeError(self.load_error or "声音克隆后台进程已退出")
                    if result_path.exists():
                        result = self._read_json_file(result_path)
                        if result.get("ok"):
                            if should_cancel and should_cancel():
                                raise RuntimeError("用户已停止声音克隆；新音频未提交，原电影工程和已有音频未受影响。")
                            result = commit_voice_clone_result(result)
                            result.setdefault("engine", INDEXTTS1_ENGINE_NAME)
                            return result
                        raise RuntimeError(public_voice_clone_text(result.get("error") or result.get("message") or "声音克隆生成失败"))
                    if should_cancel and should_cancel():
                        self.stop(force=True, cleanup_cache=True)
                        raise RuntimeError("用户已停止声音克隆；只结束了声音克隆后台，电影工程和素材未受影响。")
                    now = time.monotonic()
                    current_output_sequence = self.output_sequence
                    if current_output_sequence != last_output_sequence:
                        last_output_sequence = current_output_sequence
                        last_progress_at = now
                    if now - started > timeout:
                        self.stop(force=True, cleanup_cache=True)
                        raise TimeoutError(f"声音克隆生成超过 {round(timeout / 3600, 1)} 小时，已停止声音克隆后台。")
                    state = self._read_json_file(self.state_path)
                    if state.get("job_id") == job_id:
                        message = state.get("message") or ""
                        if message and message != last_message:
                            self._notify_progress(message)
                            last_message = message
                            last_progress_at = now
                    if now - last_progress_at > progress_timeout:
                        self.stop(force=True, cleanup_cache=True)
                        raise TimeoutError("声音克隆长时间没有生成进展，已停止声音克隆后台。")
                    time.sleep(0.15)
            finally:
                cleanup_job_artifacts(job_path, result_path, job_dir, *request_partial_output_paths(request))

    def stop(self, force=False, expected_process=ANY_DAEMON_PROCESS, cleanup_cache=False) -> bool:
        with self.start_lock:
            process = self.process
            if expected_process is not ANY_DAEMON_PROCESS and process is not expected_process:
                if expected_process is None:
                    return True
                try:
                    stopped = expected_process.poll() is not None
                except Exception:
                    return False
                if not stopped:
                    stopped = terminate_process_tree(
                        expected_process,
                        graceful_timeout=0.5 if force else 2.0,
                    )
                try:
                    return bool(stopped and expected_process.poll() is not None)
                except Exception:
                    return False
            self._stopping = True
            stopped = process is None or process.poll() is not None
            if not stopped:
                try:
                    (self.daemon_dir / "stop.flag").write_text("1", encoding="utf-8")
                    process.wait(timeout=0.5 if force else 3.0)
                    stopped = True
                except (OSError, subprocess.TimeoutExpired):
                    stopped = terminate_process_tree(process, graceful_timeout=0.5 if force else 2.0)
            if process is not None and process.poll() is None:
                self.stop_failed = True
                return False
            reader_thread = self.reader_thread
            if reader_thread is not None and reader_thread is not threading.current_thread() and reader_thread.is_alive():
                reader_thread.join(timeout=2)
            self._stop_watchdog()
            self.ready_event.clear()
            cleanup_job_artifacts(self.daemon_dir)
            with self.process_state_lock:
                if self.process is process:
                    self.process = None
                self.reader_thread = None
                self.log_callback = None
                self._stopping = False
                self.stop_failed = False
            if cleanup_cache:
                cleanup_job_artifacts(self.daemon_root)
            return bool(stopped)


_indextts1_daemon = None
_indextts1_daemon_lock = threading.Lock()


def get_indextts1_daemon() -> FastIndexTTS1Daemon:
    global _indextts1_daemon
    with _indextts1_daemon_lock:
        if _indextts1_daemon is not None and not _indextts1_daemon.is_alive():
            _indextts1_daemon.stop(force=True, cleanup_cache=True)
            _indextts1_daemon = None
        if _indextts1_daemon is None:
            _indextts1_daemon = FastIndexTTS1Daemon()
        return _indextts1_daemon


def stop_indextts1_daemon(*, force: bool = True, cleanup_cache: bool = True) -> bool:
    global _indextts1_daemon
    with _indextts1_daemon_lock:
        daemon = _indextts1_daemon
        if daemon is None:
            if cleanup_cache:
                cleanup_job_artifacts(voice_clone_work_root() / "daemon_indextts1")
            return True
        stopped = daemon.stop(force=force, cleanup_cache=cleanup_cache)
        if stopped and _indextts1_daemon is daemon:
            _indextts1_daemon = None
        return bool(stopped)


def preload_daemon(progress_callback=None, wait=False):
    daemon = get_indextts1_daemon()
    daemon.start(progress_callback=progress_callback)
    if wait:
        daemon.wait_ready(progress_callback=progress_callback)
    return daemon


def warmup_daemon_reference(
    request: dict,
    progress_callback=None,
    should_cancel=None,
) -> dict:
    voice_path = str(request.get("voice_path") or "").strip()
    if not voice_path:
        return {"ok": True, "skipped": True, "reason": "missing voice reference"}
    warmup_dir = voice_clone_work_root() / "warmup"
    warmup_dir.mkdir(parents=True, exist_ok=True)
    output_path = warmup_dir / f"warmup_{os.getpid()}_{uuid.uuid4().hex}.wav"
    warmup_request = dict(request)
    warmup_request.update(
        {
            "mode": "preview",
            "text": "开始试听。",
            "output_path": str(output_path),
            "use_fp16": True,
            "warmup_only": True,
        }
    )
    try:
        warmup_request["engine"] = INDEXTTS1_ENGINE_NAME
        daemon = get_indextts1_daemon()
        result = daemon.run(
            warmup_request,
            progress_callback=progress_callback,
            should_cancel=should_cancel,
        )
        result["warmup"] = True
        return result
    finally:
        cleanup_job_artifacts(output_path)


def normalize_voice_clone_engine(value: str | None = None) -> str:
    del value
    return INDEXTTS1_ENGINE_NAME


def run_indextts1(
    request: dict,
    progress_callback=None,
    process_started=None,
    process_finished=None,
    should_cancel=None,
) -> dict:
    request = prepare_voice_clone_tts_request(request)
    if should_cancel and should_cancel():
        raise RuntimeError("用户已停止声音克隆；声音克隆未启动，电影工程和素材未受影响。")
    status = indextts1_status()
    if not status.get("ready"):
        missing_preview = "\n".join(str(item) for item in status.get("missing", [])[:6])
        raise RuntimeError(
            "声音克隆后台未就绪，请确认软件内置运行库已安装完整。\n"
            f"运行目录：{status.get('runtime_dir')}\n"
            f"缺少：\n{missing_preview}"
        )
    daemon = get_indextts1_daemon()
    active_processes = []

    def track_started_process(process):
        if process is None or any(existing is process for existing in active_processes):
            return
        active_processes.append(process)
        if process_started:
            try:
                process_started(process)
            except Exception:
                pass

    try:
        result = daemon.run(
            request,
            progress_callback=progress_callback,
            should_cancel=should_cancel,
            process_started=track_started_process,
        )
        if isinstance(result, dict):
            result.setdefault("engine", INDEXTTS1_ENGINE_NAME)
        return result
    finally:
        if process_finished:
            current_process = getattr(daemon, "process", None)
            for active_process in active_processes:
                try:
                    keep_registered = active_process is current_process and active_process.poll() is None
                except Exception:
                    keep_registered = active_process is current_process
                if keep_registered:
                    continue
                try:
                    process_finished(active_process)
                except Exception:
                    pass


def run_voice_clone(
    request: dict,
    progress_callback=None,
    process_started=None,
    process_finished=None,
    should_cancel=None,
) -> dict:
    request = prepare_voice_clone_tts_request(request)
    if should_cancel and should_cancel():
        raise RuntimeError("用户已停止声音克隆；声音克隆未启动，电影工程和素材未受影响。")
    return run_indextts1(
        request,
        progress_callback=progress_callback,
        process_started=process_started,
        process_finished=process_finished,
        should_cancel=should_cancel,
    )


def reserve_unique_export_path(target: Path) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    for index in range(0, 10000):
        candidate = target if index == 0 else target.with_name(f"{target.stem}_{index}{target.suffix}")
        try:
            descriptor = os.open(candidate, flags)
        except FileExistsError:
            continue
        try:
            os.close(descriptor)
        except OSError:
            pass
        return candidate
    raise FileExistsError("导出目标目录里同名音频太多，请换一个文件名或导出目录。")


def export_audio(source_path: str, target_path: str) -> str:
    source = Path(source_path)
    target = Path(target_path)
    if not source.exists():
        raise FileNotFoundError("生成音频不存在，请先生成克隆配音。")
    try:
        if source.resolve() == target.resolve():
            return str(target)
    except OSError:
        pass
    target = reserve_unique_export_path(target)
    ffmpeg = find_ffmpeg_path()
    temporary = target.with_name(f".{target.stem}.{uuid.uuid4().hex}.partial{target.suffix or '.wav'}")
    committed = False
    try:
        if target.suffix.lower() == ".mp3":
            if not ffmpeg:
                raise RuntimeError("未找到 FFmpeg，无法导出 MP3。")
            try:
                process = subprocess.run(
                    [ffmpeg, "-hide_banner", "-y", "-i", str(source), "-codec:a", "libmp3lame", "-b:a", "192k", str(temporary)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=creation_flags(),
                    timeout=10 * 60,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                raise TimeoutError("MP3 导出超时，原音频未被修改。") from error
            if process.returncode != 0 or not temporary.is_file() or temporary.stat().st_size <= 0:
                raise RuntimeError(process.stderr.strip() or "MP3 导出失败。")
        else:
            shutil.copy2(source, temporary)
            if temporary.stat().st_size != source.stat().st_size:
                raise RuntimeError("WAV 导出复制校验失败。")
        temporary.replace(target)
        committed = True
    finally:
        cleanup_job_artifacts(temporary)
        if not committed:
            cleanup_job_artifacts(target)
    return str(target)


def probe_audio(path: str) -> dict:
    audio = Path(path)
    if not audio.exists():
        raise FileNotFoundError("参考音频不存在。")
    ffmpeg = find_ffmpeg_path()
    ffprobe = str(Path(ffmpeg).with_name("ffprobe.exe")) if ffmpeg else ""
    if ffprobe and Path(ffprobe).exists():
        try:
            process = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(audio),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creation_flags(),
                timeout=30,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"duration": 0.0}
        if process.returncode == 0:
            try:
                return {"duration": float(process.stdout.strip() or 0)}
            except ValueError:
                pass
    return {"duration": 0.0}
