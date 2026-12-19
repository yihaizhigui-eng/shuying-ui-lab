# -*- coding: utf-8 -*-
"""Shared verified TLS context for application HTTPS requests."""

from __future__ import annotations

import ssl
import sys
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path


def _bundled_ca_file() -> str:
    module_path = Path(__file__).resolve()
    project_root = module_path.parents[2] if len(module_path.parents) > 2 else module_path.parent
    roots = [
        Path(getattr(sys, "_MEIPASS", "") or project_root),
        Path(sys.executable).resolve().parent,
        project_root,
        Path.cwd(),
    ]
    seen = set()
    for root in roots:
        for candidate in (
            root / "runtime_local" / "deps" / "vendor" / "certifi" / "cacert.pem",
            root / "vendor" / "certifi" / "cacert.pem",
            root / "_internal" / "runtime_local" / "deps" / "vendor" / "certifi" / "cacert.pem",
            root / "_internal" / "vendor" / "certifi" / "cacert.pem",
        ):
            try:
                candidate = candidate.resolve()
            except OSError:
                continue
            key = str(candidate).casefold()
            if key in seen:
                continue
            seen.add(key)
            try:
                if candidate.is_file():
                    return str(candidate)
            except OSError:
                continue

    try:
        import certifi
    except ImportError:
        return ""
    try:
        path = Path(certifi.where()).resolve()
    except (OSError, RuntimeError, TypeError, ValueError):
        return ""
    try:
        return str(path) if path.is_file() else ""
    except OSError:
        return ""


@lru_cache(maxsize=1)
def get_https_context() -> ssl.SSLContext:
    """Return one verified context using bundled and operating-system roots."""
    ca_file = _bundled_ca_file()
    if not ca_file:
        return ssl.create_default_context()

    try:
        context = ssl.create_default_context(cafile=ca_file)
    except (OSError, ssl.SSLError):
        return ssl.create_default_context()

    # Keep locally managed Windows roots as an addition to certifi. This
    # preserves compatibility with correctly configured enterprise proxies,
    # while the bundled Mozilla roots cover old or damaged system stores.
    try:
        context.load_default_certs(ssl.Purpose.SERVER_AUTH)
    except (OSError, ssl.SSLError):
        pass
    return context


def open_verified_url(request, *, timeout=None):
    """Open a URL with certificate and hostname verification enabled."""
    return urllib.request.urlopen(
        request,
        timeout=timeout,
        context=get_https_context(),
    )


def is_certificate_verification_error(error) -> bool:
    """Recognize certificate failures through urllib and exception chains."""
    pending = [error]
    seen = set()
    while pending:
        current = pending.pop(0)
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, ssl.SSLCertVerificationError):
            return True
        if isinstance(current, ssl.SSLError):
            text = str(current).lower()
            if "certificate_verify_failed" in text or "certificate verify failed" in text:
                return True
        for candidate in (
            getattr(current, "reason", None),
            getattr(current, "__cause__", None),
            getattr(current, "__context__", None),
        ):
            if candidate is not None:
                pending.append(candidate)
    return False


def build_certificate_verification_message(endpoint="", error=None) -> str:
    """Return a safe, actionable message for a failed TLS trust chain."""
    host = urllib.parse.urlparse(str(endpoint or "")).hostname or "当前接口"
    detail = ""
    reason = getattr(error, "reason", error)
    if isinstance(reason, ssl.SSLCertVerificationError):
        detail = str(getattr(reason, "verify_message", "") or "").strip()
    suffix = f"（{detail}）" if detail else ""
    return (
        f"HTTPS 证书校验失败：{host} 的可信证书链无法建立{suffix}。"
        "请同步系统时间，检查代理、VPN 或杀毒软件的 HTTPS 扫描，并更新 Windows 根证书；"
        "仍失败请安装最新版述影客户端。"
    )
