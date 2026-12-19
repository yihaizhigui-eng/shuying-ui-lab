# -*- coding: utf-8 -*-
"""ASR, subtitle OCR, FFmpeg and whisper runtime helpers."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path


_GPU_HARDWARE_PROFILE_CACHE = None
WHISPER_CPP_VULKAN_MARKERS = (
    "vulkan",
    "ggml-vulkan",
    "ggml_vulkan",
    "vk_khr",
)
WHISPER_CPP_OPENVINO_MARKERS = (
    "openvino",
    "ov-e-device",
    "ov_e_device",
)
WHISPER_CPP_HIP_MARKERS = (
    "hip",
    "rocm",
    "ggml-hip",
    "ggml_hip",
)
WHISPER_CPP_CUDA_MARKERS = (
    "cuda",
    "cublas",
    "ggml-cuda",
    "ggml_cuda",
)


def _background_creationflags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" and hasattr(subprocess, "CREATE_NO_WINDOW") else 0


def classify_gpu_vendor(name):
    text = str(name or "").strip().lower()
    if not text:
        return "unknown"
    if any(token in text for token in ("nvidia", "geforce", "quadro", "tesla", "rtx", "gtx")):
        return "nvidia"
    if any(token in text for token in ("amd", "radeon", "rx ", "vega", "firepro")):
        return "amd"
    if any(token in text for token in ("intel", "iris", "uhd graphics", "arc graphics")):
        return "intel"
    return "unknown"


def _dedupe_texts(items):
    unique = []
    seen = set()
    for item in items or ():
        text = str(item or "").strip()
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(text)
    return unique


def _run_gpu_probe_command(command, timeout=3):
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_background_creationflags(),
            timeout=timeout,
        )
    except Exception:
        return []
    if result.returncode != 0:
        return []
    lines = []
    for raw in str(result.stdout or "").splitlines():
        line = raw.strip()
        if not line or line.lower() in {"name", "caption"}:
            continue
        lines.append(line)
    return lines


def _probe_windows_gpu_names():
    if os.name != "nt":
        return []
    powershell_names = _run_gpu_probe_command(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }",
        ],
        timeout=4,
    )
    if powershell_names:
        return _dedupe_texts(powershell_names)
    wmic_names = _run_gpu_probe_command(
        ["wmic", "path", "win32_VideoController", "get", "Name"],
        timeout=4,
    )
    if wmic_names:
        return _dedupe_texts(wmic_names)
    try:
        import winreg

        names = []
        root_path = r"SYSTEM\CurrentControlSet\Control\Video"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root_path) as root_key:
            index = 0
            while True:
                try:
                    guid = winreg.EnumKey(root_key, index)
                except OSError:
                    break
                index += 1
                for child in ("0000", "0001"):
                    try:
                        with winreg.OpenKey(root_key, f"{guid}\\{child}") as adapter_key:
                            for value_name in ("DriverDesc", "HardwareInformation.AdapterString"):
                                try:
                                    value, _value_type = winreg.QueryValueEx(adapter_key, value_name)
                                    if isinstance(value, bytes):
                                        value = value.decode("utf-16-le", errors="ignore").strip("\x00")
                                    names.append(value)
                                except OSError:
                                    continue
                    except OSError:
                        continue
        return _dedupe_texts(names)
    except Exception:
        return []


def probe_gpu_hardware_profile(force=False):
    global _GPU_HARDWARE_PROFILE_CACHE
    if _GPU_HARDWARE_PROFILE_CACHE is not None and not force:
        return dict(_GPU_HARDWARE_PROFILE_CACHE)
    names = _probe_windows_gpu_names()
    adapters = [{"name": name, "vendor": classify_gpu_vendor(name)} for name in names]
    vendors = sorted({item["vendor"] for item in adapters if item["vendor"] != "unknown"})
    profile = {
        "adapters": adapters,
        "names": names,
        "vendors": vendors,
        "nvidia": "nvidia" in vendors,
        "amd": "amd" in vendors,
        "intel": "intel" in vendors,
        "primary_vendor": vendors[0] if vendors else "unknown",
        "source": "windows-video-controller" if names else "unavailable",
    }
    _GPU_HARDWARE_PROFILE_CACHE = dict(profile)
    return profile


def get_ctranslate2_cuda_device_count():
    try:
        import ctranslate2

        return int(ctranslate2.get_cuda_device_count())
    except Exception:
        return None


def should_try_fast_asr_for_hardware(profile=None, cuda_device_count=None):
    policy = os.environ.get("SHUYING_FAST_ASR_HARDWARE_POLICY", "auto").strip().lower()
    if policy in {"force", "always", "1", "true", "yes", "on"}:
        return True
    if policy in {"off", "disabled", "disable", "0", "false", "no"}:
        return False
    if cuda_device_count is None and profile is None:
        cuda_device_count = get_ctranslate2_cuda_device_count()
    if cuda_device_count is not None:
        return cuda_device_count > 0
    profile = profile or probe_gpu_hardware_profile()
    if profile.get("nvidia"):
        return True
    if profile.get("amd") or profile.get("intel"):
        return False
    return True


def should_use_fast_asr_cpu_for_hardware(profile=None, cuda_device_count=None):
    policy = os.environ.get("SHUYING_FAST_ASR_CPU_FALLBACK", "auto").strip().lower()
    if policy in {"off", "disabled", "disable", "0", "false", "no"}:
        return False
    if policy in {"force", "always", "1", "true", "yes", "on"}:
        return True
    if cuda_device_count is None:
        cuda_device_count = get_ctranslate2_cuda_device_count()
    if cuda_device_count is not None and cuda_device_count > 0:
        return False
    profile = profile or probe_gpu_hardware_profile()
    if profile.get("nvidia") and not profile.get("amd") and not profile.get("intel"):
        return False
    return bool(profile.get("amd") or profile.get("intel") or not profile.get("vendors"))


def get_subocr_dir(extra_resources, base_dir):
    candidates = []
    if extra_resources:
        candidates.append(Path(extra_resources) / "subocr")
    candidates.extend(
        [
            Path(base_dir) / "runtime_local" / "resources" / "extra_resources" / "subocr",
            Path(base_dir) / "subocr",
            Path(base_dir) / "resources" / "subocr",
        ]
    )
    for path in candidates:
        if (path / "subocr.dll").exists() and (path / "alg-resources").exists():
            return path.resolve()
    return None


def get_ffmpeg_path(extra_resources, base_dir):
    candidates = []
    if extra_resources:
        candidates.append(Path(extra_resources) / "ffmpeg" / "ffmpeg.exe")
    candidates.extend(
        [
            Path(base_dir) / "runtime_local" / "resources" / "extra_resources" / "ffmpeg" / "ffmpeg.exe",
            Path(base_dir) / "ffmpeg.exe",
            Path(base_dir) / "ffmpeg" / "ffmpeg.exe",
            Path(base_dir) / "resources" / "ffmpeg" / "ffmpeg.exe",
        ]
    )
    for path in candidates:
        if path.exists():
            return path.resolve()
    return None


def get_ffprobe_path(ffmpeg, extra_resources, base_dir):
    candidates = []
    if ffmpeg:
        candidates.append(Path(ffmpeg).with_name("ffprobe.exe"))
    if extra_resources:
        candidates.append(Path(extra_resources) / "ffmpeg" / "ffprobe.exe")
    candidates.extend(
        [
            Path(base_dir) / "runtime_local" / "resources" / "extra_resources" / "ffmpeg" / "ffprobe.exe",
            Path(base_dir) / "ffprobe.exe",
            Path(base_dir) / "ffmpeg" / "ffprobe.exe",
            Path(base_dir) / "resources" / "ffmpeg" / "ffprobe.exe",
        ]
    )
    for path in candidates:
        if path.exists():
            return path.resolve()
    return None


def get_faster_whisper_model_path(vendor_dirs, base_dir, extra_resources):
    bundle_dir = Path(getattr(sys, "_MEIPASS", base_dir))
    candidates = [Path(vendor_dir) / "faster_whisper_models" / "large-v3-turbo" for vendor_dir in vendor_dirs]
    candidates.extend(
        [
            bundle_dir / "runtime_local" / "deps" / "vendor" / "faster_whisper_models" / "large-v3-turbo",
            bundle_dir / "runtime_local" / "resources" / "extra_resources" / "faster_whisper_models" / "large-v3-turbo",
            Path(base_dir) / "runtime_local" / "deps" / "vendor" / "faster_whisper_models" / "large-v3-turbo",
            Path(base_dir) / "runtime_local" / "resources" / "extra_resources" / "faster_whisper_models" / "large-v3-turbo",
            bundle_dir / "vendor" / "faster_whisper_models" / "large-v3-turbo",
            Path(base_dir) / "faster_whisper_models" / "large-v3-turbo",
            Path(base_dir) / "resources" / "faster_whisper_models" / "large-v3-turbo",
        ]
    )
    if extra_resources:
        candidates.append(Path(extra_resources) / "faster_whisper_models" / "large-v3-turbo")
    for path in candidates:
        model_file = path / "model.bin"
        if path.exists() and model_file.exists():
            return path.resolve()
    return None


def is_local_model_dir(path):
    try:
        path = Path(path)
        return path.exists() and path.is_dir() and any(path.iterdir())
    except OSError:
        return False


def get_funasr_model_base_dirs(vendor_dirs, base_dir, extra_resources):
    bundle_dir = Path(getattr(sys, "_MEIPASS", base_dir))
    candidates = []
    for vendor_dir in vendor_dirs:
        candidates.append(Path(vendor_dir) / "funasr_models")
    candidates.extend(
        [
            bundle_dir / "runtime_local" / "deps" / "vendor" / "funasr_models",
            bundle_dir / "runtime_local" / "resources" / "extra_resources" / "funasr_models",
            Path(base_dir) / "runtime_local" / "deps" / "vendor" / "funasr_models",
            Path(base_dir) / "runtime_local" / "resources" / "extra_resources" / "funasr_models",
            bundle_dir / "vendor" / "funasr_models",
            bundle_dir / "extra_resources" / "funasr_models",
            Path(base_dir) / "vendor" / "funasr_models",
            Path(base_dir) / "extra_resources" / "funasr_models",
            Path(base_dir) / "resources" / "funasr_models",
        ]
    )
    if extra_resources:
        candidates.append(Path(extra_resources) / "funasr_models")
    unique = []
    seen = set()
    for path in candidates:
        try:
            resolved = path.resolve()
        except OSError:
            resolved = path
        key = str(resolved).lower()
        if key in seen:
            continue
        seen.add(key)
        if resolved.exists():
            unique.append(resolved)
    return unique


def find_funasr_model_dir(base_dirs, names):
    for base in base_dirs:
        for name in names:
            path = Path(base) / name
            if is_local_model_dir(path):
                return path.resolve()
    return None


def has_package(module_name):
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ImportError, AttributeError, ValueError):
        return False


def env_feature_enabled(name, default="1"):
    value = os.environ.get(name, default).strip().lower()
    return value not in {"0", "false", "off", "no", "disable", "disabled"}


def get_asr_model_identity(use_funasr, funasr_model, use_faster_whisper, faster_model, fallback_model=None):
    if use_funasr:
        return funasr_model
    if use_faster_whisper:
        return faster_model
    return fallback_model


def get_asr_model_label(model_path, missing_label):
    if not model_path:
        return missing_label
    path = Path(model_path)
    return path.name or str(path)


def get_asr_model_speed_tier(model_path):
    name = Path(str(model_path or "")).name.lower()
    if not name:
        return "unknown"
    if "large" in name:
        return "large"
    if "medium" in name:
        return "medium"
    if "small" in name:
        return "small"
    if "base" in name or "tiny" in name:
        return "base"
    return "unknown"


def estimate_asr_expected_seconds(audio_seconds, model_path=None, backend=""):
    try:
        audio_seconds = max(float(audio_seconds or 0.0), 0.0)
    except (TypeError, ValueError):
        audio_seconds = 0.0
    backend_text = str(backend or "").lower()
    tier = get_asr_model_speed_tier(model_path)
    if "faster-whisper" in backend_text and "cpu" in backend_text:
        realtime_factor = 1.15 if tier in {"large", "unknown"} else 0.75
    elif "funasr" in backend_text:
        realtime_factor = 0.55
    elif any(token in backend_text for token in ("cuda", "directml", "openvino", "vulkan", "hip", "rocm")):
        realtime_factor = 0.35
    else:
        realtime_factor = {
            "base": 0.45,
            "small": 0.85,
            "medium": 1.55,
            "large": 2.60,
            "unknown": 1.40,
        }.get(tier, 1.40)
    return max(60.0, min(21600.0, audio_seconds * realtime_factor + 120.0 if audio_seconds else 1800.0))


def is_runner_command(command, flag, script_name):
    joined = " ".join(str(part) for part in command or [])
    return flag in joined or script_name in joined


def asr_output_has_content(output_base):
    output_base = Path(output_base)
    for suffix in (".srt", ".txt"):
        path = output_base.with_suffix(suffix)
        try:
            if path.exists() and path.stat().st_size > 0:
                return True
        except OSError:
            continue
    return False


def cleanup_asr_outputs(output_base):
    output_base = Path(output_base)
    for suffix in (".srt", ".txt"):
        path = output_base.with_suffix(suffix)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass


def should_use_whisper_cpp_gpu(executable=None, resource_dir=None, profile=None):
    value = os.environ.get("SHUYING_WHISPER_CPP_GPU", "1").strip().lower()
    if value in {"0", "false", "off", "no", "disable", "disabled", "cpu"}:
        return False
    forced_backend = value in {"force", "always", "gpu", "openvino", "vulkan", "hip", "rocm", "cuda"}
    profile = profile or probe_gpu_hardware_profile()
    backend = get_whisper_cpp_backend_for_hardware(executable, resource_dir, profile=profile)
    if forced_backend:
        return backend != "cpu"
    if profile.get("amd") and not profile.get("nvidia"):
        return backend in {"vulkan", "hip"}
    if profile.get("intel") and not profile.get("nvidia"):
        return backend in {"openvino", "vulkan"}
    if profile.get("nvidia"):
        return backend in {"cuda", "vulkan"}
    return backend in {"cuda", "vulkan", "hip"}


def get_whisper_cpp_openvino_device():
    value = os.environ.get("SHUYING_WHISPER_OPENVINO_DEVICE", "GPU").strip()
    return value or "GPU"


def get_whisper_resource_dir(vendor_dirs, base_dir, extra_resources):
    candidates = [Path(vendor_dir) / "whisper" for vendor_dir in vendor_dirs]
    candidates.extend(
        [
            Path(base_dir) / "runtime_local" / "resources" / "extra_resources" / "whisper",
            Path(base_dir) / "runtime_local" / "deps" / "vendor" / "whisper",
            Path(base_dir) / "extra_resources" / "whisper",
            Path(base_dir) / "resources" / "extra_resources" / "whisper",
            Path(base_dir) / "whisper",
            Path(base_dir) / "resources" / "whisper",
            Path(extra_resources) / "whisper" if extra_resources else None,
        ]
    )
    for path in candidates:
        if path and path.exists():
            return path.resolve()
    return None


def get_whisper_cpp_executable(resource_dir, os_name):
    if not resource_dir:
        return None
    profile = probe_gpu_hardware_profile()
    if os_name == "nt":
        gpu_names = []
        if profile.get("amd") and not profile.get("nvidia"):
            gpu_names = [
                "whisper-cli-vulkan.exe",
                "whisper-vulkan.exe",
                "main-vulkan.exe",
                "whisper-cli-hip.exe",
                "whisper-hip.exe",
                "main-hip.exe",
            ]
        elif profile.get("intel") and not profile.get("nvidia"):
            gpu_names = [
                "whisper-cli-openvino.exe",
                "whisper-openvino.exe",
                "main-openvino.exe",
                "whisper-cli-vulkan.exe",
                "whisper-vulkan.exe",
                "main-vulkan.exe",
            ]
        elif profile.get("nvidia"):
            gpu_names = [
                "whisper-cli-cuda.exe",
                "whisper-cuda.exe",
                "main-cuda.exe",
                "whisper-cli-vulkan.exe",
                "whisper-vulkan.exe",
                "main-vulkan.exe",
            ]
        names = [*gpu_names, "whisper-cli.exe", "main.exe", "whisper.exe"]
    else:
        gpu_names = []
        if profile.get("amd") and not profile.get("nvidia"):
            gpu_names = [
                "whisper-cli-vulkan",
                "whisper-vulkan",
                "main-vulkan",
                "whisper-cli-hip",
                "whisper-hip",
                "main-hip",
            ]
        elif profile.get("nvidia"):
            gpu_names = [
                "whisper-cli-cuda",
                "whisper-cuda",
                "main-cuda",
                "whisper-cli-vulkan",
                "whisper-vulkan",
                "main-vulkan",
            ]
        names = [*gpu_names, "whisper-cli", "main", "whisper"]
    candidates = []
    for name in names:
        candidates.append(Path(resource_dir) / name)
        candidates.append(Path(resource_dir) / "bin" / name)
    seen = set()
    for path in candidates:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        if path.exists():
            return path.resolve()
    return None


def _path_mentions_any_marker(path, markers, max_bytes=64 * 1024 * 1024):
    path = Path(path)
    name = path.name.lower()
    if any(marker in name for marker in markers):
        return True
    try:
        if not path.is_file() or path.stat().st_size > max_bytes:
            return False
        data = path.read_bytes().lower()
    except OSError:
        return False
    return any(marker.encode("ascii", errors="ignore") in data for marker in markers)


def _resource_dir_has_backend_marker(resource_dir, markers):
    if not resource_dir:
        return False
    root = Path(resource_dir)
    if not root.exists():
        return False
    for child in root.glob("*"):
        if child.is_file() and _path_mentions_any_marker(child, markers):
            return True
    bin_dir = root / "bin"
    if bin_dir.exists():
        for child in bin_dir.glob("*"):
            if child.is_file() and _path_mentions_any_marker(child, markers):
                return True
    return False


def classify_whisper_cpp_backend(executable=None, resource_dir=None):
    paths = []
    if executable:
        paths.append(Path(executable))
    if resource_dir:
        root = Path(resource_dir)
        for name in ("whisper.dll", "ggml.dll", "ggml-base.dll", "ggml-cpu.dll"):
            paths.append(root / name)
            paths.append(root / "bin" / name)
    name_groups = (
        ("vulkan", WHISPER_CPP_VULKAN_MARKERS),
        ("hip", WHISPER_CPP_HIP_MARKERS),
        ("openvino", WHISPER_CPP_OPENVINO_MARKERS),
        ("cuda", WHISPER_CPP_CUDA_MARKERS),
    )
    for backend, markers in name_groups:
        if any(any(marker in path.name.lower() for marker in markers) for path in paths):
            return backend
    marker_groups = (
        ("vulkan", WHISPER_CPP_VULKAN_MARKERS),
        ("hip", WHISPER_CPP_HIP_MARKERS),
        ("openvino", WHISPER_CPP_OPENVINO_MARKERS),
        ("cuda", WHISPER_CPP_CUDA_MARKERS),
    )
    for backend, markers in marker_groups:
        if any(_path_mentions_any_marker(path, markers) for path in paths):
            return backend
        if _resource_dir_has_backend_marker(resource_dir, markers):
            return backend
    return "cpu"


def get_whisper_cpp_backend_for_hardware(executable=None, resource_dir=None, profile=None):
    backend = classify_whisper_cpp_backend(executable, resource_dir)
    profile = profile or probe_gpu_hardware_profile()
    if profile.get("amd") and not profile.get("nvidia"):
        return backend if backend in {"vulkan", "hip"} else "cpu"
    if profile.get("intel") and not profile.get("nvidia"):
        return backend if backend in {"openvino", "vulkan"} else "cpu"
    if profile.get("nvidia"):
        return backend if backend in {"cuda", "vulkan"} else "cpu"
    return backend


def describe_whisper_cpp_backend(executable=None, resource_dir=None, profile=None):
    backend = get_whisper_cpp_backend_for_hardware(executable, resource_dir, profile)
    if backend == "vulkan":
        return "whisper.cpp Vulkan GPU"
    if backend == "hip":
        return "whisper.cpp AMD HIP/ROCm GPU"
    if backend == "cuda":
        return "whisper.cpp CUDA GPU"
    if backend == "openvino":
        return f"whisper.cpp OpenVINO GPU 设备={get_whisper_cpp_openvino_device()}"
    return "whisper.cpp CPU 兼容模式"


def find_whisper_model_path(resource_dir, model_names):
    if not resource_dir:
        return None
    resource_dir = Path(resource_dir)
    candidates = []
    for name in model_names:
        candidates.append(resource_dir / name)
        candidates.append(resource_dir / "models" / name)
    candidates.extend(sorted(resource_dir.glob("*.bin")))
    model_dir = resource_dir / "models"
    if model_dir.exists():
        candidates.extend(sorted(model_dir.glob("*.bin")))
    for path in candidates:
        if path.exists():
            return path.resolve()
    return None


def get_whisper_model_path(resource_dir):
    model_names = [
        "ggml-large-v3-turbo.bin",
        "ggml-large-v3-turbo-q8_0.bin",
        "ggml-large-v3-turbo-q5_0.bin",
        "ggml-large-v3.bin",
        "ggml-large-v3-q8_0.bin",
        "ggml-large-v3-q5_0.bin",
        "ggml-large-v2.bin",
        "ggml-large-v2-q8_0.bin",
        "ggml-large-v2-q5_0.bin",
        "ggml-large.bin",
        "ggml-medium.bin",
        "ggml-medium-q8_0.bin",
        "ggml-medium-q5_0.bin",
        "ggml-small.bin",
        "ggml-small-q5_1.bin",
        "ggml-base.bin",
        "ggml-base-q5_1.bin",
    ]
    return find_whisper_model_path(resource_dir, model_names)


def get_whisper_cpu_fallback_model_path(resource_dir, profile=None):
    profile = str(profile or os.environ.get("SHUYING_WHISPER_CPU_PROFILE", "fast")).strip().lower()
    if profile in {"best", "large", "quality", "accurate"}:
        model_names = [
            "ggml-large-v3-turbo-q5_0.bin",
            "ggml-large-v3-turbo-q8_0.bin",
            "ggml-large-v3-turbo.bin",
            "ggml-small-q5_1.bin",
            "ggml-base.bin",
            "ggml-base-q5_1.bin",
        ]
    elif profile in {"balanced", "medium", "normal"}:
        model_names = [
            "ggml-small-q5_1.bin",
            "ggml-small.bin",
            "ggml-base.bin",
            "ggml-base-q5_1.bin",
            "ggml-large-v3-turbo-q5_0.bin",
        ]
    else:
        model_names = [
            "ggml-base.bin",
            "ggml-base-q5_1.bin",
            "ggml-small-q5_1.bin",
            "ggml-small.bin",
            "ggml-large-v3-turbo-q5_0.bin",
        ]
    return find_whisper_model_path(resource_dir, model_names) or get_whisper_model_path(resource_dir)
