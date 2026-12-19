# -*- coding: utf-8 -*-
"""Black-box startup dependency probe executed by the frozen customer EXE."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from pathlib import Path


MODULES = (
    "http.cookies",
    "ctypes",
    "tkinter",
    "xml.dom.minidom",
    "shuying_app.app.startup_errors",
)


def _file_check(path: Path, minimum_size: int = 1) -> dict[str, object]:
    try:
        size = path.stat().st_size
        return {"ok": path.is_file() and size >= minimum_size, "path": str(path), "bytes": size}
    except Exception as error:
        return {"ok": False, "path": str(path), "error": f"{type(error).__name__}: {error}"}


def _skipped_file_check(path: Path, reason: str) -> dict[str, object]:
    return {"ok": True, "path": str(path), "skipped": True, "reason": str(reason or "not required")}


def _build_file_checks(
    executable_root: Path,
    internal: Path,
    *,
    frozen: bool,
) -> dict[str, dict[str, object]]:
    frozen_only = {
        "ctypes_pyd": (internal / "_ctypes.pyd", 32 * 1024),
        "libffi": (internal / "libffi-8.dll", 16 * 1024),
        "tkinter_pyd": (internal / "_tkinter.pyd", 32 * 1024),
        "tcl_dll": (internal / "tcl86t.dll", 256 * 1024),
        "tk_dll": (internal / "tk86t.dll", 256 * 1024),
        "native_launcher_internal": (internal / "ShuYingAI_Launcher.exe", 32 * 1024),
        "powershell_launcher": (internal / "ShuYingAI_Launcher.ps1", 512),
        "native_launcher_customer": (executable_root / "启动述影AI.exe", 32 * 1024),
        "customer_bat": (executable_root / "述影AI.bat", 1),
    }
    checks = {
        name: (
            _file_check(path, minimum_size)
            if frozen
            else _skipped_file_check(path, "仅冻结安装包需要")
        )
        for name, (path, minimum_size) in frozen_only.items()
    }
    startup_source = (
        internal / "shuying_app" / "app" / "startup_errors.py"
        if frozen
        else Path(__file__).resolve().parent / "shuying_app" / "app" / "startup_errors.py"
    )
    checks["startup_errors_source"] = _file_check(startup_source, 1024)
    return checks


def _module_check(name: str) -> dict[str, object]:
    try:
        module = importlib.import_module(name)
        return {
            "ok": True,
            "name": name,
            "path": str(getattr(module, "__file__", "") or "frozen/archive"),
        }
    except Exception as error:
        return {"ok": False, "name": name, "error": f"{type(error).__name__}: {error}"}


def _ctypes_check() -> dict[str, object]:
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
        return {"ok": True, "user32": bool(user32) if os.name == "nt" else "not-windows"}
    except Exception as error:
        return {"ok": False, "error": f"{type(error).__name__}: {error}"}


def _tk_check() -> dict[str, object]:
    root = None
    try:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        root.update_idletasks()
        patchlevel = str(root.tk.call("info", "patchlevel"))
        return {"ok": True, "patchlevel": patchlevel}
    except Exception as error:
        return {"ok": False, "error": f"{type(error).__name__}: {error}"}
    finally:
        if root is not None:
            try:
                root.destroy()
            except Exception:
                pass


def run_probe() -> dict[str, object]:
    frozen = bool(getattr(sys, "frozen", False))
    executable_root = Path(sys.executable).resolve().parent
    internal = Path(getattr(sys, "_MEIPASS", executable_root / "_internal")).resolve()
    checks: dict[str, object] = {
        "modules": [_module_check(name) for name in MODULES],
        "ctypes_win32": _ctypes_check(),
        "tk_window": _tk_check(),
        "files": _build_file_checks(executable_root, internal, frozen=frozen),
    }
    failed: list[str] = []
    for item in checks["modules"]:
        if not item.get("ok"):
            failed.append(f"module:{item.get('name')}")
    for name in ("ctypes_win32", "tk_window"):
        if not checks[name].get("ok"):
            failed.append(name)
    for name, item in checks["files"].items():
        if not item.get("ok"):
            failed.append(f"file:{name}")
    return {
        "ok": not failed,
        "frozen": frozen,
        "executable": str(Path(sys.executable).resolve()),
        "internal": str(internal),
        "failed": failed,
        "checks": checks,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(list(argv or ()))
    result = run_probe()
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    stream = getattr(sys, "stdout", None) or getattr(sys, "__stdout__", None)
    if stream is not None:
        try:
            stream.write(payload + "\n")
            stream.flush()
        except Exception:
            pass
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
