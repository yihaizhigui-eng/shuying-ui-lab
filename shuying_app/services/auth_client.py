# -*- coding: utf-8 -*-
"""Authorization server client."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from shuying_app.services.tls_context import (
    build_certificate_verification_message,
    is_certificate_verification_error,
    open_verified_url,
)


class AuthServerError(Exception):
    pass


def load_auth_server_url(default_url, config_path=None, bundled_config_path=None) -> str:
    env_url = os.environ.get("SHUYING_AUTH_SERVER_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    config_paths = []
    if config_path:
        config_paths.append(Path(config_path))
    if bundled_config_path:
        bundled = Path(bundled_config_path)
        if bundled not in config_paths:
            config_paths.append(bundled)
    for path in config_paths:
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                url = str(payload.get("server_url") or payload.get("auth_server_url") or "").strip()
                if url:
                    return url.rstrip("/")
        except (OSError, json.JSONDecodeError):
            pass
    return str(default_url or "").rstrip("/")


def format_auth_server_error_message(error) -> str:
    text = str(error or "").strip() or "授权服务器请求失败。"
    if "邮箱验证码服务还没有配置发信邮箱" in text or "没有配置发信邮箱" in text:
        return (
            "邮箱验证码暂时无法发送。\n\n"
            "原因：授权服务器还没有配置发信邮箱（SMTP）。\n"
            "处理办法：请在服务器上配置发信邮箱后重启授权服务，再重新发送验证码。"
        )
    lower_text = text.lower()
    min_length_match = re.search(r"at least\s+(\d+)\s+characters?", lower_text)
    if "string should have at least" in lower_text and min_length_match:
        return f"激活码至少需要 {min_length_match.group(1)} 位，请检查是否复制完整。"
    if "string should have at least" in lower_text:
        return "激活码长度不够，请检查是否复制完整。"
    max_length_match = re.search(r"at most\s+(\d+)\s+characters?", lower_text)
    if "string should have at most" in lower_text and max_length_match:
        return f"激活码最多 {max_length_match.group(1)} 位，请检查后重新输入。"
    if "field required" in lower_text:
        return "信息没有填写完整，请补全后再提交。"
    if "input should be a valid string" in lower_text:
        return "输入内容格式不正确，请检查后重新输入。"
    if "缺少登录凭证" in text or "未提供登录凭证" in text:
        return "续费服务暂时无法按账号办理，请联系管理员升级授权服务后重试。"
    if (
        "not authenticated" in lower_text
        or "unauthorized" in lower_text
        or "authentication credentials" in lower_text
        or "credentials were not provided" in lower_text
    ):
        return "续费服务暂时无法确认账号，请检查账号是否填写正确；如果仍然失败，请联系管理员处理。"
    if "activation" in lower_text and ("not found" in lower_text or "invalid" in lower_text):
        return "激活码不存在或格式不正确，请检查后重新输入。"
    if "already used" in lower_text or "has been used" in lower_text:
        return "这个激活码已经使用过，请更换新的激活码。"
    if (
        "winerror 10061" in lower_text
        or "connection refused" in lower_text
        or "actively refused" in lower_text
        or "目标计算机积极拒绝" in text
        or "目标计算机拒绝" in text
    ):
        return (
            "暂时无法连接授权服务器。\n\n"
            "请先确认电脑网络正常，然后稍后重试；如果仍然失败，请联系管理员检查授权服务是否已启动。"
        )
    if (
        "timed out" in lower_text
        or "timeout" in lower_text
        or "超时" in text
        or "name or service not known" in lower_text
        or "getaddrinfo failed" in lower_text
    ):
        return (
            "授权服务器响应超时或网络不可达。\n\n"
            "请检查当前网络、代理或防火墙设置后重试；如果其他用户也无法登录，请联系管理员检查服务器。"
        )
    return text


def read_auth_error_message(error) -> str:
    response = getattr(error, "fp", None)
    if response is None:
        return format_auth_server_error_message(str(error) or "授权服务器请求失败。")
    try:
        raw = response.read().decode("utf-8", errors="replace")
    except Exception:
        return format_auth_server_error_message(str(error) or "授权服务器请求失败。")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return format_auth_server_error_message(raw.strip() or str(error) or "授权服务器请求失败。")
    detail = payload.get("detail") if isinstance(payload, dict) else None
    if isinstance(detail, list):
        messages = []
        for item in detail:
            if isinstance(item, dict):
                messages.append(str(item.get("msg") or item.get("message") or item))
            else:
                messages.append(str(item))
        return format_auth_server_error_message("\n".join(messages) or "授权服务器请求失败。")
    if isinstance(payload, dict):
        message = detail or payload.get("message") or "授权服务器请求失败。"
    else:
        message = payload or "授权服务器请求失败。"
    return format_auth_server_error_message(message)


def call_auth_server(base_url, method, path, data=None, token=None, timeout=8):
    base_url = str(base_url or "").strip().rstrip("/")
    if not base_url:
        raise AuthServerError("未配置授权服务器地址。")
    endpoint = base_url + "/" + str(path or "").lstrip("/")
    body = None
    headers = {"Accept": "application/json"}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(endpoint, data=body, headers=headers, method=str(method or "GET").upper())
    try:
        with open_verified_url(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        raise AuthServerError(read_auth_error_message(error)) from error
    except urllib.error.URLError as error:
        if is_certificate_verification_error(error):
            raise AuthServerError(build_certificate_verification_message(endpoint, error)) from error
        raise AuthServerError(format_auth_server_error_message(f"无法连接授权服务器：{error.reason}")) from error
    except OSError as error:
        raise AuthServerError(format_auth_server_error_message(f"授权服务器请求失败：{error}")) from error
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError as error:
        raise AuthServerError("授权服务器返回了无法识别的数据。") from error
