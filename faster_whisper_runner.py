# -*- coding: utf-8 -*-
import argparse
import os
import sys
from pathlib import Path


def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = get_base_dir()
_DLL_DIRECTORY_HANDLES = []


def unique_existing_paths(candidates):
    unique = []
    seen = set()
    for path in candidates:
        try:
            resolved = Path(path).resolve()
        except OSError:
            resolved = Path(path)
        key = str(resolved).lower()
        if key in seen:
            continue
        seen.add(key)
        if resolved.exists():
            unique.append(resolved)
    return unique


def get_vendor_dirs():
    bundle_dir = Path(getattr(sys, "_MEIPASS", BASE_DIR))
    module_dir = Path(__file__).resolve().parent
    candidates = [
        BASE_DIR / "runtime_local" / "deps" / "vendor",
        bundle_dir / "runtime_local" / "deps" / "vendor",
        module_dir / "runtime_local" / "deps" / "vendor",
        BASE_DIR / "vendor",
        bundle_dir / "vendor",
        module_dir / "vendor",
    ]
    return unique_existing_paths(candidates)


def get_onnxruntime_accel_dirs():
    bundle_dir = Path(getattr(sys, "_MEIPASS", BASE_DIR))
    module_dir = Path(__file__).resolve().parent
    candidates = [
        BASE_DIR / "runtime_local" / "deps" / "vendor_onnxruntime_directml",
        bundle_dir / "runtime_local" / "deps" / "vendor_onnxruntime_directml",
        module_dir / "runtime_local" / "deps" / "vendor_onnxruntime_directml",
        BASE_DIR / "vendor_onnxruntime_directml",
        bundle_dir / "vendor_onnxruntime_directml",
        module_dir / "vendor_onnxruntime_directml",
    ]
    return unique_existing_paths(candidates)


VENDOR_DIRS = get_vendor_dirs()
VENDOR_DIR = VENDOR_DIRS[0] if VENDOR_DIRS else BASE_DIR / "vendor"
for vendor_dir in reversed(VENDOR_DIRS):
    sys.path.insert(0, str(vendor_dir))
ONNXRUNTIME_ACCEL_DIRS = get_onnxruntime_accel_dirs()
for accel_dir in reversed(ONNXRUNTIME_ACCEL_DIRS):
    sys.path.insert(0, str(accel_dir))


def add_dll_directory(path):
    path = Path(path)
    if not path.exists():
        return
    text = str(path)
    os.environ["PATH"] = text + os.pathsep + os.environ.get("PATH", "")
    if hasattr(os, "add_dll_directory"):
        try:
            _DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(text))
        except OSError:
            pass


def configure_runtime_paths():
    for vendor_dir in VENDOR_DIRS:
        add_dll_directory(vendor_dir)
        for path in (
            vendor_dir / "ctranslate2",
            vendor_dir / "av.libs",
            vendor_dir / "nvidia" / "cublas" / "bin",
            vendor_dir / "nvidia" / "cuda_nvrtc" / "bin",
            vendor_dir / "nvidia" / "cudnn" / "bin",
        ):
            add_dll_directory(path)
    for accel_dir in ONNXRUNTIME_ACCEL_DIRS:
        add_dll_directory(accel_dir)
        add_dll_directory(accel_dir / "onnxruntime" / "capi")


def format_srt_time(seconds):
    ms_total = max(int(round(float(seconds or 0.0) * 1000)), 0)
    ms = ms_total % 1000
    total_seconds = ms_total // 1000
    sec = total_seconds % 60
    total_minutes = total_seconds // 60
    minute = total_minutes % 60
    hour = total_minutes // 60
    return f"{hour:02d}:{minute:02d}:{sec:02d},{ms:03d}"


def write_outputs(segments, output_base, write_txt=False, write_srt=False):
    output_base = Path(output_base)
    output_base.parent.mkdir(parents=True, exist_ok=True)
    cleaned = []
    for item in segments:
        text = str(getattr(item, "text", "") or "").strip()
        if not text:
            continue
        start = max(float(getattr(item, "start", 0.0) or 0.0), 0.0)
        end = max(float(getattr(item, "end", start) or start), start)
        cleaned.append((start, end, text))
    if write_txt:
        output_base.with_suffix(".txt").write_text("\n".join(text for _start, _end, text in cleaned), encoding="utf-8")
    if write_srt:
        blocks = []
        for index, (start, end, text) in enumerate(cleaned, 1):
            blocks.append(f"{index}\n{format_srt_time(start)} --> {format_srt_time(end)}\n{text}")
        output_base.with_suffix(".srt").write_text("\n\n".join(blocks), encoding="utf-8")
    return cleaned


def transcribe_once(args, device, compute_type):
    from faster_whisper import WhisperModel

    model = WhisperModel(
        str(args.model),
        device=device,
        compute_type=compute_type,
        cpu_threads=max(int(args.threads or 1), 1),
        num_workers=1,
        local_files_only=True,
    )
    segments, info = model.transcribe(
        str(args.file),
        language=args.language,
        task="transcribe",
        beam_size=max(int(args.beam_size or 5), 1),
        best_of=max(int(args.best_of or 5), 1),
        initial_prompt=args.prompt or None,
        vad_filter=False,
        condition_on_previous_text=True,
        word_timestamps=False,
    )
    return list(segments), info


def parse_args(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("-m", "--model", required=True)
    parser.add_argument("-f", "--file", required=True)
    parser.add_argument("-l", "--language", default="zh")
    parser.add_argument("--prompt", default="")
    parser.add_argument("-t", "--threads", type=int, default=max((os.cpu_count() or 4) - 1, 1))
    parser.add_argument("-bo", "--best-of", dest="best_of", type=int, default=5)
    parser.add_argument("-bs", "--beam-size", dest="beam_size", type=int, default=5)
    parser.add_argument("-otxt", "--output-txt", action="store_true")
    parser.add_argument("-osrt", "--output-srt", action="store_true")
    parser.add_argument("-of", "--output-file", required=True)
    parser.add_argument("--device", default=os.environ.get("SHUYING_FAST_ASR_DEVICE", "auto"))
    parser.add_argument("--compute-type", default=os.environ.get("SHUYING_FAST_ASR_COMPUTE_TYPE", "auto"))
    parser.add_argument("--allow-cpu-fallback", action="store_true", default=False)
    return parser.parse_args(argv)


def env_flag_enabled(name, default="0"):
    value = os.environ.get(name, default).strip().lower()
    return value not in {"", "0", "false", "off", "no", "disable", "disabled"}


def get_cuda_device_count():
    try:
        import ctranslate2

        value = ctranslate2.get_cuda_device_count()
        return int(value)
    except Exception:
        return None


def build_transcribe_attempts(args, cuda_device_count=None):
    requested_device = str(args.device or "auto").strip().lower()
    requested_compute_type = str(args.compute_type or "auto").strip().lower()
    allow_cpu_fallback = bool(
        getattr(args, "allow_cpu_fallback", False)
        or env_flag_enabled("SHUYING_FAST_ASR_ALLOW_CPU_FALLBACK")
    )
    attempts = []
    if requested_device in {"auto", "cuda", "gpu"}:
        if requested_device != "auto" or cuda_device_count is None or cuda_device_count > 0:
            cuda_compute_type = "float16" if requested_compute_type in {"", "auto"} else args.compute_type
            attempts.append(("cuda", cuda_compute_type))
    if requested_device == "cpu" or (requested_device == "auto" and allow_cpu_fallback):
        cpu_compute_type = "int8" if requested_compute_type in {"", "auto"} else args.compute_type
        attempts.append(("cpu", cpu_compute_type))
    if not attempts and requested_device != "auto":
        fallback_compute_type = "float32" if requested_compute_type in {"", "auto"} else args.compute_type
        attempts.append((args.device, fallback_compute_type))
    return attempts


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    configure_runtime_paths()
    requested_device = str(args.device or "auto").strip().lower()
    cuda_device_count = get_cuda_device_count() if requested_device == "auto" else None
    attempts = build_transcribe_attempts(args, cuda_device_count=cuda_device_count)
    if not attempts:
        print("fast_asr: CUDA unavailable and faster-whisper CPU fallback is disabled", file=sys.stderr, flush=True)
        return 3

    last_error = None
    for device, compute_type in attempts:
        try:
            print(f"fast_asr: starting faster-whisper device={device} compute_type={compute_type}", flush=True)
            segments, info = transcribe_once(args, device, compute_type)
            cleaned = write_outputs(segments, args.output_file, write_txt=args.output_txt, write_srt=args.output_srt)
            print(
                f"fast_asr: completed device={device} language={getattr(info, 'language', '')} segments={len(cleaned)}",
                flush=True,
            )
            return 0
        except Exception as error:
            last_error = error
            print(f"fast_asr: {device} failed: {error}", file=sys.stderr, flush=True)
            continue
    print(f"fast_asr: failed: {last_error}", file=sys.stderr, flush=True)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
