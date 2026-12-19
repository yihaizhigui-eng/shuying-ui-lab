# -*- coding: utf-8 -*-

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from shuying_app.services.video_recognition_bridge import (
    append_log,
    ensure_ascii_video_path,
    get_ai_preflight_error,
    read_json,
    write_json,
)


class FakeAIAPI:
    def __init__(self, provider):
        self.provider = provider

    def get_provider(self):
        return "test", self.provider

    def resolve_request_model(self, provider, requested_model=None):
        return requested_model or provider.get("model")


class VideoRecognitionBridgeJobStoreTest(unittest.TestCase):
    def test_non_ascii_video_path_gets_hardlink_and_subtitle_alias(self):
        # Windows 的默认临时目录可能含有中文用户名。为本例选用可写的 ASCII 路径。
        import os
        candidates = [tempfile.gettempdir(), os.environ.get("SHUYING_MEDIA_CACHE_DIR")]
        if os.name == "nt":
            candidates += [str(Path(tempfile.gettempdir()).anchor + "Temp"),
                           str(Path(os.environ.get("SystemRoot", "C:/Windows")) / "Temp")]
        for folder in candidates:
            if folder and str(Path(folder).resolve()).isascii() and Path(folder).is_dir():
                try:
                    temp = tempfile.TemporaryDirectory(dir=folder)
                except OSError:
                    continue
                break
        else:
            self.skipTest("请将 SHUYING_MEDIA_CACHE_DIR 指向可写的纯英文目录")
        with temp as directory:
            root = Path(directory)
            source_dir = root / "中文目录"
            source_dir.mkdir()
            source = source_dir / "影片.mp4"
            subtitle = source.with_suffix(".srt")
            source.write_bytes(b"video-test")
            subtitle.write_text("1\n00:00:00,000 --> 00:00:01,000\n字幕\n", encoding="utf-8")

            alias, detail = ensure_ascii_video_path(source, cache_root=root / "ascii-cache")

            self.assertTrue(alias.is_file())
            self.assertTrue(alias.with_suffix(".srt").is_file())
            self.assertTrue(alias.samefile(source))
            self.assertTrue(str(alias).isascii())
            self.assertIn("ASCII", detail)

    def test_ai_preflight_requires_token_before_model(self):
        message = get_ai_preflight_error(
            "auto",
            api=FakeAIAPI({"api_type": "openai-compatible", "base_url": "https://example.test", "model": "vision"}),
        )
        self.assertIn("API 令牌", message)

    def test_ai_preflight_requires_model(self):
        message = get_ai_preflight_error(
            "auto",
            api=FakeAIAPI(
                {
                    "api_type": "openai-compatible",
                    "api_key": "configured",
                    "base_url": "https://example.test",
                }
            ),
        )
        self.assertIn("可用模型", message)

    def test_ai_preflight_accepts_complete_settings(self):
        message = get_ai_preflight_error(
            "auto",
            api=FakeAIAPI(
                {
                    "api_type": "openai-compatible",
                    "api_key": "configured",
                    "base_url": "https://example.test",
                    "model": "vision-model",
                }
            ),
        )
        self.assertEqual(message, "")

    def test_concurrent_log_writes_preserve_every_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            job_path = Path(directory) / "job.json"
            write_json(job_path, {"id": "concurrent-test", "logs": []})

            messages = [f"batch-{index}" for index in range(80)]
            with ThreadPoolExecutor(max_workers=8) as executor:
                list(executor.map(lambda message: append_log(job_path, message), messages))

            payload = read_json(job_path)
            self.assertEqual(
                sorted(item["message"] for item in payload["logs"]),
                sorted(messages),
            )
            self.assertFalse(list(job_path.parent.glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
