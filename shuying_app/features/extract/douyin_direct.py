# -*- coding: utf-8 -*-
"""Douyin public share-page resolver and direct downloader."""

from __future__ import annotations

import http.cookiejar
import json
import os
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from shuying_app.features.extract.download_engines import sanitize_download_stem
from shuying_app.services.tls_context import get_https_context, open_verified_url


DOUYIN_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.5 Mobile/15E148 Safari/604.1"
)

DOUYIN_DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0"
)


@dataclass(frozen=True)
class DouyinResolvedVideo:
    page_url: str
    aweme_id: str
    title: str
    video_id: str
    width: int
    height: int
    duration_ms: int
    candidate_urls: tuple[str, ...]


def is_douyin_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(str(url or ""))
    host = parsed.netloc.lower()
    return (
        host.endswith("douyin.com")
        or host.endswith("iesdouyin.com")
    )


def resolve_douyin_public_video(url: str, quality: str = "best", timeout: int = 20) -> DouyinResolvedVideo:
    page_url, html_text = _fetch_douyin_page(url, timeout=timeout)
    if _is_douyin_home_page(page_url):
        raise RuntimeError("抖音短链没有跳到视频页，可能链接已失效或复制不完整")
    router_data = _parse_router_data(html_text)
    item = _pick_aweme_item(router_data)
    video = item.get("video") if isinstance(item, dict) else {}
    video = video if isinstance(video, dict) else {}

    aweme_id = str(item.get("aweme_id") or _parse_aweme_id(page_url) or "").strip()
    title = str(item.get("desc") or "").strip()
    width = _safe_int(video.get("width"))
    height = _safe_int(video.get("height"))
    duration_ms = _safe_int(video.get("duration"))

    page_candidates = _collect_video_urls(video)
    video_id = _pick_video_id(video, page_candidates, html_text)
    candidates = _build_candidate_urls(page_candidates, video_id, quality)
    if not candidates:
        raise RuntimeError("抖音页面没有返回可下载的视频地址")

    return DouyinResolvedVideo(
        page_url=page_url,
        aweme_id=aweme_id,
        title=title,
        video_id=video_id,
        width=width,
        height=height,
        duration_ms=duration_ms,
        candidate_urls=tuple(candidates),
    )


def download_resolved_douyin_video(
    resolved: DouyinResolvedVideo,
    output_dir: Path,
    index: int,
    total: int,
    progress_callback: Callable[[int, int], None] | None = None,
    timeout: int = 45,
) -> str:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = _unique_path(output_dir / f"{_build_save_stem(resolved, index, total)}.mp4")
    errors: list[str] = []
    for candidate in resolved.candidate_urls:
        try:
            _download_binary(candidate, output_path, resolved.page_url, progress_callback, timeout=timeout)
            return str(output_path.resolve())
        except Exception as error:
            errors.append(str(error))
            _cleanup_temp_file(output_path)
    compact = "；".join(item for item in errors[-3:] if item)
    raise RuntimeError(f"抖音直链下载失败：{compact or '没有生成视频文件'}")


def _fetch_douyin_page(url: str, timeout: int) -> tuple[str, str]:
    cookie_jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cookie_jar),
        urllib.request.HTTPSHandler(context=get_https_context()),
    )
    request = urllib.request.Request(
        str(url),
        headers={
            "User-Agent": DOUYIN_MOBILE_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )
    with opener.open(request, timeout=timeout) as response:
        page_url = response.geturl()
        raw = response.read()
    return page_url, raw.decode("utf-8", errors="replace")


def _is_douyin_home_page(url: str) -> bool:
    parsed = urllib.parse.urlparse(str(url or ""))
    host = parsed.netloc.lower()
    path = parsed.path.rstrip("/").lower()
    return host.endswith("douyin.com") and path in {"", "/home"}


def _parse_router_data(html_text: str) -> dict:
    marker = "window._ROUTER_DATA"
    marker_index = html_text.find(marker)
    if marker_index < 0:
        raise RuntimeError("抖音页面缺少视频数据")
    json_start = html_text.find("{", marker_index)
    json_end = html_text.find("</script>", json_start)
    if json_start < 0 or json_end < 0:
        raise RuntimeError("抖音页面视频数据不完整")
    raw_json = html_text[json_start:json_end].strip()
    try:
        return json.loads(raw_json)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"抖音页面视频数据解析失败：{error}") from error


def _pick_aweme_item(router_data: dict) -> dict:
    for node in _walk_json(router_data):
        if not isinstance(node, dict):
            continue
        item_list = node.get("item_list")
        if isinstance(item_list, list):
            for item in item_list:
                if isinstance(item, dict) and isinstance(item.get("video"), dict):
                    return item
        if node.get("aweme_id") and isinstance(node.get("video"), dict):
            return node
    raise RuntimeError("抖音页面没有找到视频条目")


def _walk_json(value):
    yield value
    if isinstance(value, dict):
        for child in value.values():
            yield from _walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_json(child)


def _collect_video_urls(video: dict) -> list[str]:
    urls: list[str] = []

    def collect_from_addr(addr):
        if not isinstance(addr, dict):
            return
        url_list = addr.get("url_list")
        if isinstance(url_list, list):
            for item in url_list:
                _append_unique(urls, str(item or "").strip())

    for key in (
        "play_addr",
        "play_addr_h264",
        "play_addr_265",
        "play_addr_bytevc1",
        "download_addr",
    ):
        collect_from_addr(video.get(key))

    bit_rates = video.get("bit_rate")
    if isinstance(bit_rates, list):
        for entry in bit_rates:
            if isinstance(entry, dict):
                collect_from_addr(entry.get("play_addr"))
                collect_from_addr(entry.get("play_addr_h264"))
                collect_from_addr(entry.get("play_addr_265"))
    return urls


def _pick_video_id(video: dict, urls: Iterable[str], html_text: str) -> str:
    for value in (
        video.get("video_id"),
        video.get("vid"),
        (video.get("play_addr") or {}).get("uri") if isinstance(video.get("play_addr"), dict) else "",
    ):
        text = str(value or "").strip()
        if text:
            return text
    for url in urls:
        parsed = urllib.parse.urlparse(url)
        query = urllib.parse.parse_qs(parsed.query)
        video_id = str((query.get("video_id") or [""])[0]).strip()
        if video_id:
            return video_id
    match = re.search(r"video_id=([^&\"'\\]+)", html_text)
    return urllib.parse.unquote(match.group(1)) if match else ""


def _build_candidate_urls(page_urls: list[str], video_id: str, quality: str) -> list[str]:
    stable_urls: list[str] = []
    for url in page_urls:
        _append_unique(stable_urls, _to_no_watermark_play_url(url))
        _append_unique(stable_urls, url)

    quality_urls: list[str] = []
    if video_id:
        for ratio in _quality_ratios(quality):
            query = urllib.parse.urlencode({"line": "0", "ratio": ratio, "video_id": video_id})
            _append_unique(quality_urls, f"https://aweme.snssdk.com/aweme/v1/play/?{query}")

    if quality in {"720p", "480p"}:
        ordered = [*quality_urls, *stable_urls]
    else:
        ordered = [*stable_urls, *quality_urls]

    candidates: list[str] = []
    for url in ordered:
        _append_unique(candidates, url)
    return candidates


def _quality_ratios(quality: str) -> tuple[str, ...]:
    value = str(quality or "").strip().lower()
    if value == "480p":
        return ("480p", "540p", "720p")
    if value == "720p":
        return ("720p", "540p", "480p")
    if value == "1080p":
        return ("1080p", "720p", "540p", "480p")
    return ("1080p", "720p", "540p", "480p")


def _to_no_watermark_play_url(url: str) -> str:
    parsed = urllib.parse.urlparse(str(url or "").strip())
    path = parsed.path.replace("/playwm/", "/play/")
    query_items = [
        (key, value)
        for key, value in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in {"logo_name", "watermark"}
    ]
    return urllib.parse.urlunparse(parsed._replace(path=path, query=urllib.parse.urlencode(query_items)))


def _download_binary(
    url: str,
    output_path: Path,
    referer: str,
    progress_callback: Callable[[int, int], None] | None,
    timeout: int,
) -> None:
    temp_path = output_path.with_name(output_path.name + ".download")
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": DOUYIN_MOBILE_UA,
            "Accept": "video/webm,video/mp4,video/*;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": referer or "https://www.douyin.com/",
        },
    )
    with open_verified_url(request, timeout=timeout) as response:
        content_type = str(response.headers.get("Content-Type") or "").lower()
        content_length = _safe_int(response.headers.get("Content-Length"))
        final_url = response.geturl()
        if "text/html" in content_type or "application/json" in content_type:
            sample = response.read(300).decode("utf-8", errors="replace")
            raise RuntimeError(f"返回的不是视频文件：{sample[:120]}")
        with temp_path.open("wb") as file_obj:
            downloaded = 0
            last_reported = 0.0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                file_obj.write(chunk)
                downloaded += len(chunk)
                now = time.time()
                if progress_callback and now - last_reported >= 0.35:
                    progress_callback(downloaded, content_length)
                    last_reported = now
        size = temp_path.stat().st_size if temp_path.exists() else 0
        if size < 64 * 1024:
            raise RuntimeError(f"下载文件过小，可能不是视频：{size} 字节，地址：{final_url[:90]}")
    os.replace(temp_path, output_path)


def _build_save_stem(resolved: DouyinResolvedVideo, index: int, total: int) -> str:
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    suffix = f"{index:02d}_of_{total:02d}" if total > 1 else "01"
    title = sanitize_download_stem(resolved.title or resolved.aweme_id or "douyin", prefix="douyin")
    return sanitize_download_stem(f"shuying_douyin_{timestamp}_{suffix}_{title}", prefix="shuying_douyin")


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suffix = path.suffix
    for index in range(2, 1000):
        candidate = path.with_name(f"{stem}_{index}{suffix}")
        if not candidate.exists():
            return candidate
    return path.with_name(f"{stem}_{int(time.time())}{suffix}")


def _cleanup_temp_file(output_path: Path) -> None:
    temp_path = output_path.with_name(output_path.name + ".download")
    try:
        if temp_path.exists():
            temp_path.unlink()
    except OSError:
        pass


def _parse_aweme_id(url: str) -> str:
    match = re.search(r"/(?:video|share/video)/(\d+)", str(url or ""))
    return match.group(1) if match else ""


def _append_unique(values: list[str], value: str) -> None:
    value = str(value or "").strip()
    if value and value not in values:
        values.append(value)


def _safe_int(value) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0
