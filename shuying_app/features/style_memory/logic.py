# -*- coding: utf-8 -*-
"""Style memory learning and prompt-building mixin."""

from __future__ import annotations

import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

from .langmem_optimizer import (
    DEFAULT_HUMANIZATION_PROFILE,
    optimize_humanization_profile_with_langmem,
    validate_humanization_profile,
)
from .source_policy import (
    SOURCE_AI_GENERATED,
    SOURCE_BUILTIN,
    SOURCE_UNKNOWN,
    SOURCE_USER_UPLOAD,
    SOURCE_VIDEO_EXTRACT,
    STYLE_MEMORY_SOURCE_POLICY_VERSION,
    build_ai_generated_fingerprint,
    build_ai_generated_match_probe,
    infer_style_memory_source_kind,
    is_trusted_style_memory_entry,
    matches_ai_generated_fingerprint,
    normalize_style_memory_entry_source,
)

_deps = {}
BUILTIN_STYLE_SAMPLES_VERSION = 2
BUILTIN_STYLE_SAMPLE_SOURCE = "内置样本库"
_STYLE_MEMORY_OPTIMIZER_LOCK = threading.RLock()


def configure_style_memory_logic_dependencies(**deps):
    _deps.update(deps)


def _dep(name):
    value = _deps.get(name)
    if value is None:
        raise RuntimeError(f"style memory dependency not configured: {name}")
    return value


def ensure_style_memory_dir(*args, **kwargs):
    return _dep("ensure_style_memory_dir")(*args, **kwargs)


def get_style_memory_digest(*args, **kwargs):
    return _dep("get_style_memory_digest")(*args, **kwargs)


def get_style_memory_index_path(*args, **kwargs):
    return _dep("get_style_memory_index_path")(*args, **kwargs)


def get_style_memory_profile_path(*args, **kwargs):
    return _dep("get_style_memory_profile_path")(*args, **kwargs)


def normalize_style_memory_text(*args, **kwargs):
    return _dep("normalize_style_memory_text")(*args, **kwargs)


def safe_load_json_file(*args, **kwargs):
    return _dep("safe_load_json_file")(*args, **kwargs)


def safe_save_json_file(*args, **kwargs):
    return _dep("safe_save_json_file")(*args, **kwargs)


def get_ai_manager_class():
    return _deps.get("AIManager")


def get_aggregate_ai_api_class():
    return _deps.get("AggregateAIAPI")


def get_ai_settings_path():
    return _deps.get("AI_SETTINGS_PATH")


def get_builtin_style_sample_dir():
    value = _deps.get("BUILTIN_STYLE_SAMPLE_DIR")
    return Path(value) if value else None


class StyleMemoryMixin:
    def read_builtin_style_sample_text(self, path):
        for encoding in ("utf-8-sig", "utf-8", "gb18030", "utf-16"):
            try:
                return Path(path).read_text(encoding=encoding)
            except UnicodeError:
                continue
            except OSError:
                return ""
        try:
            return Path(path).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return ""

    def normalize_builtin_style_sample_text(self, text):
        lines = []
        for raw_line in str(text or "").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if re.fullmatch(r"\d{1,5}", line):
                continue
            if re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?(?:[,.]\d{1,3})?\s*[-–>]+\s*\d{1,2}:\d{2}(?::\d{2})?(?:[,.]\d{1,3})?", line):
                continue
            if hasattr(self, "clean_subtitle_ocr_text"):
                try:
                    line = self.clean_subtitle_ocr_text(line)
                except Exception:
                    line = re.sub(r"\s+", " ", line).strip()
            else:
                line = re.sub(r"\s+", " ", line).strip()
            if line:
                lines.append(line)
        return "\n".join(lines).strip()

    def infer_builtin_style_sample_title(self, path):
        name = Path(path).stem.strip()
        name = re.sub(r"-\d{8,14}(?:-[^-]+)?$", "", name).strip()
        name = re.sub(r"-对白字幕$", "", name).strip()
        return name or Path(path).stem.strip()

    def iter_builtin_style_samples(self):
        sample_dir = get_builtin_style_sample_dir()
        if not sample_dir or not sample_dir.exists():
            return []
        rows = []
        try:
            sample_paths = sorted(
                path for path in sample_dir.glob("*.txt")
                if path.is_file() and path.name.lower() != "readme.txt"
            )
        except OSError:
            return []
        for path in sample_paths:
            text = self.normalize_builtin_style_sample_text(self.read_builtin_style_sample_text(path))
            if self.count_wash_text_chars(text) < 260:
                continue
            rows.append(
                {
                    "path": path,
                    "title": self.infer_builtin_style_sample_title(path),
                    "text": text,
                    "id": get_style_memory_digest(text),
                }
            )
        return rows

    def ensure_builtin_style_memory_seeded(self):
        samples = self.iter_builtin_style_samples()
        if not samples:
            return 0
        index = self.load_style_memory_index()
        entries = list(index.get("entries") or [])
        existing_ids = {str(item.get("id") or "") for item in entries}
        sample_ids = [item["id"] for item in samples]
        marker = index.get("builtin_samples") if isinstance(index.get("builtin_samples"), dict) else {}
        profile = self.load_style_memory_profile()
        source_counts = profile.get("source_counts") if isinstance(profile.get("source_counts"), dict) else {}
        profile_ready = (
            int(profile.get("sample_count") or 0) > 0
            and int(source_counts.get(BUILTIN_STYLE_SAMPLE_SOURCE) or 0) > 0
        )
        marker_ready = (
            int(marker.get("version") or 0) == BUILTIN_STYLE_SAMPLES_VERSION
            and set(marker.get("ids") or []) == set(sample_ids)
            and set(sample_ids).issubset(existing_ids)
            and profile_ready
        )
        if marker_ready:
            return 0

        style_dir = ensure_style_memory_dir()
        added = 0
        for sample_index, sample in enumerate(samples):
            entry_id = sample["id"]
            entry = self.build_style_memory_entry(
                BUILTIN_STYLE_SAMPLE_SOURCE,
                sample["text"],
                context={"movie_name": sample["title"], "presenter_name": "内置爆款样本"},
            )
            entry["id"] = entry_id
            entry["source"] = BUILTIN_STYLE_SAMPLE_SOURCE
            entry["builtin"] = True
            entry["created_at"] = f"2000-01-01T00:{sample_index % 60:02d}:00"
            entry["sample_title"] = sample["title"]
            entry["sample_file"] = f"samples/{entry_id}.txt"
            sample_path = style_dir / entry["sample_file"]
            try:
                sample_path.parent.mkdir(parents=True, exist_ok=True)
                if not sample_path.exists():
                    sample_path.write_text(sample["text"], encoding="utf-8")
            except OSError as error:
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(f"内置样本文案保存失败：{error}", level="WARN")
                continue
            if entry_id in existing_ids:
                continue
            entries.append(entry)
            existing_ids.add(entry_id)
            added += 1

        index["entries"] = entries
        index["builtin_samples"] = {
            "version": BUILTIN_STYLE_SAMPLES_VERSION,
            "source": BUILTIN_STYLE_SAMPLE_SOURCE,
            "sample_count": len(samples),
            "ids": sample_ids,
            "seeded_at": datetime.now().isoformat(timespec="seconds"),
        }
        self.save_style_memory_index(index)
        self.rebuild_style_memory_profile(self.load_style_memory_index())
        if added and hasattr(self, "append_backend_log"):
            self.append_backend_log(f"内置样本文案库已加载：{added}/{len(samples)} 篇，可作为新用户默认风格参考。")
        return added

    def split_style_memory_sentences(self, text):
        protected_lines = []
        for raw_line in str(text or "").splitlines():
            line = self.clean_wash_line_spacing(raw_line)
            if not line:
                continue
            if self.is_wash_dialogue_line_for_similarity(line):
                continue
            line = re.sub(r"^\[增量(?:[：:][^\]]*)?\]\s*\*{0,2}", "", line).strip("* ")
            if not line:
                continue
            protected_lines.extend(part.strip() for part in re.split(r"(?<=[。！？!?])", line) if part.strip())
        return protected_lines

    def pick_style_memory_examples(self, text, limit=8):
        examples = []
        seen = set()
        banned = ("根据识别", "以下是", "下面是", "总的来说", "值得注意", "从视听语言", "这也意味着")
        for sentence in self.split_style_memory_sentences(text):
            compact = re.sub(r"\s+", "", sentence)
            if len(compact) < 18 or len(compact) > 86:
                continue
            if any(word in compact for word in banned):
                continue
            key = compact[:48]
            if key in seen:
                continue
            seen.add(key)
            examples.append(sentence)
            if len(examples) >= limit:
                break
        return examples

    def classify_style_memory_markers(self, text):
        compact = re.sub(r"\s+", "", str(text or ""))
        markers = []
        for phrase in ("压根", "偏偏", "谁也没想到", "可下一秒", "问题是", "说白了", "刚一", "没过多久", "就在这时", "一团团"):
            if phrase in compact:
                markers.append(phrase)
        return markers[:12]

    def build_style_memory_entry(self, source, text, context=None):
        text = str(text or "").strip()
        digest = get_style_memory_digest(text)
        context = dict(context or {})
        source_kind = str(context.get("source_kind") or "").strip().lower()
        if not source_kind:
            source_kind = infer_style_memory_source_kind(str(source or ""))
        trusted_for_learning = source_kind in {SOURCE_VIDEO_EXTRACT, SOURCE_USER_UPLOAD}
        return {
            "id": digest,
            "source": str(source or "unknown"),
            "source_kind": source_kind or SOURCE_UNKNOWN,
            "trusted_for_learning": trusted_for_learning,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "movie_name": str(context.get("movie_name") or "").strip(),
            "presenter_name": str(context.get("presenter_name") or "").strip(),
            "char_count": self.count_wash_text_chars(text),
            "line_count": len([line for line in text.splitlines() if line.strip()]),
            "dialogue_line_count": len([line for line in text.splitlines() if self.is_wash_dialogue_line_for_similarity(line)]),
            "increment_line_count": len([line for line in text.splitlines() if self.is_increment_label_line(line.strip())]),
            "markers": self.classify_style_memory_markers(text),
            "examples": self.pick_style_memory_examples(text),
            "sample_file": f"samples/{digest}.txt",
            "review_file": f"reviews/{digest}.txt",
            "review_status": "pending",
        }

    def build_style_memory_ai_review_prompt(self, entry, text):
        source = str((entry or {}).get("source") or "unknown")
        movie_name = str((entry or {}).get("movie_name") or "").strip() or "未知作品"
        char_count = int((entry or {}).get("char_count") or 0)
        sample = str(text or "").strip()
        if len(sample) > 9000:
            sample = sample[:5200].rstrip() + "\n\n……中段省略，仅用于学习写法……\n\n" + sample[-2600:].lstrip()
        return f"""你是述影的文案学习库复盘官。

这不是让你改文案，也不是让你抄样稿。
你只负责从用户认可或最终采用的样稿里，总结下次生成可以参考的写作经验。

来源：{source}
作品：{movie_name}
样稿有效字数：约 {char_count} 字

请只输出一张“学习卡”，要求：
1. 不复述样稿剧情，不保留具体人物名、片名、结局和原句。
2. 总结这篇样稿的讲故事方法，而不是评价好坏。
3. 必须覆盖：开头方式、精讲/略讲选择、转场方法、对白使用、增量穿插、结尾方式、说话风格语气、需要避免的重复套路。
4. 语气要短、准、能直接给下一次大模型当参考。
5. 学习卡只能作为软参考，不能压过用户下一次提示词。

输出格式固定：
【学习卡】
- 适用场景：
- 开头经验：
- 语气风格：
- 句式节奏：
- 常用反应：
- 精讲经验：
- 略讲经验：
- 转场经验：
- 对白经验：
- 增量经验：
- 结尾经验：
- 避免重复：
- 下次生成提醒：

样稿：
{sample}"""

    def save_style_memory_review_text(self, entry, review_text):
        review_text = str(review_text or "").strip()
        if not review_text:
            return False
        if not self.is_style_memory_review_quality_ok(review_text):
            raise ValueError("学习卡内容过短、过空或像剧情复述，已拒绝入库")
        review_file = str((entry or {}).get("review_file") or "").strip()
        if not review_file:
            return False
        review_path = ensure_style_memory_dir() / review_file
        review_path.parent.mkdir(parents=True, exist_ok=True)
        review_path.write_text(review_text, encoding="utf-8")
        index = self.load_style_memory_index()
        entry_id = str((entry or {}).get("id") or "")
        changed = False
        for item in index.get("entries", []):
            if str(item.get("id") or "") == entry_id:
                item["review_file"] = review_file
                item["review_status"] = "ready"
                item["reviewed_at"] = datetime.now().isoformat(timespec="seconds")
                changed = True
                break
        if changed:
            self.save_style_memory_index(index)
            self.rebuild_style_memory_profile(index)
        return True

    def is_style_memory_review_quality_ok(self, review_text):
        text = str(review_text or "").strip()
        if validate_humanization_profile(text):
            return True
        compact = re.sub(r"\s+", "", text)
        if len(compact) < 120:
            return False
        required = ("开头", "语气", "句式", "转场", "对白", "增量")
        if sum(1 for item in required if item in compact) < 4:
            return False
        bad_markers = (
            "这篇文案讲述了",
            "故事主要讲",
            "剧情是",
            "人物最后",
            "结局是",
            "以下是学习卡",
            "好的",
            "当然可以",
        )
        if any(marker in compact[:180] for marker in bad_markers):
            return False
        if compact.count("用户本次提示词") > 3:
            return False
        return True

    def mark_style_memory_review_started(self, entry):
        entry_id = str((entry or {}).get("id") or "")
        if not entry_id:
            return False
        index = self.load_style_memory_index()
        changed = False
        for item in index.get("entries", []):
            if str(item.get("id") or "") == entry_id:
                attempts = int(item.get("review_attempts") or 0)
                item["review_attempts"] = attempts + 1
                item["review_status"] = "running"
                item["review_started_at"] = datetime.now().isoformat(timespec="seconds")
                changed = True
                break
        if changed:
            self.save_style_memory_index(index)
        return changed

    def mark_style_memory_review_failed(self, entry, error):
        entry_id = str((entry or {}).get("id") or "")
        if not entry_id:
            return
        index = self.load_style_memory_index()
        changed = False
        for item in index.get("entries", []):
            if str(item.get("id") or "") == entry_id:
                item["review_status"] = "failed"
                item["review_error"] = str(error or "")[:180]
                item["review_failed_at"] = datetime.now().isoformat(timespec="seconds")
                changed = True
                break
        if changed:
            self.save_style_memory_index(index)

    def run_style_memory_ai_review(self, entry, text):
        with _STYLE_MEMORY_OPTIMIZER_LOCK:
            return self._run_style_memory_ai_review_locked(entry, text)

    def _run_style_memory_ai_review_locked(self, entry, text):
        AIManager = get_ai_manager_class()
        AggregateAIAPI = get_aggregate_ai_api_class()
        if AIManager is None or AggregateAIAPI is None or not is_trusted_style_memory_entry(entry):
            return
        self.mark_style_memory_review_started(entry)
        try:
            api = AggregateAIAPI(get_ai_settings_path())
            manager = AIManager(api)
            index = self.load_style_memory_index()
            samples = []
            for sample_entry in self.select_style_memory_profile_entries(index=index, limit=5):
                sample_text = self.read_style_memory_entry_sample_text(sample_entry)
                if not sample_text.strip():
                    continue
                samples.append(
                    {
                        "source": str(sample_entry.get("source") or "可信样本"),
                        "movie_name": str(sample_entry.get("movie_name") or ""),
                        "text": sample_text,
                    }
                )
            if not any(str(item.get("text") or "").strip() == str(text or "").strip() for item in samples):
                samples.insert(
                    0,
                    {
                        "source": str(entry.get("source") or "可信样本"),
                        "movie_name": str(entry.get("movie_name") or ""),
                        "text": str(text or ""),
                    },
                )
            profile_data = self.load_style_memory_humanization_profile()
            current_profile = str(profile_data.get("current_profile") or DEFAULT_HUMANIZATION_PROFILE).strip()
            review_text = optimize_humanization_profile_with_langmem(
                manager,
                api,
                current_profile=current_profile,
                samples=samples[:5],
            )
            self.save_style_memory_humanization_profile(
                review_text,
                entry=entry,
                sample_count=len(self.select_style_memory_profile_entries(index=index, limit=80)),
            )
            if self.save_style_memory_review_text(entry, review_text):
                if hasattr(self, "append_backend_log"):
                    self.append_backend_log(
                        f"LangMem 真人风格档案已更新：{entry.get('source') or '可信样稿'}"
                    )
        except Exception as error:
            self.mark_style_memory_review_failed(entry, error)
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(f"LangMem 风格提炼失败，已保留原样稿和上一版档案：{error}", level="WARN")

    def schedule_style_memory_ai_review(self, entry, text):
        source = str((entry or {}).get("source") or "")
        if not source or not is_trusted_style_memory_entry(entry):
            return
        status = str((entry or {}).get("review_status") or "")
        if status == "ready":
            return
        if status == "running" and not self.is_style_memory_review_running_stale(entry):
            return
        try:
            attempts = int((entry or {}).get("review_attempts") or 0)
        except (TypeError, ValueError):
            attempts = 0
        if attempts >= 3:
            return
        threading.Thread(
            target=self.run_style_memory_ai_review,
            args=(dict(entry or {}), str(text or "")),
            daemon=True,
        ).start()

    def is_style_memory_review_running_stale(self, entry):
        started = str((entry or {}).get("review_started_at") or "").strip()
        if not started:
            return True
        try:
            started_at = datetime.fromisoformat(started)
        except ValueError:
            return True
        return datetime.now() - started_at > timedelta(minutes=30)

    def schedule_style_memory_review_backfill(self, limit=3):
        if getattr(self, "_style_memory_backfill_scheduled", False):
            return 0
        setattr(self, "_style_memory_backfill_scheduled", True)
        index = self.load_style_memory_index()
        candidates = []
        for entry in index.get("entries", []):
            source = str(entry.get("source") or "")
            if not source or not is_trusted_style_memory_entry(entry):
                continue
            status = str(entry.get("review_status") or "").strip()
            if status == "ready":
                continue
            if status == "running" and not self.is_style_memory_review_running_stale(entry):
                continue
            try:
                attempts = int(entry.get("review_attempts") or 0)
            except (TypeError, ValueError):
                attempts = 0
            if attempts >= 3:
                continue
            candidates.append(entry)
            if len(candidates) >= int(limit or 3):
                break
        for entry in candidates:
            sample_text = self.read_style_memory_entry_sample_text(entry)
            if sample_text.strip():
                self.schedule_style_memory_ai_review(entry, sample_text)
        if candidates and hasattr(self, "append_backend_log"):
            self.append_backend_log(f"学习库历史样稿复盘已排队：{len(candidates)} 篇")
        return len(candidates)

    def read_style_memory_review_text(self, entry):
        review_file = str((entry or {}).get("review_file") or "").strip()
        if not review_file:
            return ""
        try:
            review_path = ensure_style_memory_dir() / review_file
            return review_path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""

    def select_style_memory_review_cards(self, limit=6):
        profile = self.load_style_memory_humanization_profile()
        current_profile = str(profile.get("current_profile") or "").strip()
        if current_profile and validate_humanization_profile(current_profile):
            return [
                "来源：视频提取字幕与用户上传文案的累计 LangMem 档案\n"
                + current_profile
            ]
        entries = self.select_style_memory_profile_entries(limit=max(int(limit or 6) * 2, 8))
        cards = []
        for entry in entries:
            if not is_trusted_style_memory_entry(entry):
                continue
            if str(entry.get("review_status") or "") != "ready":
                continue
            review = self.read_style_memory_review_text(entry)
            if not review:
                continue
            source = str(entry.get("source") or "学习样稿")
            movie_name = str(entry.get("movie_name") or entry.get("sample_title") or "").strip()
            header = f"来源：{source}{f' / {movie_name}' if movie_name else ''}"
            cards.append(f"{header}\n{review}")
            if len(cards) >= int(limit or 6):
                break
        return cards

    def load_style_memory_index(self):
        data = safe_load_json_file(get_style_memory_index_path(), {})
        if not isinstance(data, dict):
            data = {}
        entries = data.get("entries")
        if not isinstance(entries, list):
            entries = []
        normalized_entries = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            normalized, _changed = normalize_style_memory_entry_source(entry)
            normalized_entries.append(normalized)
        data["entries"] = normalized_entries
        fingerprints = data.get("ai_generated_fingerprints")
        data["ai_generated_fingerprints"] = fingerprints if isinstance(fingerprints, list) else []
        data.setdefault("version", 1)
        return data

    def save_style_memory_index(self, data):
        entries = list((data or {}).get("entries") or [])

        def entry_rank(item):
            try:
                adoption_count = int(item.get("adoption_count") or 0)
            except (TypeError, ValueError):
                adoption_count = 0
            activity_time = str(item.get("last_adopted_at") or item.get("created_at") or "")
            return (1 if adoption_count > 0 else 0, adoption_count, activity_time)

        entries = sorted(entries, key=entry_rank, reverse=True)[:80]
        payload = dict(data or {})
        payload["version"] = 1
        payload["entries"] = entries
        payload["ai_generated_fingerprints"] = list(
            (data or {}).get("ai_generated_fingerprints") or []
        )[:240]
        safe_save_json_file(get_style_memory_index_path(), payload)

    def ensure_style_memory_source_policy_migrated(self):
        data = safe_load_json_file(get_style_memory_index_path(), {})
        if not isinstance(data, dict):
            data = {}
        entries = list(data.get("entries") or [])
        changed = int(data.get("source_policy_version") or 0) != STYLE_MEMORY_SOURCE_POLICY_VERSION
        normalized_entries = []
        for entry in entries:
            if not isinstance(entry, dict):
                changed = True
                continue
            normalized, entry_changed = normalize_style_memory_entry_source(entry)
            normalized_entries.append(normalized)
            changed = changed or entry_changed
        if not changed:
            return False
        data["entries"] = normalized_entries
        data["source_policy_version"] = STYLE_MEMORY_SOURCE_POLICY_VERSION
        self.save_style_memory_index(data)
        self.rebuild_style_memory_profile(data)
        if hasattr(self, "append_backend_log"):
            trusted_count = sum(1 for item in normalized_entries if is_trusted_style_memory_entry(item))
            self.append_backend_log(
                f"学习库来源策略已更新：仅保留视频提取和用户上传为正向样本，共 {trusted_count} 篇。"
            )
        return True

    @staticmethod
    def get_style_memory_humanization_profile_path():
        return ensure_style_memory_dir() / "humanization_profile.json"

    def load_style_memory_humanization_profile(self):
        data = safe_load_json_file(self.get_style_memory_humanization_profile_path(), {})
        if not isinstance(data, dict):
            return {}
        current = str(data.get("current_profile") or "").strip()
        if current and not validate_humanization_profile(current):
            data["current_profile"] = ""
        return data

    def get_style_memory_humanization_profile_text(self, limit=2400):
        self.ensure_style_memory_source_policy_migrated()
        profile = self.load_style_memory_humanization_profile()
        current = str(profile.get("current_profile") or "").strip()
        if not current or not validate_humanization_profile(current):
            return ""
        return current[: max(200, int(limit or 2400))].rstrip()

    def save_style_memory_humanization_profile(self, profile_text, *, entry=None, sample_count=0):
        profile_text = str(profile_text or "").strip()
        if not validate_humanization_profile(profile_text):
            raise ValueError("用户真人风格档案没有通过结构校验")
        current = self.load_style_memory_humanization_profile()
        previous = str(current.get("current_profile") or "").strip()
        history = list(current.get("history") or [])
        if previous and previous != profile_text:
            history.insert(
                0,
                {
                    "version": int(current.get("version") or 1),
                    "profile": previous,
                    "updated_at": str(current.get("updated_at") or ""),
                    "source_entry_id": str(current.get("source_entry_id") or ""),
                },
            )
        version = int(current.get("version") or 0) + (1 if profile_text != previous else 0)
        if version <= 0:
            version = 1
        entry = entry if isinstance(entry, dict) else {}
        payload = {
            "version": version,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "current_profile": profile_text,
            "sample_count": int(sample_count or 0),
            "source_entry_id": str(entry.get("id") or ""),
            "source": str(entry.get("source") or ""),
            "history": history[:12],
        }
        safe_save_json_file(self.get_style_memory_humanization_profile_path(), payload)
        return payload

    def record_style_memory_ai_generated_text(self, source, text, context=None):
        value = str(text or "").strip()
        if self.count_wash_text_chars(value) < 80:
            return False
        fingerprint = build_ai_generated_fingerprint(value, source=str(source or "AI生成稿"))
        if not fingerprint.get("digest"):
            return False
        fingerprint["created_at"] = datetime.now().isoformat(timespec="seconds")
        context = dict(context or {})
        if context.get("movie_name"):
            fingerprint["movie_name"] = str(context.get("movie_name") or "").strip()
        data = self.load_style_memory_index()
        fingerprints = [
            item for item in list(data.get("ai_generated_fingerprints") or [])
            if isinstance(item, dict) and str(item.get("digest") or "") != fingerprint["digest"]
        ]
        fingerprints.insert(0, fingerprint)
        data["ai_generated_fingerprints"] = fingerprints[:240]
        self.save_style_memory_index(data)
        return True

    def is_style_memory_ai_generated_text(self, text):
        value = str(text or "").strip()
        if not value:
            return False
        data = self.load_style_memory_index()
        candidate_probe = build_ai_generated_match_probe(value)
        return any(
            matches_ai_generated_fingerprint(value, item, candidate_probe=candidate_probe)
            for item in list(data.get("ai_generated_fingerprints") or [])
            if isinstance(item, dict)
        )

    def learn_style_memory_from_script(self, source, text, context=None, source_kind=""):
        text = str(text or "").strip()
        if self.count_wash_text_chars(text) < 260:
            return False
        context = dict(context or {})
        resolved_kind = str(source_kind or context.get("source_kind") or "").strip().lower()
        if not resolved_kind:
            resolved_kind = infer_style_memory_source_kind(str(source or ""))
        context["source_kind"] = resolved_kind
        if resolved_kind not in {SOURCE_VIDEO_EXTRACT, SOURCE_USER_UPLOAD}:
            if resolved_kind == SOURCE_AI_GENERATED:
                self.record_style_memory_ai_generated_text(source, text, context=context)
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"学习库已拒绝非可信来源：{source or '未知来源'}。正向学习只接受视频提取和用户上传。",
                    level="WARN",
                )
            return False
        self.ensure_style_memory_source_policy_migrated()
        if self.is_style_memory_ai_generated_text(text):
            if hasattr(self, "append_backend_log"):
                self.append_backend_log(
                    f"学习库已阻止 AI 生成稿回流：{source or '用户上传'} 与软件历史生成稿高度相似。",
                    level="WARN",
                )
            return False
        entry = self.build_style_memory_entry(source, text, context=context)
        ensure_style_memory_dir()
        index = self.load_style_memory_index()
        existing_entry = next(
            (item for item in index.get("entries", []) if item.get("id") == entry["id"]),
            None,
        )
        if isinstance(existing_entry, dict):
            preserved_keys = (
                "review_file",
                "review_status",
                "reviewed_at",
                "review_attempts",
                "review_error",
                "review_failed_at",
                "adoption_count",
                "last_adopted_at",
                "adoption_sources",
            )
            for key in preserved_keys:
                if key in existing_entry:
                    entry[key] = existing_entry[key]
            entry["created_at"] = existing_entry.get("created_at") or entry["created_at"]
            if existing_entry.get("sample_file"):
                entry["sample_file"] = existing_entry.get("sample_file")
        entries = [item for item in index.get("entries", []) if item.get("id") != entry["id"]]
        entries.insert(0, entry)
        index["entries"] = entries
        sample_path = ensure_style_memory_dir() / entry["sample_file"]
        sample_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if not sample_path.exists():
                sample_path.write_text(text, encoding="utf-8")
            self.save_style_memory_index(index)
            self.rebuild_style_memory_profile(index)
            self.append_backend_log(f"风格记忆已更新：{source} 样稿 {entry['char_count']} 字")
            if str(entry.get("review_status") or "") != "ready":
                self.schedule_style_memory_ai_review(entry, text)
        except OSError as error:
            self.append_backend_log(f"风格记忆保存失败：{error}", level="WARN")
            return False
        return True

    def mark_style_memory_adopted(self, source, text, context=None):
        text = str(text or "").strip()
        if self.count_wash_text_chars(text) < 260:
            return False
        entry_id = get_style_memory_digest(text)
        index = self.load_style_memory_index()
        changed = False
        for item in index.get("entries", []):
            if str(item.get("id") or "") != entry_id:
                continue
            try:
                count = int(item.get("adoption_count") or 0)
            except (TypeError, ValueError):
                count = 0
            item["adoption_count"] = count + 1
            item["last_adopted_at"] = datetime.now().isoformat(timespec="seconds")
            item["last_adoption_source"] = str(source or "").strip()
            sources = list(item.get("adoption_sources") or [])
            source_text = str(source or "").strip()
            if source_text and source_text not in sources:
                sources.append(source_text)
            item["adoption_sources"] = sources[-12:]
            if context:
                item["last_adoption_mode"] = str(context.get("mode") or "").strip()
                item["last_adoption_model"] = str(context.get("model") or "").strip()
            changed = True
            break
        if changed:
            self.save_style_memory_index(index)
            self.rebuild_style_memory_profile(index)
        return changed

    def append_style_memory_feedback_event(self, event_type, source, text="", context=None, strength=1.0):
        context = context or {}
        index = self.load_style_memory_index()
        events = list(index.get("feedback_events") or [])
        event = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "event_type": str(event_type or "").strip(),
            "source": str(source or "").strip(),
            "movie_name": str(context.get("movie_name") or "").strip(),
            "presenter_name": str(context.get("presenter_name") or "").strip(),
            "mode": str(context.get("mode") or "").strip(),
            "model": str(context.get("model") or "").strip(),
            "strength": float(strength or 0),
            "char_count": self.count_wash_text_chars(text),
        }
        if text:
            event["sample_id"] = get_style_memory_digest(text)
        events.insert(0, event)
        index["feedback_events"] = events[:240]
        self.save_style_memory_index(index)
        self.rebuild_style_memory_profile(index)

    def record_style_memory_positive_adoption(self, source, text, context=None, generated_text=""):
        text = str(text or "").strip()
        if self.count_wash_text_chars(text) < 260:
            return False
        source_text = str(source or "AI生成采用稿").strip()
        generated_value = str(generated_text or "").strip()
        if generated_value:
            self.record_style_memory_ai_generated_text(source_text, generated_value, context=context)
        if not generated_value or normalize_style_memory_text(text) != normalize_style_memory_text(generated_value):
            self.record_style_memory_ai_generated_text(f"{source_text}-用户改后稿", text, context=context)
        if hasattr(self, "append_backend_log"):
            self.append_backend_log(
                f"学习库未学习 {source_text}：复制、导出和采用 AI 成稿不再作为正向样本。"
            )
        return False

    def record_style_memory_weak_negative(self, source, text="", context=None, reason="regenerate"):
        del reason
        value = str(text or "").strip()
        if value:
            self.record_style_memory_ai_generated_text(source, value, context=context)
        return False

    def learn_style_memory_from_subtitles(self, source, text, context=None):
        lines, duplicate_count = self.collect_unique_style_memory_lines(self.clean_subtitle_lines(text))
        if len(lines) < 8:
            return False
        cleaned_text = "\n".join(lines).strip()
        if self.count_wash_text_chars(cleaned_text) < 260:
            return False
        before_count = int((self.load_style_memory_profile() or {}).get("sample_count") or 0)
        entry_id = get_style_memory_digest(cleaned_text)
        index = self.load_style_memory_index()
        if any(item.get("id") == entry_id for item in index.get("entries", [])):
            if duplicate_count > 0:
                self.append_backend_log(f"{source} 学习库去重：跳过 {duplicate_count} 条重复字幕，整篇样稿已存在")
            return False
        sample_context = dict(context or {})
        sample_context.setdefault("movie_name", self.get_movie_name())
        sample_context.setdefault("presenter_name", self.get_presenter_name())
        learned = self.learn_style_memory_from_script(
            source,
            cleaned_text,
            context=sample_context,
            source_kind=SOURCE_VIDEO_EXTRACT,
        )
        if not learned:
            return False
        after_count = int((self.load_style_memory_profile() or {}).get("sample_count") or 0)
        if after_count != before_count:
            self.after(0, self.refresh_style_memory_count)
        if duplicate_count > 0:
            self.append_backend_log(f"{source} 学习库去重：跳过 {duplicate_count} 条重复字幕")
        return True

    def learn_style_memory_from_user_upload(self, source, text, context=None):
        lines, duplicate_count = self.collect_unique_style_memory_lines(self.clean_subtitle_lines(text))
        cleaned_text = "\n".join(lines).strip()
        if len(lines) < 8 or self.count_wash_text_chars(cleaned_text) < 260:
            return False
        sample_context = dict(context or {})
        sample_context.setdefault("movie_name", self.get_movie_name())
        sample_context.setdefault("presenter_name", self.get_presenter_name())
        learned = self.learn_style_memory_from_script(
            source or "用户上传文案",
            cleaned_text,
            context=sample_context,
            source_kind=SOURCE_USER_UPLOAD,
        )
        if learned and duplicate_count > 0 and hasattr(self, "append_backend_log"):
            self.append_backend_log(f"用户上传学习库去重：跳过 {duplicate_count} 条重复内容")
        if learned and hasattr(self, "after") and hasattr(self, "refresh_style_memory_count"):
            try:
                self.after(0, self.refresh_style_memory_count)
            except Exception:
                pass
        return learned

    def collect_unique_style_memory_lines(self, lines):
        unique_lines = []
        seen = set()
        duplicate_count = 0
        for raw_line in lines or []:
            line = self.clean_subtitle_ocr_text(raw_line)
            if not line:
                continue
            compact = re.sub(r"\s+", "", line)
            if len(compact) < 2:
                continue
            if re.fullmatch(r"[A-Za-z0-9_./\\\-:：,，.。!?！？]+", compact):
                continue
            key = normalize_style_memory_text(line)
            if not key:
                continue
            if key in seen:
                duplicate_count += 1
                continue
            seen.add(key)
            unique_lines.append(line)
        return unique_lines, duplicate_count

    def select_style_memory_profile_entries(self, index=None, limit=24):
        index = index or self.load_style_memory_index()
        def entry_rank(item):
            try:
                adoption_count = int(item.get("adoption_count") or 0)
            except (TypeError, ValueError):
                adoption_count = 0
            activity_time = str(item.get("last_adopted_at") or item.get("created_at") or "")
            return (1 if adoption_count > 0 else 0, adoption_count, activity_time)

        entries = sorted(
            [
                item for item in list(index.get("entries") or [])
                if isinstance(item, dict) and is_trusted_style_memory_entry(item)
            ],
            key=entry_rank,
            reverse=True,
        )
        if not entries:
            return []
        selected = []
        seen_ids = set()

        def add_many(rows, max_count=None):
            added = 0
            for item in rows:
                entry_id = str(item.get("id") or "")
                if not entry_id or entry_id in seen_ids:
                    continue
                selected.append(item)
                seen_ids.add(entry_id)
                added += 1
                if len(selected) >= int(limit or 24):
                    break
                if max_count is not None and added >= int(max_count):
                    break

        add_many(entries)
        return selected[: int(limit or 24)]

    def rebuild_style_memory_profile(self, index=None):
        entries = self.select_style_memory_profile_entries(index=index, limit=24)
        if not entries:
            safe_save_json_file(
                get_style_memory_profile_path(),
                {
                    "version": 2,
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                    "sample_count": 0,
                    "source_counts": {},
                    "avg_chars": 0,
                    "avg_line_chars": 0,
                    "dialogue_line_ratio": 0,
                    "increment_line_ratio": 0,
                    "reviewed_count": 0,
                    "markers": [],
                    "examples": [],
                },
            )
            return
        total_chars = sum(int(item.get("char_count") or 0) for item in entries)
        total_lines = sum(int(item.get("line_count") or 0) for item in entries)
        total_dialogue = sum(int(item.get("dialogue_line_count") or 0) for item in entries)
        total_increment = sum(int(item.get("increment_line_count") or 0) for item in entries)
        reviewed_count = sum(1 for item in entries if str(item.get("review_status") or "") == "ready")
        marker_counts = {}
        examples = []
        for item in entries:
            for marker in item.get("markers") or []:
                marker_counts[marker] = marker_counts.get(marker, 0) + 1
            for sentence in item.get("examples") or []:
                if sentence not in examples:
                    examples.append(sentence)
                if len(examples) >= 12:
                    break
        top_markers = [item for item, _count in sorted(marker_counts.items(), key=lambda pair: pair[1], reverse=True)[:10]]
        profile = {
            "version": 2,
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "sample_count": len(entries),
            "source_counts": {},
            "avg_chars": int(total_chars / max(len(entries), 1)),
            "avg_line_chars": round(total_chars / max(total_lines, 1), 1),
            "dialogue_line_ratio": round(total_dialogue / max(total_lines, 1), 3),
            "increment_line_ratio": round(total_increment / max(total_lines, 1), 3),
            "reviewed_count": reviewed_count,
            "markers": top_markers,
            "examples": examples[:12],
        }
        for item in entries:
            source = str(item.get("source") or "unknown")
            profile["source_counts"][source] = profile["source_counts"].get(source, 0) + 1
        safe_save_json_file(get_style_memory_profile_path(), profile)

    def load_style_memory_profile(self):
        data = safe_load_json_file(get_style_memory_profile_path(), {})
        return data if isinstance(data, dict) else {}

    def build_video_copywriting_learning_library_method_instruction(self):
        cache = getattr(self, "_video_copywriting_learning_library_method_cache", None)
        if isinstance(cache, str) and cache.strip():
            return cache
        text = (
            "[可信学习源边界]\n"
            "个性化写法只允许来自视频提取字幕和用户主动上传的文案/字幕；AI 生成稿、精选稿、洗稿稿、复制稿和导出稿都不能作为正向风格样本。\n"
            "可信样本只提供说话风格、口语节奏、自然转场和叙事推进方法，不提供当前电影事实，也不能覆盖用户本次提示词。\n"
            "没有可信样本时只使用 humanizer 基础规则，不从内置样稿或历史 AI 成稿推断用户偏好。"
        )
        setattr(self, "_video_copywriting_learning_library_method_cache", text)
        return text

    def build_video_copywriting_learning_pattern_cards(self, user_text="", requirement_profile=None, chat_context=None, limit=2200):
        profile = requirement_profile if isinstance(requirement_profile, dict) else {}
        compact_user = re.sub(r"\s+", "", str(user_text or ""))
        lines = [
            "【学习库范式卡】",
            "这些卡只把学习库拆成可执行写法，不复用样稿剧情、人物名、结局或固定句子，也不覆盖用户本次提示词。",
            "总范式：先沿当前识别时间线找到一个能剪的画面或同场对白，再写人物处境、行动选择、直接后果和下一步压力；每个分析都落回当前剧情。",
            "文戏范式：家庭争执、办公室谈判、病房探望、电话交锋这类戏，只留最能定位画面的动作或道具，马上写信任怎么断、利益怎么压、角色为什么退或冲。",
            "动作范式：追车、搜查、打斗、包围这类戏，少写装备、碎片、站位和连续动作，多写谁被逼到更被动、谁的选择更冒险、结果把下一场冲突怎么引出来。",
            "过场范式：赶路、换地点、重复调查、寒暄和无新信息动作可以合并，但合并后必须交代新线索、新压力或关系变化，不能只写“随后他们来到某处”。",
            "音画同步范式：正文顺着相邻画面和对白推进，背景、主题、电影外信息只能跟着当前画面逐步露出；不能连续大段离开当前画面做总论。",
        ]
        if profile.get("dialogue_requested") or "[角色名]" in compact_user:
            lines.append(
                "对白范式：按用户本次比例和格式选同场连续真实台词，先用旁白交代说话场景和人物状态，再放对白组，再用普通解说接住后果；开头钩子用过的对白，到正文同场时不原样重复。"
            )
        if profile.get("increment_requested"):
            if profile.get("increment_labels_required"):
                lines.append(
                    "增量范式：用户要求[增量类型]时，标签必须贴着本处有效解释，内容只解释当前剧情的动机、因果、伏笔、镜头或人物心理；不要空标签、知识卡片或提前剧透。"
                )
            else:
                lines.append(
                    "增量范式：用户没要求露出标签时，只把增量写成自然解说，贴着当前剧情解释动机、因果、潜台词、风险或选择代价。"
                )
        if profile.get("strict_story_order") or profile.get("complete_plot"):
            lines.append(
                "顺序范式：默认按影片真实剧情顺序慢慢揭示；高光对白钩子只负责开场抓人，钩子后必须接回真实时间线，后文真相不能提前搬到前文。"
            )
        if profile.get("ending_eight_steps") or profile.get("fixed_ending"):
            lines.append(
                "结尾范式：只有影片真实终局已经讲完，才进入用户要求的结尾结构；结尾先交代角色结局和代价，再自然升华，不要在中段提前收束。"
            )
        text = "\n".join(lines).strip()
        if hasattr(self, "limit_video_copywriting_memory_text"):
            try:
                return self.limit_video_copywriting_memory_text(text, int(limit or 2200))
            except Exception:
                pass
        return text[: int(limit or 2200)].rstrip()

    def normalize_style_memory_movie_key(self, value):
        text = str(value or "").strip().lower()
        text = re.sub(r"[《》〈〉“”\"'‘’\s_\-—·:：,，.。#]+", "", text)
        text = text.replace("電影", "电影")
        text = re.sub(r"(电影|完整版|解说|深度|一口气看完|对白字幕|字幕)$", "", text)
        text = (
            text.replace("ⅰ", "1")
            .replace("Ⅰ", "1")
            .replace("ⅱ", "2")
            .replace("Ⅱ", "2")
            .replace("二", "2")
            .replace("２", "2")
        )
        return text

    def get_current_style_memory_movie_name(self):
        def path_movie_name():
            try:
                path_value = getattr(getattr(self, "video_copywriting_video_path", None), "get", lambda: "")()
            except Exception:
                path_value = ""
            if path_value:
                try:
                    return Path(path_value).stem
                except Exception:
                    return str(path_value or "").strip()
            return ""

        for method_name in ("get_movie_name",):
            if not hasattr(self, method_name):
                continue
            try:
                value = getattr(self, method_name)()
            except Exception:
                value = ""
            value = str(value or "").strip()
            if value and value not in {"电影名字", "[电影名字]", "未填写", "未命名"}:
                return value
        return path_movie_name()

    def select_same_movie_style_memory_entries(self, movie_name="", limit=3):
        movie_name = str(movie_name or self.get_current_style_memory_movie_name() or "").strip()
        movie_key = self.normalize_style_memory_movie_key(movie_name)
        if not movie_key:
            return []
        index = self.load_style_memory_index()
        entries = list(index.get("entries") or [])
        matches = []
        for entry in entries:
            if not is_trusted_style_memory_entry(entry):
                continue
            entry_name = " ".join(
                str(entry.get(key) or "")
                for key in ("movie_name", "sample_title", "sample_file")
                if str(entry.get(key) or "").strip()
            )
            entry_key = self.normalize_style_memory_movie_key(entry_name)
            sample_file = str(entry.get("sample_file") or "").strip()
            if sample_file:
                entry_key = (entry_key + self.normalize_style_memory_movie_key(Path(sample_file).stem)).strip()
            if not entry_key:
                continue
            if movie_key in entry_key or entry_key in movie_key:
                char_count = int(entry.get("char_count") or 0)
                matches.append(
                    (
                        -char_count,
                        str(entry.get("created_at") or ""),
                        str(entry.get("id") or ""),
                        entry,
                    )
                )
        matches.sort()
        return [item[-1] for item in matches[: int(limit or 3)]]

    def read_style_memory_entry_sample_text(self, entry):
        entry = entry if isinstance(entry, dict) else {}
        sample_file = str(entry.get("sample_file") or "").strip()
        if not sample_file:
            return ""
        try:
            sample_path = ensure_style_memory_dir() / sample_file
        except Exception:
            try:
                sample_path = get_style_memory_index_path().parent / sample_file
            except Exception:
                return ""
        try:
            return sample_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def build_video_copywriting_same_movie_style_reference_instruction(self, movie_name="", limit=1500):
        entries = self.select_same_movie_style_memory_entries(movie_name=movie_name, limit=3)
        if not entries:
            return ""
        examples = []
        seen = set()
        for entry in entries:
            for sentence in entry.get("examples") or []:
                sentence = str(sentence or "").strip()
                compact = re.sub(r"\s+", "", sentence)
                if not compact or compact in seen:
                    continue
                if re.search(r"(根据识别|以下是|下面是|镜头|特写|中景|全景|字幕)", compact):
                    continue
                seen.add(compact)
                examples.append(sentence)
                if len(examples) >= 10:
                    break
            if len(examples) >= 10:
                break
            sample_text = self.read_style_memory_entry_sample_text(entry)
            for sentence in self.pick_style_memory_examples(sample_text, limit=6):
                compact = re.sub(r"\s+", "", str(sentence or ""))
                if not compact or compact in seen:
                    continue
                if re.search(r"(根据识别|以下是|下面是|镜头|特写|中景|全景|字幕)", compact):
                    continue
                seen.add(compact)
                examples.append(sentence)
                if len(examples) >= 10:
                    break
            if len(examples) >= 10:
                break
        if not examples:
            return ""
        avg_chars = int(sum(int(item.get("char_count") or 0) for item in entries) / max(len(entries), 1))
        avg_lines = int(sum(int(item.get("line_count") or 0) for item in entries) / max(len(entries), 1))
        avg_line_chars = round(avg_chars / max(avg_lines, 1), 1) if avg_lines else 0
        avg_dialogue_lines = int(sum(int(item.get("dialogue_line_count") or 0) for item in entries) / max(len(entries), 1))
        avg_increment_lines = int(sum(int(item.get("increment_line_count") or 0) for item in entries) / max(len(entries), 1))
        examples_text = "\n".join(f"- {self.truncate_inline_text(item, 88)}" for item in examples[:8])
        text = (
            "[同片学习库节奏参考]\n"
            f"检测到当前电影已有可信真人样稿 {len(entries)} 篇，平均约 {avg_chars} 字/{avg_lines} 行，单行约 {avg_line_chars} 字，对白约 {avg_dialogue_lines} 行，增量约 {avg_increment_lines} 处；只学习讲法、节奏、选点和转场，不逐句照抄。\n"
            "同片样稿的核心讲法：先用高冲突钩子抓住观众，再回到真实剧情顺序；每场戏只留一两个能配画面的动作锚点，马上转成人物选择、关系压力、直接后果和下一步悬念。\n"
            "写当前成稿时，不能像识别稿那样堆沙发、茶几、衣物、站位、表情；也不能把中段和高潮压成摘要。要像样稿一样把关键戏写成“画面锚点 -> 因果 -> 情绪判断 -> 新压力”。\n"
            "同片样稿不是靠固定反应词或空转折凑密度，而是让每一句都有当前画面、人物动作或选择后果。\n"
            f"同片短句节奏参考：\n{examples_text}"
        )
        return text[: int(limit or 1500)].rstrip()

    def build_video_copywriting_style_memory_instruction(self):
        self.ensure_style_memory_source_policy_migrated()
        self.schedule_style_memory_review_backfill(limit=3)
        profile = self.load_style_memory_profile()
        sample_count = int(profile.get("sample_count") or 0)
        review_cards = self.select_style_memory_review_cards(limit=5)
        review_text = "\n\n".join(
            f"【真人风格档案 {index}】\n{card}"
            for index, card in enumerate(review_cards, start=1)
        )
        if sample_count <= 0:
            return self.build_video_copywriting_learning_library_method_instruction()
        markers = "、".join(profile.get("markers") or [])
        source_counts = profile.get("source_counts") if isinstance(profile.get("source_counts"), dict) else {}
        source_text = "、".join(f"{key}{value}篇" for key, value in source_counts.items())
        same_movie_instruction = self.build_video_copywriting_same_movie_style_reference_instruction()
        return (
            "[本地风格记忆]\n"
            "这些风格记忆只作为说话风格、语气、句式节奏、口播反应、衔接和结构的软参考，不作为硬规则，不覆盖用户本次提示词；用户本次要求永远优先。\n"
            "本地只记录视频提取字幕和用户主动上传文案；AI 生成稿、精选稿、洗稿稿、复制稿和导出稿永远不能成为正向样本。真正的写法判断优先看下面的 LangMem 真人风格档案。\n"
            f"已学习样稿：{sample_count} 篇"
            f"{f'（{source_text}）' if source_text else ''}；可信风格档案 {1 if review_text else 0} 份。\n"
            f"{review_text + chr(10) if review_text else ''}"
            f"平均篇幅约 {int(profile.get('avg_chars') or 0)} 字；平均单行约 {profile.get('avg_line_chars') or 0} 字。\n"
            f"常用口播连接/语气词：{markers or '无固定词，优先自然口播'}。\n"
            "写视频识别文案时，优先学习 LangMem 真人风格档案总结出的说话风格语气、句式节奏、常用反应、开头入戏、对白承载、剧情复述之外的信息增量和自然转场；本地统计只作为辅助。\n"
            "如果用户要求高光/爆款对白开头，要从当前电影真实证据里挑最有冲突和记忆点的一组台词，不默认第一场，也不能把多场台词硬拼。\n"
            "增量判断按“剧情复述之外的解释”来写，不按标签凑数；对白按当前电影真实发生的同场戏成组使用。\n"
            "学习库的核心不是泛泛总结，而是可剪辑的音画同步：正文必须顺着当前电影时间轴，围绕相邻画面动作和对白推进；人物关系、主题判断和背景信息只能跟着画面逐步露出。\n"
            "不要把识别稿自己的 AI 句式当风格样本。\n"
            "跨项目长期记忆只使用匿名化学习卡和统计特征，不向当前电影注入其他样稿原句、人物名、片名、剧情或结局。\n"
            "短句节奏按当前项目证据现场生成：多用短句、具体动作和自然转场，不复用历史句子。"
            "\n\n"
            + (same_movie_instruction + "\n\n" if same_movie_instruction else "")
            + self.build_video_copywriting_learning_library_method_instruction()
        )

    def build_video_copywriting_compact_style_memory_instruction(self):
        self.ensure_style_memory_source_policy_migrated()
        self.schedule_style_memory_review_backfill(limit=2)
        profile = self.load_style_memory_profile()
        sample_count = int(profile.get("sample_count") or 0)
        review_cards = self.select_style_memory_review_cards(limit=3)
        if review_cards:
            card_text = "；".join(
                self.truncate_inline_text(re.sub(r"\s+", " ", card), 180)
                for card in review_cards
            )
            return (
                f"可信真人学习库参考：已学习 {sample_count} 篇视频提取字幕或用户上传文案；"
                "AI 生成稿、精选稿、洗稿稿、复制稿和导出稿均不参与学习。档案只作软参考，不覆盖用户本次提示词，不照抄样稿剧情和句子。"
                f" 可参考经验：{card_text}。"
                "生成时按当前电影真实时间线写，学习说话风格、语气、句式节奏、常用反应、开头入戏、精略分配、自然转场、对白成组和增量安全区。"
            )
        if sample_count <= 0:
            return self.build_video_copywriting_learning_library_method_instruction()
        markers = "、".join(profile.get("markers") or [])
        same_movie_instruction = self.limit_video_copywriting_memory_text(
            self.build_video_copywriting_same_movie_style_reference_instruction(limit=1400),
            1400,
        )
        return (
            f"本地可信样本库参考：已学习 {sample_count} 篇视频提取字幕或用户上传文案；只学真实口语、句式节奏、同场对白承载、剧情外解释增量和自然转场，严禁照抄原句或复用样本剧情。"
            "用户本轮提示词优先；高光对白开头从当前电影真实证据挑最有记忆点的一组，不默认第一场。"
            f"{f' 常用连接感：{markers}。' if markers else ''}"
            f"{f' {same_movie_instruction}' if same_movie_instruction else ''}"
            "跨项目长期记忆不注入历史原句、人物、片名、剧情或结局；只有检测到同一部电影时，才允许使用同片节奏参考。"
            "样稿核心方法：按剧情顺序写人物处境、行动选择、后果和新压力；少堆普通镜头细节，表达要自然贴住当前画面、动作或对白；少剧透；转场必须带新信息。"
        )
