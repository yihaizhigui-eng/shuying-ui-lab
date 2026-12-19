# -*- coding: utf-8 -*-
import argparse
import ctypes
import hashlib
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


LANG_AUTO = -1
LANG_ZH = 0
DLL_DIRECTORY_HANDLES = []
MAX_PIPELINE_ANCHOR_ATTEMPTS = 4
DEFAULT_OCR_THREAD_LIMIT = 32
DEFAULT_ANCHOR_MAX_SEC = 24
DEFAULT_ANCHOR_TIMEOUT_SEC = 18
DEFAULT_FALLBACK_VIDEO_WIDTH = 1920
DEFAULT_FALLBACK_VIDEO_HEIGHT = 1080
PRIMARY_SUBTITLE_Y_BAND = (0.55, 0.95)
EXPANDED_SUBTITLE_Y_BAND = (0.45, 0.97)
SUBTITLE_X_SAFE_BAND = (0.08, 0.92)
EDGE_TEXT_X_BAND = (0.18, 0.82)
MIN_AUTO_ANCHOR_WIDTH_RATIO = 0.055
MIN_EDGE_ANCHOR_WIDTH_RATIO = 0.22
MIN_STABLE_NON_FALLBACK_LINES = 2
OCR_BACKEND_AUTO = "auto"
OCR_BACKEND_CPU = "cpu"
OCR_SAFE_FPS_FALSE_VALUES = {"0", "false", "no", "off"}
CPU_RUNTIME_EXCLUDED_DLLS = {
    "directml.dll",
    "onnxruntime_providers_dml.dll",
}
CPU_RUNTIME_REQUIRED_DLLS = {
    "subocr.dll",
    "onnxruntime.dll",
    "opencv_world4100.dll",
}
ACCEL_RUNTIME_SOURCE_EXCLUDED_DLLS = {
    "directml.dll",
    "onnxruntime.dll",
    "onnxruntime_providers_dml.dll",
    "onnxruntime_providers_shared.dll",
}
ACCEL_RUNTIME_REQUIRED_SOURCE_DLLS = {
    "subocr.dll",
    "opencv_world4100.dll",
}
ACCEL_RUNTIME_REQUIRED_OVERLAY_DLLS = {
    "onnxruntime.dll",
    "directml.dll",
}
ACCEL_RUNTIME_OVERLAY_DLLS = (
    "onnxruntime.dll",
    "DirectML.dll",
    "onnxruntime_providers_shared.dll",
    "onnxruntime_providers_dml.dll",
)


def coerce_int(value, default, minimum=None, maximum=None):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def coerce_float(value, default, minimum=None, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def env_int(name, default, minimum=None, maximum=None):
    return coerce_int(os.environ.get(name), default, minimum, maximum)


def get_total_physical_memory_gb():
    if os.name != "nt":
        return 0.0

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("length", ctypes.c_ulong),
            ("memory_load", ctypes.c_ulong),
            ("total_phys", ctypes.c_ulonglong),
            ("avail_phys", ctypes.c_ulonglong),
            ("total_page_file", ctypes.c_ulonglong),
            ("avail_page_file", ctypes.c_ulonglong),
            ("total_virtual", ctypes.c_ulonglong),
            ("avail_virtual", ctypes.c_ulonglong),
            ("avail_extended_virtual", ctypes.c_ulonglong),
        ]

    try:
        status = MemoryStatusEx()
        status.length = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return float(status.total_phys) / float(1024**3)
    except Exception:
        pass
    return 0.0


def get_ocr_worker_threads():
    env_value = os.environ.get("SHUYING_OCR_THREADS", "").strip()
    cpu_count = os.cpu_count() or 4
    if env_value:
        return coerce_int(env_value, min(cpu_count, DEFAULT_OCR_THREAD_LIMIT), 1, max(cpu_count, 1))
    memory_gb = get_total_physical_memory_gb()
    memory_limit = DEFAULT_OCR_THREAD_LIMIT
    if memory_gb and memory_gb < 8:
        memory_limit = 4
    elif memory_gb and memory_gb < 16:
        memory_limit = 8
    if cpu_count <= 4:
        return max(2, cpu_count)
    return min(max(cpu_count, 4), DEFAULT_OCR_THREAD_LIMIT, memory_limit)


def get_default_ocr_backend():
    value = (os.environ.get("SHUYING_SUBOCR_BACKEND", "").strip().lower() or "auto")
    if value in {"auto", "directml", "dml", "gpu"}:
        return OCR_BACKEND_AUTO
    return OCR_BACKEND_CPU


def should_use_safe_effective_fps():
    value = os.environ.get("SHUYING_OCR_SAFE_FPS", "1").strip().lower()
    return value not in OCR_SAFE_FPS_FALSE_VALUES


def should_use_accel_runtime_overlay():
    value = os.environ.get("SHUYING_SUBOCR_ACCEL_OVERLAY", "1").strip().lower()
    return value not in OCR_SAFE_FPS_FALSE_VALUES


def choose_effective_ocr_fps(requested_fps, min_subtitle_ms):
    requested = coerce_int(requested_fps, 12, 1, 60)
    if not should_use_safe_effective_fps():
        return requested
    min_ms = coerce_int(min_subtitle_ms, 250, 100, 10000)
    coverage_fps = int(math.ceil(2500.0 / float(min_ms)))
    safe_cap = max(12, min(60, coverage_fps))
    if requested <= safe_cap:
        return requested
    return safe_cap


def choose_anchor_scan_max_sec(args):
    default_value = env_int("SHUYING_OCR_ANCHOR_MAX_SEC", DEFAULT_ANCHOR_MAX_SEC, 1, 600)
    requested = coerce_int(getattr(args, "anchor_max_sec", None), default_value, 1, 600)
    full_limit = coerce_int(getattr(args, "max_sec", requested), requested, 1, 24 * 3600)
    return max(1, min(requested, full_limit))


def choose_anchor_timeout_sec(args):
    default_value = env_int("SHUYING_OCR_ANCHOR_TIMEOUT_SEC", DEFAULT_ANCHOR_TIMEOUT_SEC, 0, 3600)
    timeout = coerce_int(getattr(args, "anchor_timeout_sec", None), default_value, 0, 3600)
    return timeout if timeout > 0 else None


def get_arg_or_env_int(args, attr_name, env_name, default=0, minimum=0, maximum=20000):
    value = getattr(args, attr_name, 0)
    if not value:
        value = os.environ.get(env_name, "")
    return coerce_int(value, default, minimum, maximum)


def set_env_default(name, value):
    current = os.environ.get(name, "").strip()
    if current:
        return current
    os.environ[name] = str(value)
    return str(value)


def add_path_once(path):
    path = Path(path)
    if not path.exists():
        return False
    text = str(path)
    parts = [part for part in os.environ.get("PATH", "").split(os.pathsep) if part]
    if text.lower() not in [part.lower() for part in parts]:
        os.environ["PATH"] = text + os.pathsep + os.environ.get("PATH", "")
    return True


def add_dll_search_dir(path):
    path = Path(path)
    if not path.exists():
        return False
    add_path_once(path)
    if hasattr(os, "add_dll_directory"):
        try:
            DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(path)))
        except Exception:
            return False
    return True


def resolve_ort_directml_dir(args):
    if str(getattr(args, "backend", OCR_BACKEND_AUTO) or OCR_BACKEND_AUTO).lower() == OCR_BACKEND_CPU:
        return None
    raw = str(getattr(args, "ort_directml_dir", "") or os.environ.get("SHUYING_ORT_DIRECTML_DIR", "") or "").strip()
    if not raw:
        return None
    path = Path(raw)
    if path.exists():
        return path.resolve()
    return None


def configure_ort_python_path(ort_directml_dir):
    if not ort_directml_dir:
        return None
    capi_dir = Path(ort_directml_dir)
    package_root = None
    if capi_dir.name.lower() == "capi" and capi_dir.parent.name.lower() == "onnxruntime":
        package_root = capi_dir.parent.parent
    elif (capi_dir / "onnxruntime").exists():
        package_root = capi_dir
    if package_root and package_root.exists():
        text = str(package_root)
        if text not in sys.path:
            sys.path.insert(0, text)
        return package_root
    return None


def configure_runtime_environment(subocr_dir, args):
    threads = get_ocr_worker_threads()
    backend = str(getattr(args, "backend", OCR_BACKEND_AUTO) or OCR_BACKEND_AUTO).lower()
    ort_directml_dir = resolve_ort_directml_dir(args)
    configured = {
        "requested_backend": backend,
        "ocr_threads": threads,
        "omp_threads": set_env_default("OMP_NUM_THREADS", threads),
        "mkl_threads": set_env_default("MKL_NUM_THREADS", threads),
        "openblas_threads": set_env_default("OPENBLAS_NUM_THREADS", threads),
        "numexpr_threads": set_env_default("NUMEXPR_NUM_THREADS", threads),
        "omp_dynamic": set_env_default("OMP_DYNAMIC", "FALSE"),
        "omp_wait_policy": set_env_default("OMP_WAIT_POLICY", "ACTIVE"),
    }
    configure_ort_python_path(ort_directml_dir)
    if ort_directml_dir and not (subocr_dir / "DirectML.dll").exists():
        configured["ort_directml_dir"] = str(ort_directml_dir)
        configured["path_includes_ort_directml"] = add_path_once(ort_directml_dir)
    elif ort_directml_dir:
        configured["ort_directml_dir"] = str(ort_directml_dir)
        configured["path_includes_ort_directml"] = False
    configured["path_includes_subocr"] = add_path_once(subocr_dir)
    return configured


def runtime_file_signature(path):
    path = Path(path)
    stat = path.stat()
    return f"{path.name.casefold()}-{stat.st_size:x}-{stat.st_mtime_ns:x}"


def runtime_cache_root(kind):
    return Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "ShuYingAI" / "runtime" / kind


def cpu_runtime_cache_dir(subocr_dir):
    subocr_dir = Path(subocr_dir).resolve()
    signature_parts = []
    for name in sorted(CPU_RUNTIME_REQUIRED_DLLS):
        path = subocr_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"CPU 兼容运行库缺少文件：{path}")
        signature_parts.append(runtime_file_signature(path))
    signature = hashlib.sha256("|".join(signature_parts).encode("utf-8")).hexdigest()[:20]
    return runtime_cache_root("subocr_cpu") / signature


def copy_runtime_file(source, target):
    source = Path(source)
    target = Path(target)
    try:
        if target.is_file() and target.stat().st_size == source.stat().st_size:
            return
    except OSError:
        pass
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        shutil.copy2(source, temporary)
        os.replace(temporary, target)
    except PermissionError:
        if not target.is_file() or target.stat().st_size != source.stat().st_size:
            raise
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def prepare_cpu_runtime(subocr_dir):
    subocr_dir = Path(subocr_dir).resolve()
    target_dir = cpu_runtime_cache_dir(subocr_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    copied_names = set()
    for source in subocr_dir.glob("*.dll"):
        name_key = source.name.casefold()
        if name_key in CPU_RUNTIME_EXCLUDED_DLLS:
            continue
        copy_runtime_file(source, target_dir / source.name)
        copied_names.add(name_key)
    missing = sorted(name for name in CPU_RUNTIME_REQUIRED_DLLS if name.casefold() not in copied_names)
    if missing:
        raise FileNotFoundError("CPU 兼容运行库不完整：" + "、".join(missing))
    for excluded_name in CPU_RUNTIME_EXCLUDED_DLLS:
        excluded_path = target_dir / excluded_name
        try:
            excluded_path.unlink(missing_ok=True)
        except OSError:
            pass
    return target_dir.resolve()


def accel_runtime_cache_dir(subocr_dir, ort_directml_dir):
    subocr_dir = Path(subocr_dir).resolve()
    ort_directml_dir = Path(ort_directml_dir).resolve()
    signature_parts = []
    for source in sorted(subocr_dir.glob("*.dll"), key=lambda item: item.name.casefold()):
        if source.name.casefold() in ACCEL_RUNTIME_SOURCE_EXCLUDED_DLLS:
            continue
        signature_parts.append("src:" + runtime_file_signature(source))
    for name in ACCEL_RUNTIME_OVERLAY_DLLS:
        overlay = ort_directml_dir / name
        if overlay.is_file():
            signature_parts.append("ort:" + runtime_file_signature(overlay))
    for name in sorted(ACCEL_RUNTIME_REQUIRED_SOURCE_DLLS):
        if not (subocr_dir / name).is_file():
            raise FileNotFoundError(f"OCR accel runtime missing source file: {subocr_dir / name}")
    for name in sorted(ACCEL_RUNTIME_REQUIRED_OVERLAY_DLLS):
        if not (ort_directml_dir / name).is_file():
            raise FileNotFoundError(f"OCR accel runtime missing bundled DirectML file: {ort_directml_dir / name}")
    signature = hashlib.sha256("|".join(signature_parts).encode("utf-8")).hexdigest()[:20]
    return runtime_cache_root("subocr_accel") / signature


def prepare_accel_runtime(subocr_dir, ort_directml_dir):
    subocr_dir = Path(subocr_dir).resolve()
    ort_directml_dir = Path(ort_directml_dir).resolve()
    target_dir = accel_runtime_cache_dir(subocr_dir, ort_directml_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    copied_names = set()
    for source in sorted(subocr_dir.glob("*.dll"), key=lambda item: item.name.casefold()):
        name_key = source.name.casefold()
        if name_key in ACCEL_RUNTIME_SOURCE_EXCLUDED_DLLS:
            continue
        copy_runtime_file(source, target_dir / source.name)
        copied_names.add(name_key)
    for name in ACCEL_RUNTIME_OVERLAY_DLLS:
        source = ort_directml_dir / name
        if not source.is_file():
            continue
        copy_runtime_file(source, target_dir / source.name)
        copied_names.add(name.casefold())
    missing_source = sorted(name for name in ACCEL_RUNTIME_REQUIRED_SOURCE_DLLS if name.casefold() not in copied_names)
    missing_overlay = sorted(name for name in ACCEL_RUNTIME_REQUIRED_OVERLAY_DLLS if name.casefold() not in copied_names)
    if missing_source or missing_overlay:
        raise FileNotFoundError("OCR accel runtime incomplete: " + ", ".join([*missing_source, *missing_overlay]))
    return target_dir.resolve()


def prepare_runtime_subocr_dir(source_subocr_dir, args):
    backend = str(getattr(args, "backend", OCR_BACKEND_AUTO) or OCR_BACKEND_AUTO).lower()
    if backend == OCR_BACKEND_CPU:
        args.runtime_mode = "isolated_cpu"
        args.accel_overlay_error = ""
        return prepare_cpu_runtime(source_subocr_dir)
    args.runtime_mode = "source_auto"
    args.accel_overlay_error = ""
    if not should_use_accel_runtime_overlay():
        args.runtime_mode = "source_auto_overlay_disabled"
        return Path(source_subocr_dir).resolve()
    ort_directml_dir = resolve_ort_directml_dir(args)
    if not ort_directml_dir:
        args.runtime_mode = "source_auto_no_bundled_directml"
        return Path(source_subocr_dir).resolve()
    try:
        runtime_dir = prepare_accel_runtime(source_subocr_dir, ort_directml_dir)
        args.runtime_mode = "bundled_directml_overlay"
        return runtime_dir
    except Exception as error:
        args.runtime_mode = "source_auto_overlay_failed"
        args.accel_overlay_error = str(error)
        return Path(source_subocr_dir).resolve()


def boost_process_priority():
    if os.name != "nt":
        return "default"
    priority = os.environ.get("SHUYING_OCR_PRIORITY", "above_normal").strip().lower()
    priority_map = {
        "normal": 0x00000020,
        "above_normal": 0x00008000,
        "high": 0x00000080,
    }
    priority_class = priority_map.get(priority, priority_map["above_normal"])
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.SetPriorityClass.restype = ctypes.c_int
        handle = kernel32.GetCurrentProcess()
        if kernel32.SetPriorityClass(handle, priority_class):
            return priority if priority in priority_map else "above_normal"
    except Exception:
        pass
    return "default"


def probe_onnxruntime_providers(ort_directml_dir):
    if not ort_directml_dir:
        return {
            "ort_available_providers": [],
            "ort_version": "",
            "ort_module": "",
            "ort_probe_error": "未提供 DirectML 运行库目录",
        }
    if getattr(sys, "frozen", False):
        return {
            "ort_available_providers": [],
            "ort_version": "",
            "ort_module": "",
            "ort_probe_error": "打包 OCR 子进程跳过 Provider 导入自检，避免预加载不匹配的 onnxruntime.dll",
        }
    code = r"""
import json
import os
import sys
from pathlib import Path
ort_dir = Path(sys.argv[1])
package_root = ort_dir.parent.parent if ort_dir.name.lower() == "capi" and ort_dir.parent.name.lower() == "onnxruntime" else ort_dir
sys.path.insert(0, str(package_root))
os.environ["PATH"] = str(ort_dir) + os.pathsep + os.environ.get("PATH", "")
if hasattr(os, "add_dll_directory"):
    os.add_dll_directory(str(ort_dir))
try:
    import onnxruntime as ort
    payload = {
        "ort_available_providers": list(ort.get_available_providers() or []),
        "ort_version": str(getattr(ort, "__version__", "") or ""),
        "ort_module": str(Path(getattr(ort, "__file__", "") or "").resolve()),
        "ort_probe_error": "",
    }
except Exception as error:
    payload = {
        "ort_available_providers": [],
        "ort_version": "",
        "ort_module": "",
        "ort_probe_error": str(error),
    }
print(json.dumps(payload, ensure_ascii=False))
"""
    try:
        result = subprocess.run(
            [sys.executable, "-c", code, str(ort_directml_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
        payload = json.loads((result.stdout or "{}").strip() or "{}")
        if result.returncode != 0 and not payload.get("ort_probe_error"):
            payload["ort_probe_error"] = (result.stderr or "").strip()
        return payload
    except Exception as error:
        return {
            "ort_available_providers": [],
            "ort_version": "",
            "ort_module": "",
            "ort_probe_error": str(error),
        }


def build_runtime_diagnostics(source_subocr_dir, runtime_subocr_dir, args):
    source_subocr_dir = Path(source_subocr_dir).resolve()
    runtime_subocr_dir = Path(runtime_subocr_dir).resolve()
    backend = str(getattr(args, "backend", OCR_BACKEND_AUTO) or OCR_BACKEND_AUTO).lower()
    ort_directml_dir = resolve_ort_directml_dir(args)
    providers = probe_onnxruntime_providers(ort_directml_dir)
    subocr_onnxruntime = runtime_subocr_dir / "onnxruntime.dll"
    subocr_directml = runtime_subocr_dir / "DirectML.dll"
    dml_provider = runtime_subocr_dir / "onnxruntime_providers_dml.dll"
    ort_onnxruntime = ort_directml_dir / "onnxruntime.dll" if ort_directml_dir else None
    ort_directml = ort_directml_dir / "DirectML.dll" if ort_directml_dir else None
    ort_shared = ort_directml_dir / "onnxruntime_providers_shared.dll" if ort_directml_dir else None
    ort_dml_provider = ort_directml_dir / "onnxruntime_providers_dml.dll" if ort_directml_dir else None
    ort_dml_provider_ready = "DmlExecutionProvider" in providers.get("ort_available_providers", [])
    directml_runtime_ready = (
        backend != OCR_BACKEND_CPU
        and subocr_onnxruntime.exists()
        and (subocr_directml.exists() or bool(ort_directml and ort_directml.exists()))
    )
    effective_device = -1 if backend == OCR_BACKEND_CPU else int(args.device)
    return {
        "video_name": Path(args.video).name,
        "fps": int(getattr(args, "effective_fps", args.fps)),
        "requested_fps": int(getattr(args, "requested_fps", args.fps)),
        "safe_fps_enabled": bool(getattr(args, "safe_fps_enabled", should_use_safe_effective_fps())),
        "anchor_max_sec": int(getattr(args, "effective_anchor_max_sec", DEFAULT_ANCHOR_MAX_SEC) or 0),
        "anchor_timeout_sec": int(getattr(args, "effective_anchor_timeout_sec", DEFAULT_ANCHOR_TIMEOUT_SEC) or 0),
        "video_width": int(get_arg_or_env_int(args, "video_width", "SHUYING_OCR_VIDEO_WIDTH", 0, 0, 20000)),
        "video_height": int(get_arg_or_env_int(args, "video_height", "SHUYING_OCR_VIDEO_HEIGHT", 0, 0, 20000)),
        "min_subtitle_ms": int(args.min_subtitle_ms),
        "max_anchor_attempts": int(args.max_anchor_attempts),
        "device": int(args.device),
        "effective_device": effective_device,
        "requested_backend": backend,
        "effective_backend": OCR_BACKEND_CPU if backend == OCR_BACKEND_CPU else OCR_BACKEND_AUTO,
        "cpu_count": os.cpu_count() or 0,
        "total_memory_gb": round(get_total_physical_memory_gb(), 2),
        "platform": platform.platform(),
        "subocr_dir": str(source_subocr_dir),
        "runtime_subocr_dir": str(runtime_subocr_dir),
        "runtime_mode": str(getattr(args, "runtime_mode", "") or ""),
        "accel_runtime_isolated": backend != OCR_BACKEND_CPU and runtime_subocr_dir != source_subocr_dir,
        "accel_overlay_error": str(getattr(args, "accel_overlay_error", "") or "")[:300],
        "cpu_runtime_isolated": backend == OCR_BACKEND_CPU and runtime_subocr_dir != source_subocr_dir,
        "subocr_dll": (runtime_subocr_dir / "subocr.dll").exists(),
        "onnxruntime_dll": subocr_onnxruntime.exists(),
        "directml_dll": subocr_directml.exists(),
        "dml_provider_dll": dml_provider.exists(),
        "ort_directml_dir": str(ort_directml_dir or ""),
        "ort_directml_dir_exists": bool(ort_directml_dir and ort_directml_dir.exists()),
        "ort_directml_onnxruntime_dll": bool(ort_onnxruntime and ort_onnxruntime.exists()),
        "ort_directml_directml_dll": bool(ort_directml and ort_directml.exists()),
        "ort_directml_shared_dll": bool(ort_shared and ort_shared.exists()),
        "ort_directml_dml_provider_dll": bool(ort_dml_provider and ort_dml_provider.exists()),
        "directml_runtime_ready": bool(directml_runtime_ready),
        "ort_dml_provider_ready": bool(ort_dml_provider_ready),
        "ocr_acceleration_backend": "CPU 兼容模式" if backend == OCR_BACKEND_CPU else (
            "DirectML 运行库可用" if (directml_runtime_ready or ort_dml_provider_ready) else "自动兼容模式"
        ),
        **providers,
    }


class SubtitleAnchor(ctypes.Structure):
    _fields_ = [
        ("center_x", ctypes.c_int),
        ("center_y", ctypes.c_int),
        ("height", ctypes.c_int),
        ("lang", ctypes.c_int),
        ("is_primary", ctypes.c_int),
        ("avg_width", ctypes.c_int),
        ("min_width", ctypes.c_int),
        ("mid_width", ctypes.c_int),
        ("max_width", ctypes.c_int),
    ]


class SubtitleAnchorArray(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_size_t),
        ("data", ctypes.POINTER(SubtitleAnchor)),
    ]


class CharArray(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_size_t),
        ("data", ctypes.POINTER(ctypes.c_char)),
    ]


class CStringArray(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_size_t),
        ("data", ctypes.POINTER(CharArray)),
    ]


class Subtitle(ctypes.Structure):
    _fields_ = [
        ("start_us", ctypes.c_int64),
        ("end_us", ctypes.c_int64),
        ("cstringArray", CStringArray),
    ]


class SubtitleArray(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_size_t),
        ("data", ctypes.POINTER(Subtitle)),
    ]


class SubocrProgress(ctypes.Structure):
    _fields_ = [
        ("is_finished", ctypes.c_int),
        ("start_us", ctypes.c_int64),
        ("current_us", ctypes.c_int64),
        ("duration_us", ctypes.c_int64),
        ("speed_up", ctypes.c_double),
    ]


def emit(event, **payload):
    payload["event"] = event
    print(json.dumps(payload, ensure_ascii=True), flush=True)


def encode_path(path):
    return str(path).encode("utf-8")


def us_to_stamp(us):
    total_ms = max(int(us / 1000), 0)
    ms = total_ms % 1000
    total_seconds = total_ms // 1000
    seconds = total_seconds % 60
    total_minutes = total_seconds // 60
    minutes = total_minutes % 60
    hours = total_minutes // 60
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{ms:03d}"
    return f"{minutes:02d}:{seconds:02d}.{ms:03d}"


def configure_dll(dll):
    dll.subocr_init.argtypes = [ctypes.c_char_p, ctypes.c_int]
    dll.subocr_init.restype = ctypes.c_void_p

    dll.subocr_deinit.argtypes = [ctypes.c_void_p]
    dll.subocr_deinit.restype = None

    dll.subocr_start_predet.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int64, ctypes.c_int]
    dll.subocr_start_predet.restype = ctypes.c_int

    dll.subocr_start_pipeline.argtypes = [
        ctypes.c_void_p,
        ctypes.c_char_p,
        ctypes.c_int,
        SubtitleAnchorArray,
        ctypes.c_int64,
    ]
    dll.subocr_start_pipeline.restype = ctypes.c_int

    dll.subocr_query_progress.argtypes = [ctypes.c_void_p]
    dll.subocr_query_progress.restype = SubocrProgress

    dll.subocr_query_anchors.argtypes = [ctypes.c_void_p]
    dll.subocr_query_anchors.restype = SubtitleAnchorArray

    dll.subocr_query_new_subtitles.argtypes = [ctypes.c_void_p]
    dll.subocr_query_new_subtitles.restype = SubtitleArray

    dll.subocr_stop_all.argtypes = [ctypes.c_void_p]
    dll.subocr_stop_all.restype = None

    dll.SubtitleAnchorArrayFree.argtypes = [SubtitleAnchorArray]
    dll.SubtitleAnchorArrayFree.restype = None

    dll.SubtitleArrayFree.argtypes = [SubtitleArray]
    dll.SubtitleArrayFree.restype = None

    dll.CStringArrayFree.argtypes = [CStringArray]
    dll.CStringArrayFree.restype = None

    dll.charArrayFree.argtypes = [CharArray]
    dll.charArrayFree.restype = None


def load_dll(subocr_dir, resources_dir=None, ort_directml_dir=None):
    subocr_dir = Path(subocr_dir).resolve()
    dll_path = (subocr_dir / "subocr.dll").resolve()
    resources_dir = Path(resources_dir or (subocr_dir / "alg-resources")).resolve()
    if not dll_path.exists():
        raise FileNotFoundError(f"找不到 OCR 动态库：{dll_path}")
    if not resources_dir.exists():
        raise FileNotFoundError(f"找不到 OCR 模型资源：{resources_dir}")

    os.chdir(subocr_dir)
    add_dll_search_dir(subocr_dir)
    if ort_directml_dir and not (subocr_dir / "DirectML.dll").exists():
        add_dll_search_dir(ort_directml_dir)
    try:
        dll = ctypes.CDLL(str(dll_path))
    except OSError as error:
        raise RuntimeError(f"OCR 原生运行库加载失败：{error}") from error
    configure_dll(dll)
    return dll, resources_dir


def iter_existing_base_dirs(source_subocr_dir=None):
    raw_bases = [
        Path.cwd(),
        Path(__file__).resolve().parent,
        Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "_MEIPASS", "") else None,
        Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None,
        Path(source_subocr_dir).resolve().parent if source_subocr_dir else None,
    ]
    seen = set()
    for base in raw_bases:
        if not base:
            continue
        try:
            resolved = Path(base).resolve()
        except OSError:
            continue
        key = str(resolved).casefold()
        if key in seen:
            continue
        seen.add(key)
        yield resolved


def resolve_ffprobe_path(args=None, source_subocr_dir=None):
    candidates = []
    raw = str(getattr(args, "ffprobe_path", "") or os.environ.get("SHUYING_FFPROBE_PATH", "") or "").strip()
    if raw:
        candidates.append(Path(raw))
    for base in iter_existing_base_dirs(source_subocr_dir):
        candidates.extend(
            [
                base / "runtime_local" / "resources" / "extra_resources" / "ffmpeg" / "ffprobe.exe",
                base / "extra_resources" / "ffmpeg" / "ffprobe.exe",
                base / "ffmpeg" / "ffprobe.exe",
                base / "resources" / "ffmpeg" / "ffprobe.exe",
                base / "ffprobe.exe",
            ]
        )
    which = shutil.which("ffprobe")
    if which:
        candidates.append(Path(which))
    seen = set()
    for path in candidates:
        try:
            resolved = Path(path).resolve()
        except OSError:
            continue
        key = str(resolved).casefold()
        if key in seen:
            continue
        seen.add(key)
        if resolved.is_file():
            return resolved
    return None


def probe_video_size(video, args=None, source_subocr_dir=None):
    width = get_arg_or_env_int(args, "video_width", "SHUYING_OCR_VIDEO_WIDTH", 0, 0, 20000)
    height = get_arg_or_env_int(args, "video_height", "SHUYING_OCR_VIDEO_HEIGHT", 0, 0, 20000)
    if width > 0 and height > 0:
        return width, height, "provided"

    ffprobe = resolve_ffprobe_path(args, source_subocr_dir)
    if ffprobe:
        try:
            result = subprocess.run(
                [
                    str(ffprobe),
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width,height",
                    "-of",
                    "json",
                    str(video),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=6,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )
            if result.returncode == 0:
                payload = json.loads(result.stdout or "{}")
                streams = payload.get("streams") or []
                if streams:
                    width = coerce_int(streams[0].get("width"), 0, 0, 20000)
                    height = coerce_int(streams[0].get("height"), 0, 0, 20000)
                    if width > 0 and height > 0:
                        return width, height, str(ffprobe)
        except Exception:
            pass

    return DEFAULT_FALLBACK_VIDEO_WIDTH, DEFAULT_FALLBACK_VIDEO_HEIGHT, "default"


def create_default_anchor_array(video, args, target_lang=LANG_AUTO, source_subocr_dir=None):
    width, height, size_source = probe_video_size(video, args, source_subocr_dir)
    text_height = min(max(int(round(height * 0.052)), 22), 72)
    buffer = (SubtitleAnchor * 1)()
    buffer[0] = SubtitleAnchor(
        max(int(width // 2), 1),
        max(int(round(height * 0.82)), 1),
        text_height,
        LANG_ZH if target_lang == LANG_AUTO else int(target_lang),
        1,
        max(int(round(width * 0.42)), text_height * 6),
        max(int(round(width * 0.18)), text_height * 3),
        max(int(round(width * 0.54)), text_height * 8),
        max(int(round(width * 0.86)), text_height * 10),
    )
    anchor_array = SubtitleAnchorArray(1, buffer)
    anchor_list = anchors_to_list(anchor_array)
    anchor_list[0]["selected_for_pipeline"] = 1
    anchor_list[0]["fallback"] = 1
    anchor_list[0]["video_width"] = int(width)
    anchor_list[0]["video_height"] = int(height)
    anchor_list[0]["size_source"] = str(size_source)
    return anchor_array, buffer, anchor_list


def progress_percent(progress):
    if progress.duration_us <= 0:
        return 0.0
    current = max(progress.current_us - progress.start_us, 0)
    return max(0.0, min(current / progress.duration_us, 1.0))


def wait_stage(dll, ctx, stage, collect_subtitles=None, timeout_sec=None):
    started_at = time.monotonic()
    while True:
        progress = dll.subocr_query_progress(ctx)
        emit(
            "progress",
            stage=stage,
            percent=progress_percent(progress),
            current_us=int(progress.current_us),
            duration_us=int(progress.duration_us),
            speed_up=float(progress.speed_up),
            finished=bool(progress.is_finished),
        )
        if collect_subtitles:
            collect_subtitles()
        if progress.is_finished:
            return True
        if timeout_sec and (time.monotonic() - started_at) >= float(timeout_sec):
            try:
                dll.subocr_stop_all(ctx)
            except Exception:
                pass
            return False
        time.sleep(0.5)


def anchors_to_list(anchor_array):
    anchors = []
    for index in range(anchor_array.size):
        anchor = anchor_array.data[index]
        anchors.append(
            {
                "center_x": int(anchor.center_x),
                "center_y": int(anchor.center_y),
                "height": int(anchor.height),
                "lang": int(anchor.lang),
                "is_primary": int(anchor.is_primary),
                "avg_width": int(anchor.avg_width),
                "min_width": int(anchor.min_width),
                "mid_width": int(anchor.mid_width),
                "max_width": int(anchor.max_width),
            }
        )
    return anchors


def anchor_width(anchor):
    return max(int(anchor.max_width), int(anchor.mid_width), int(anchor.avg_width), int(anchor.min_width), 0)


def anchor_layout(anchor, video_width=0, video_height=0):
    video_width = max(int(video_width or 0), 0)
    video_height = max(int(video_height or 0), 0)
    width = anchor_width(anchor)
    if video_width <= 0 or video_height <= 0:
        return {
            "width": width,
            "x_ratio": 0.5,
            "y_ratio": 0.82,
            "width_ratio": 0.0,
            "height_ratio": 0.0,
        }
    return {
        "width": width,
        "x_ratio": max(0.0, min(float(int(anchor.center_x)) / float(video_width), 1.0)),
        "y_ratio": max(0.0, min(float(int(anchor.center_y)) / float(video_height), 1.0)),
        "width_ratio": max(0.0, min(float(width) / float(video_width), 1.0)),
        "height_ratio": max(0.0, min(float(int(anchor.height)) / float(video_height), 1.0)),
    }


def anchor_in_band(value, band):
    return float(band[0]) <= float(value) <= float(band[1])


def is_auto_subtitle_anchor_allowed(anchor, video_width=0, video_height=0):
    if video_width <= 0 or video_height <= 0:
        return True
    layout = anchor_layout(anchor, video_width, video_height)
    x_ratio = layout["x_ratio"]
    y_ratio = layout["y_ratio"]
    width_ratio = layout["width_ratio"]
    if not anchor_in_band(y_ratio, EXPANDED_SUBTITLE_Y_BAND):
        return False
    if not anchor_in_band(x_ratio, SUBTITLE_X_SAFE_BAND):
        return False
    if width_ratio < MIN_AUTO_ANCHOR_WIDTH_RATIO:
        return False
    if not anchor_in_band(x_ratio, EDGE_TEXT_X_BAND) and width_ratio < MIN_EDGE_ANCHOR_WIDTH_RATIO:
        return False
    return True


def anchor_layout_score(anchor, target_lang=LANG_AUTO, video_width=0, video_height=0):
    layout = anchor_layout(anchor, video_width, video_height)
    x_ratio = layout["x_ratio"]
    y_ratio = layout["y_ratio"]
    width_ratio = layout["width_ratio"]
    height_ratio = layout["height_ratio"]
    score = 0
    if target_lang == LANG_ZH:
        score += 1800 if int(anchor.lang) == LANG_ZH else -1200
    else:
        score += 300 if int(anchor.is_primary) else 0
    if anchor_in_band(y_ratio, PRIMARY_SUBTITLE_Y_BAND):
        score += 2200
    elif anchor_in_band(y_ratio, EXPANDED_SUBTITLE_Y_BAND):
        score += 650
    else:
        score -= 2600
    if anchor_in_band(x_ratio, SUBTITLE_X_SAFE_BAND):
        score += 450
    else:
        score -= 1800
    center_score = max(0.0, 1.0 - abs(x_ratio - 0.5) * 2.0)
    score += int(center_score * 850)
    if width_ratio >= 0.18:
        score += 850
    elif width_ratio >= 0.08:
        score += 360
    elif width_ratio >= MIN_AUTO_ANCHOR_WIDTH_RATIO:
        score += 80
    else:
        score -= 1200
    if not anchor_in_band(x_ratio, EDGE_TEXT_X_BAND):
        score -= 2200 if width_ratio < MIN_EDGE_ANCHOR_WIDTH_RATIO else 500
    if 0.015 <= height_ratio <= 0.09:
        score += 180
    else:
        score -= 260
    score += 120 if int(anchor.is_primary) else 0
    return (score, int(anchor.center_y), layout["width"], int(anchor.height))


def anchor_signature(anchor):
    return (
        int(anchor.center_x),
        int(anchor.center_y),
        int(anchor.height),
        int(anchor.lang),
        int(anchor.avg_width),
        int(anchor.min_width),
        int(anchor.mid_width),
        int(anchor.max_width),
    )


def anchor_pipeline_rank(anchor, target_lang=LANG_AUTO, video_width=0, video_height=0):
    if video_width > 0 and video_height > 0:
        return anchor_layout_score(anchor, target_lang, video_width, video_height)
    width = anchor_width(anchor)
    if target_lang == LANG_ZH:
        return (
            1 if int(anchor.lang) == LANG_ZH else 0,
            int(anchor.center_y),
            width,
            int(anchor.is_primary),
            int(anchor.height),
        )
    return (
        int(anchor.is_primary),
        int(anchor.center_y),
        width,
        int(anchor.height),
    )


def ranked_anchor_indices(anchor_array, target_lang=LANG_AUTO, video_width=0, video_height=0):
    return sorted(
        range(anchor_array.size),
        key=lambda index: anchor_pipeline_rank(anchor_array.data[index], target_lang, video_width, video_height),
        reverse=True,
    )


def select_pipeline_anchors(anchor_array, attempted_signatures=None, target_lang=LANG_AUTO, video_width=0, video_height=0):
    if not anchor_array or anchor_array.size <= 0:
        return anchor_array, None, None
    attempted_signatures = attempted_signatures or set()
    best_index = None
    for index in ranked_anchor_indices(anchor_array, target_lang, video_width, video_height):
        anchor = anchor_array.data[index]
        if anchor_signature(anchor) in attempted_signatures:
            continue
        if not is_auto_subtitle_anchor_allowed(anchor, video_width, video_height):
            continue
        best_index = index
        break
    if best_index is None:
        return None, None, None
    buffer = (SubtitleAnchor * 1)()
    buffer[0] = anchor_array.data[best_index]
    buffer[0].is_primary = 1
    return SubtitleAnchorArray(1, buffer), buffer, best_index


def count_cjk_chars(text):
    return len(re.findall(r"[\u4e00-\u9fff]", str(text or "")))


def count_latin_letters(text):
    return len(re.findall(r"[A-Za-z]", str(text or "")))


def strip_timed_prefix(text):
    return re.sub(r"^\[[^\]]+\]\s*", "", str(text or "").strip())


def strip_ocr_language_prefix(text):
    text = str(text or "").strip()
    if not text:
        return ""
    language_words = (
        "中文",
        "简体中文",
        "繁体中文",
        "国语",
        "普通话",
        "粤语",
        "英文",
        "英语",
        "法语",
        "法詞",
        "法词",
        "日语",
        "韩语",
        "德语",
        "俄语",
        "西班牙语",
        "葡萄牙语",
        "意大利语",
        "泰语",
        "越南语",
        "阿拉伯语",
    )
    language_pattern = "|".join(map(re.escape, sorted(language_words, key=len, reverse=True)))
    prefix_pattern = rf"^[\s\[\]【】()（）<>《》]*\s*(?:{language_pattern})\s*[\])）】>:：、,，.。;\-_/\\|]+\s*"
    loose_prefix_pattern = rf"^[\s\[\]【】()（）<>《》]*\s*(?:法詞|法词)(?=[不是没无要在有你我他她它这那一二三四五六七八九十\dA-Za-z])"
    previous = None
    while previous != text:
        previous = text
        text = re.sub(prefix_pattern, "", text, count=1, flags=re.IGNORECASE).strip()
        text = re.sub(loose_prefix_pattern, "", text, count=1, flags=re.IGNORECASE).strip()
    return text


def is_probably_english_text(text):
    text = strip_ocr_language_prefix(strip_timed_prefix(text))
    if count_cjk_chars(text) > 0:
        return False
    return count_latin_letters(text) >= 2 and bool(re.search(r"[A-Za-z]{2,}", text))


def keep_text_for_target_language(text, target_lang=LANG_ZH):
    if target_lang != LANG_ZH:
        return True
    if count_cjk_chars(text) > 0:
        return True
    return not is_probably_english_text(text)


def filter_subtitle_for_target_language(subtitle, target_lang=LANG_ZH):
    if target_lang != LANG_ZH:
        return subtitle
    texts = [text for text in subtitle.get("texts", []) if keep_text_for_target_language(text, target_lang)]
    if not texts:
        return None
    return {
        "start_us": subtitle["start_us"],
        "end_us": subtitle["end_us"],
        "texts": texts,
    }


def subtitle_language_stats(lines):
    bodies = [strip_timed_prefix(line) for line in (lines or []) if str(line or "").strip()]
    text = "\n".join(bodies)
    cjk = count_cjk_chars(text)
    latin = count_latin_letters(text)
    meaningful = cjk + latin
    return {
        "lines": len(bodies),
        "cjk": cjk,
        "latin": latin,
        "cjk_ratio": (cjk / meaningful) if meaningful else 0.0,
        "english_like_lines": sum(1 for line in bodies if is_probably_english_text(line)),
    }


def should_retry_for_target_language(stats, anchor_count, attempted_count, max_attempts, target_lang=LANG_AUTO):
    if anchor_count <= attempted_count or attempted_count >= max_attempts:
        return False
    if target_lang != LANG_ZH:
        return stats["lines"] <= 0
    if stats["lines"] <= 0:
        return True
    if stats["cjk"] <= 0:
        return True
    if stats["latin"] >= 12 and stats["cjk_ratio"] < 0.25:
        return True
    if stats["english_like_lines"] >= max(2, stats["lines"] // 2):
        return True
    return False


def should_retry_for_unstable_subtitle_area(stats, used_fallback_anchor, attempted_count, max_attempts):
    if attempted_count >= max_attempts:
        return False
    lines = int(stats.get("lines", 0) or 0)
    if lines <= 0:
        return True
    if not used_fallback_anchor and lines < MIN_STABLE_NON_FALLBACK_LINES:
        return True
    return False


def is_stable_final_subtitle_result(result):
    if not isinstance(result, dict):
        return False
    stats = result.get("stats") or {}
    lines = int(stats.get("lines", 0) or 0)
    if lines <= 0:
        return False
    if result.get("used_fallback_anchor"):
        return True
    return lines >= MIN_STABLE_NON_FALLBACK_LINES


def is_better_target_result(current, best, target_lang=LANG_AUTO):
    if best is None:
        return True
    current_stats = current["stats"]
    best_stats = best["stats"]
    if target_lang != LANG_ZH:
        current_meaningful = current_stats["cjk"] + current_stats["latin"]
        best_meaningful = best_stats["cjk"] + best_stats["latin"]
        return (
            current_stats["lines"],
            current_meaningful,
            current_stats["cjk"] + current_stats["english_like_lines"],
        ) > (
            best_stats["lines"],
            best_meaningful,
            best_stats["cjk"] + best_stats["english_like_lines"],
        )
    return (
        current_stats["cjk"],
        current_stats["cjk_ratio"],
        current_stats["lines"],
    ) > (
        best_stats["cjk"],
        best_stats["cjk_ratio"],
        best_stats["lines"],
    )


def decode_ocr_text(raw):
    for encoding in ("utf-8", "gb18030", "gbk"):
        try:
            return strip_ocr_language_prefix(raw.decode(encoding).replace("\x00", "").strip())
        except UnicodeDecodeError:
            continue
    return strip_ocr_language_prefix(raw.decode("utf-8", errors="replace").replace("\x00", "").strip())


def decode_subtitle_array(dll, subtitle_array):
    subtitles = []
    try:
        for index in range(subtitle_array.size):
            sub = subtitle_array.data[index]
            texts = []
            for text_index in range(sub.cstringArray.size):
                char_array = sub.cstringArray.data[text_index]
                if char_array.data and char_array.size:
                    raw = ctypes.string_at(char_array.data, char_array.size)
                    texts.append(decode_ocr_text(raw))
                dll.charArrayFree(char_array)
            dll.CStringArrayFree(sub.cstringArray)
            clean_texts = [text for text in texts if text]
            if clean_texts:
                subtitles.append(
                    {
                        "start_us": int(sub.start_us),
                        "end_us": int(sub.end_us),
                        "texts": clean_texts,
                    }
                )
    finally:
        dll.SubtitleArrayFree(subtitle_array)
    return subtitles


def subtitle_to_lines(subtitle):
    start = us_to_stamp(subtitle["start_us"])
    end = us_to_stamp(subtitle["end_us"])
    return [f"[{start} - {end}] {text}" for text in subtitle["texts"]]


def classify_runtime_error(error):
    message = str(error or "").strip()
    lowered = message.casefold()
    error_type = type(error).__name__
    if isinstance(error, FileNotFoundError) or any(token in lowered for token in ("找不到 ocr 动态库", "找不到 ocr 模型资源", "运行库缺少文件")):
        return {
            "category": "dependency_missing",
            "retryable": False,
            "error_type": error_type,
        }
    if any(token in lowered for token in ("原生运行库加载失败", "onnxruntime", "directml", "dll", "初始化失败", "winerror")):
        return {
            "category": "runtime_compatibility",
            "retryable": True,
            "error_type": error_type,
        }
    if any(token in lowered for token in ("找不到视频文件", "视频不存在")):
        return {
            "category": "input_missing",
            "retryable": False,
            "error_type": error_type,
        }
    if any(token in lowered for token in ("没有识别到字幕区域", "没有找到可用的字幕区域", "too few subtitle lines", "wrong subtitle area")):
        return {
            "category": "subtitle_not_found",
            "retryable": False,
            "error_type": error_type,
        }
    return {
        "category": "ocr_processing",
        "retryable": False,
        "error_type": error_type,
    }


def run(args):
    video = Path(args.video).resolve()
    source_subocr_dir = Path(args.subocr_dir).resolve()
    if not video.exists():
        raise FileNotFoundError(f"找不到视频文件：{video}")

    detected_video_width, detected_video_height, _video_size_source = probe_video_size(video, args, source_subocr_dir)
    if not int(getattr(args, "video_width", 0) or 0):
        args.video_width = detected_video_width
    if not int(getattr(args, "video_height", 0) or 0):
        args.video_height = detected_video_height

    requested_fps = coerce_int(args.fps, 10, 1, 60)
    effective_fps = choose_effective_ocr_fps(requested_fps, args.min_subtitle_ms)
    anchor_scan_max_sec = choose_anchor_scan_max_sec(args)
    anchor_timeout_sec = choose_anchor_timeout_sec(args)
    args.requested_fps = requested_fps
    args.effective_fps = effective_fps
    args.safe_fps_enabled = should_use_safe_effective_fps()
    args.effective_anchor_max_sec = anchor_scan_max_sec
    args.effective_anchor_timeout_sec = anchor_timeout_sec or 0

    backend = str(getattr(args, "backend", OCR_BACKEND_AUTO) or OCR_BACKEND_AUTO).lower()
    runtime_subocr_dir = prepare_runtime_subocr_dir(source_subocr_dir, args)
    runtime_info = configure_runtime_environment(runtime_subocr_dir, args)
    runtime_info.update(build_runtime_diagnostics(source_subocr_dir, runtime_subocr_dir, args))
    runtime_info["priority"] = boost_process_priority()
    emit("diagnostic", **runtime_info)

    resources_dir = source_subocr_dir / "alg-resources"
    dll, resources_dir = load_dll(
        runtime_subocr_dir,
        resources_dir=resources_dir,
        ort_directml_dir=resolve_ort_directml_dir(args),
    )
    attempted_signatures = set()
    best_result = None
    max_attempts = max(1, int(args.max_anchor_attempts))
    target_lang = LANG_ZH if getattr(args, "target_language", "auto") == "zh" else LANG_AUTO
    effective_device = -1 if backend == OCR_BACKEND_CPU else int(args.device)

    for attempt in range(1, max_attempts + 1):
        ctx = None
        anchors = None
        pipeline_anchors = None
        pipeline_anchor_buffer = None
        all_lines = []
        try:
            emit("status", message="正在加载望言 OCR 模型" if attempt == 1 else "正在重新加载 OCR 模型并切换字幕区域")
            ctx = dll.subocr_init(encode_path(resources_dir), effective_device)
            if not ctx:
                raise RuntimeError("望言 OCR 初始化失败")

            emit("status", message="正在快速定位字幕区域")
            ret = dll.subocr_start_predet(ctx, encode_path(video), int(anchor_scan_max_sec), LANG_ZH)
            if ret != 0:
                emit("status", message=f"字幕区域分析已启动（返回值 {ret}）")
            predet_finished = wait_stage(dll, ctx, "anchors", timeout_sec=anchor_timeout_sec)

            anchors = dll.subocr_query_anchors(ctx)
            anchor_count = int(anchors.size)
            used_fallback_anchor = False
            if anchor_count > 0:
                pipeline_anchors, pipeline_anchor_buffer, selected_anchor_index = select_pipeline_anchors(
                    anchors,
                    attempted_signatures,
                    target_lang,
                    int(args.video_width),
                    int(args.video_height),
                )
                if selected_anchor_index is None:
                    pipeline_anchors, pipeline_anchor_buffer, anchor_list = create_default_anchor_array(
                        video,
                        args,
                        target_lang,
                        source_subocr_dir,
                    )
                    default_signature = anchor_signature(pipeline_anchor_buffer[0])
                    if default_signature in attempted_signatures:
                        break
                    selected_anchor_index = 0
                    anchor_count = 1
                    used_fallback_anchor = True
                    attempted_signatures.add(default_signature)
                    anchor_list[0]["attempt"] = attempt
                    anchor_list[0]["fallback_reason"] = "no_safe_auto_anchor"
                    emit("status", message="自动锚点候选不在字幕安全区，已改用画面下方默认字幕区")
                else:
                    attempted_signatures.add(anchor_signature(pipeline_anchor_buffer[0]))
                    for index in range(anchors.size):
                        anchors.data[index].is_primary = 1 if index == selected_anchor_index else 0
                    anchor_list = anchors_to_list(anchors)
                    anchor_list[selected_anchor_index]["selected_for_pipeline"] = 1
                    anchor_list[selected_anchor_index]["attempt"] = attempt
                    if not predet_finished:
                        anchor_list[selected_anchor_index]["partial_scan"] = 1
                        emit("status", message="快速定位超时，已保留已找到的字幕区域继续识别")
            if anchor_count <= 0:
                pipeline_anchors, pipeline_anchor_buffer, anchor_list = create_default_anchor_array(
                    video,
                    args,
                    target_lang,
                    source_subocr_dir,
                )
                selected_anchor_index = 0
                anchor_count = 1
                used_fallback_anchor = True
                attempted_signatures.add(anchor_signature(pipeline_anchor_buffer[0]))
                anchor_list[0]["attempt"] = attempt
                emit("status", message="未在快速采样中找到字幕区域，改用画面下方默认字幕区继续识别")
            emit("anchors", count=int(anchor_count), anchors=anchor_list)

            if not predet_finished:
                if anchors is not None:
                    dll.SubtitleAnchorArrayFree(anchors)
                    anchors = None
                if ctx:
                    dll.subocr_deinit(ctx)
                    ctx = None
                if args.mode != "anchors":
                    emit("status", message="正在重新加载 OCR 模型并继续提取")
                    ctx = dll.subocr_init(encode_path(resources_dir), effective_device)
                    if not ctx:
                        raise RuntimeError("望言 OCR 初始化失败")

            if args.mode == "anchors":
                message = "快速定位未找到稳定区域，已生成默认字幕区" if used_fallback_anchor else f"锚点分析完成，找到 {anchor_count} 个字幕区域"
                emit("done", text="", message=message)
                return

            if attempt == 1 and effective_fps != requested_fps:
                emit(
                    "status",
                    message=f"OCR 已按最短字幕时长启用安全有效 FPS：{requested_fps}->{effective_fps}",
                )
            if attempt == 1:
                emit("status", message="正在提取字幕")
            else:
                emit("status", message=f"正在使用第 {attempt} 个候选字幕区域重新提取")
            ret = dll.subocr_start_pipeline(ctx, encode_path(video), int(effective_fps), pipeline_anchors, int(args.min_subtitle_ms) * 1000)
            if ret != 0:
                emit("status", message=f"字幕提取已启动（返回值 {ret}）")

            def collect_new():
                subtitle_array = dll.subocr_query_new_subtitles(ctx)
                new_subtitles = decode_subtitle_array(dll, subtitle_array)
                for subtitle in new_subtitles:
                    subtitle = filter_subtitle_for_target_language(subtitle, target_lang)
                    if not subtitle:
                        continue
                    lines = subtitle_to_lines(subtitle)
                    all_lines.extend(lines)
                    emit("subtitle", subtitle=subtitle, lines=lines, total=len(all_lines))

            wait_stage(dll, ctx, "pipeline", collect_subtitles=collect_new)
            collect_new()
            all_lines = list(dict.fromkeys(line for line in all_lines if line.strip()))
            stats = subtitle_language_stats(all_lines)
            current_result = {
                "lines": all_lines,
                "stats": stats,
                "used_fallback_anchor": bool(used_fallback_anchor),
            }
            if is_better_target_result(current_result, best_result, target_lang):
                best_result = current_result
            if should_retry_for_unstable_subtitle_area(stats, used_fallback_anchor, len(attempted_signatures), max_attempts):
                emit(
                    "reset_subtitles",
                    message="当前字幕区域识别结果过少，正在自动切换字幕区域重试",
                    attempt=attempt + 1,
                )
                continue
            if should_retry_for_target_language(stats, int(anchor_count), len(attempted_signatures), max_attempts, target_lang):
                retry_message = (
                    "检测到当前区域不像中文字幕，正在自动切换字幕区域重试"
                    if target_lang == LANG_ZH
                    else "当前字幕区域没有稳定识别到字幕，正在自动切换字幕区域重试"
                )
                emit(
                    "reset_subtitles",
                    message=retry_message,
                    attempt=attempt + 1,
                )
                continue
            emit("done", text="\n".join(all_lines), message=f"字幕提取完成，共 {len(all_lines)} 条")
            return
        finally:
            if anchors is not None:
                dll.SubtitleAnchorArrayFree(anchors)
            if ctx:
                try:
                    dll.subocr_stop_all(ctx)
                except Exception:
                    pass
                dll.subocr_deinit(ctx)

    if best_result is not None:
        if not is_stable_final_subtitle_result(best_result):
            raise RuntimeError("OCR only recognized too few subtitle lines; suspected wrong subtitle area")
        lines = best_result["lines"]
        emit("done", text="\n".join(lines), message=f"字幕提取完成，共 {len(lines)} 条")
        return
    raise RuntimeError("没有找到可用的字幕区域")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Run local Wangyan SubtitleOCR from CineFlow.")
    parser.add_argument("--video", required=True)
    parser.add_argument("--subocr-dir", required=True)
    parser.add_argument("--mode", choices=("pipeline", "anchors"), default="pipeline")
    parser.add_argument("--fps", type=int, default=12)
    parser.add_argument("--min-subtitle-ms", type=int, default=250)
    parser.add_argument("--max-sec", type=int, default=1200)
    parser.add_argument("--anchor-max-sec", type=int, default=None)
    parser.add_argument("--anchor-timeout-sec", type=int, default=None)
    parser.add_argument("--video-width", type=int, default=0)
    parser.add_argument("--video-height", type=int, default=0)
    parser.add_argument("--ffprobe-path", default=os.environ.get("SHUYING_FFPROBE_PATH", ""))
    parser.add_argument("--device", type=int, default=0)
    parser.add_argument("--max-anchor-attempts", type=int, default=MAX_PIPELINE_ANCHOR_ATTEMPTS)
    parser.add_argument("--target-language", choices=("auto", "zh"), default="auto")
    parser.add_argument("--ort-directml-dir", default=os.environ.get("SHUYING_ORT_DIRECTML_DIR", ""))
    parser.add_argument("--backend", choices=(OCR_BACKEND_AUTO, OCR_BACKEND_CPU), default=get_default_ocr_backend())
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    try:
        run(args)
    except Exception as error:
        details = classify_runtime_error(error)
        emit(
            "error",
            message=str(error),
            backend=str(getattr(args, "backend", OCR_BACKEND_AUTO) or OCR_BACKEND_AUTO),
            **details,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
