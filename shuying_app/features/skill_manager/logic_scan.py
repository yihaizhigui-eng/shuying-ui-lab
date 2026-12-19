# -*- coding: utf-8 -*-
"""Skill scanning and parsing helpers."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from . import logic_config
from .logic_models import ClientSkill
from .logic_protected_bundle import _protected_skill_bundle_cache, decrypt_protected_skill_bundle


CLIENT_SKILL_BACKEND_HIDDEN_NAMES = {"ui-polish"}


class SkillManagerScanMixin:
    def ensure_skill_manager_state(self):
        if hasattr(self, "skill_manager_items"):
            return
        self.skill_manager_items = []
        self.skill_manager_status_text = "等待扫描客户端技能"
        self.skill_manager_status_color = self.colors["muted"]

    def get_builtin_skill_dir(self):
        skill_dir = logic_config.SKILL_MANAGER_BUILTIN_DIR
        return skill_dir if skill_dir.is_absolute() else logic_config.BASE_DIR / skill_dir

    def get_protected_skill_bundle_path(self):
        bundle_path = logic_config.SKILL_MANAGER_PROTECTED_BUNDLE
        return bundle_path if bundle_path.is_absolute() else logic_config.BASE_DIR / bundle_path

    def get_user_skill_dir(self):
        skill_dir = logic_config.SKILL_MANAGER_USER_DIR
        return skill_dir if skill_dir.is_absolute() else logic_config.BASE_DIR / skill_dir

    def get_skill_scan_dirs(self):
        return (
            ("内置", self.get_builtin_skill_dir()),
            ("用户", self.get_user_skill_dir()),
        )

    def ensure_skill_dirs(self):
        self.get_user_skill_dir().mkdir(parents=True, exist_ok=True)

    def load_protected_builtin_skill_items(self):
        bundle_path = self.get_protected_skill_bundle_path()
        self.protected_skill_bundle_error = ""
        if not bundle_path.exists():
            return [], False
        try:
            stat = bundle_path.stat()
            cache_key = (str(bundle_path.resolve()), stat.st_mtime_ns, stat.st_size)
            cached = _protected_skill_bundle_cache.get(cache_key)
            if cached is None:
                cached = decrypt_protected_skill_bundle(bundle_path)
                _protected_skill_bundle_cache.clear()
                _protected_skill_bundle_cache[cache_key] = cached
            items = [
                self.parse_protected_client_skill(entry, bundle_path)
                for entry in cached.get("skills", [])
                if isinstance(entry, dict)
            ]
            return items, True
        except Exception as error:
            self.protected_skill_bundle_error = str(error)
            return [], True

    def scan_plaintext_skill_dir(self, root, source):
        root = Path(root)
        if not root.exists():
            return []
        if root.is_file():
            return [self.parse_client_skill_file(root, source)] if self.is_skill_markdown_file(root) else []
        items = []
        for skill_file in sorted(
            (child for child in root.iterdir() if child.is_file() and self.is_skill_markdown_file(child)),
            key=lambda item: item.name.lower(),
        ):
            items.append(self.parse_client_skill_file(skill_file, source))
        for folder in sorted((child for child in root.iterdir() if child.is_dir()), key=lambda item: item.name.lower()):
            skill_file = folder / "SKILL.md"
            if not skill_file.exists():
                continue
            items.append(self.parse_client_skill(folder, source))
        return items

    def iter_client_skill_infos(self):
        protected_items, protected_attempted = self.load_protected_builtin_skill_items()
        if protected_attempted:
            for item in protected_items:
                yield item
        else:
            for item in self.scan_plaintext_skill_dir(self.get_builtin_skill_dir(), "内置"):
                yield item
        for item in self.scan_plaintext_skill_dir(self.get_user_skill_dir(), "用户"):
            yield item

    def scan_client_skills(self):
        self.ensure_skill_manager_state()
        self.ensure_skill_dirs()
        item_by_name = {}
        item_order = []
        for info in self.iter_client_skill_infos():
            key = info.name.lower()
            existing = item_by_name.get(key)
            if existing is not None and existing.source == "用户" and info.source == "内置":
                continue
            if key not in item_by_name:
                item_order.append(key)
            item_by_name[key] = info
        items = [item_by_name[key] for key in item_order]
        self.sync_client_skill_registry(items)
        self.skill_manager_items = items
        self._global_writing_skill_items_cache = {}
        if getattr(self, "protected_skill_bundle_error", ""):
            status = f"内置 Skill 加密包异常，已扫描 {len(items)} 个 Skill"
            color = self.colors.get("orange", "#f59e0b")
        elif self.get_protected_skill_bundle_path().exists():
            status = f"已扫描 {len(items)} 个客户端 Skill，内置资产已加密保护"
            color = self.colors["green"] if items else self.colors["muted"]
        else:
            status = f"已扫描 {len(items)} 个客户端 Skill"
            color = self.colors["green"] if items else self.colors["muted"]
        self.set_skill_manager_status(status, color)
        return items

    def parse_client_skill(self, folder, source):
        folder = Path(folder)
        skill_file = folder / "SKILL.md"
        raw = skill_file.read_text(encoding="utf-8", errors="replace")
        return self.parse_client_skill_text(raw, folder, source, skill_file, protected=False)

    def parse_client_skill_file(self, skill_file, source):
        skill_file = Path(skill_file)
        raw = skill_file.read_text(encoding="utf-8", errors="replace")
        return self.parse_client_skill_text(raw, skill_file, source, skill_file, protected=False)

    def parse_protected_client_skill(self, entry, bundle_path):
        folder_name = str(entry.get("folder") or entry.get("name") or "protected-skill").strip() or "protected-skill"
        folder = self.get_builtin_skill_dir() / folder_name
        skill_file = folder / "SKILL.md"
        raw = str(entry.get("skill_md") or "")
        return self.parse_client_skill_text(raw, folder, "内置", skill_file, protected=True)

    def parse_client_skill_text(self, raw, folder, source, skill_file, protected=False):
        folder = Path(folder)
        skill_file = Path(skill_file)
        frontmatter = self.extract_skill_frontmatter(raw)
        fallback_name = folder.stem if folder.is_file() and folder.suffix.lower() == ".md" else folder.name
        name = str(frontmatter.get("name") or fallback_name).strip() or fallback_name
        description = str(
            frontmatter.get("description_zh")
            or frontmatter.get("zh_description")
            or frontmatter.get("description")
            or ""
        ).strip()
        display_name = str(frontmatter.get("display_name") or "").strip()
        if not display_name and not protected:
            display_name = self.read_skill_display_name(folder)
        display_name = display_name or name
        auto_apply = self.parse_skill_bool(
            frontmatter.get("auto_apply")
            or frontmatter.get("always_apply")
            or frontmatter.get("自动调用")
        )
        triggers = self.parse_skill_list(
            frontmatter.get("triggers")
            or frontmatter.get("trigger")
            or frontmatter.get("use_when")
            or frontmatter.get("when_to_use")
            or frontmatter.get("触发词")
        )
        modes = self.parse_skill_list(frontmatter.get("modes") or frontmatter.get("mode") or frontmatter.get("适用流程"))
        skill_type = str(frontmatter.get("skill_type") or frontmatter.get("type") or "").strip()
        version = str(frontmatter.get("version") or "").strip()
        backend_hidden = self.is_backend_hidden_skill_name(name)
        read_only = bool(protected) or source == "内置" or backend_hidden
        registry_id = self.client_skill_registry_key(source, name)
        enabled = True if backend_hidden else self.get_client_skill_enabled(source, name, default=True)
        content_sha256 = hashlib.sha256(str(raw or "").encode("utf-8", errors="ignore")).hexdigest()
        availability = "已启用" if enabled else "已停用"
        status = availability if description else "缺少说明"
        return ClientSkill(
            name=name,
            display_name=display_name,
            description=description,
            source=source,
            status=status,
            path=folder,
            skill_file=skill_file,
            skill_text=raw if protected else "",
            protected=protected,
            auto_apply=auto_apply,
            triggers=tuple(triggers),
            modes=tuple(modes),
            skill_type=skill_type,
            read_only=read_only,
            backend_hidden=backend_hidden,
            registry_id=registry_id,
            enabled=enabled,
            version=version,
            content_sha256=content_sha256,
        )

    def read_client_skill_text(self, item):
        if getattr(item, "protected", False):
            return str(getattr(item, "skill_text", "") or "")
        return Path(item.skill_file).read_text(encoding="utf-8", errors="replace")

    @staticmethod
    def is_skill_markdown_file(path):
        path = Path(path)
        return path.is_file() and path.suffix.lower() == ".md"

    @staticmethod
    def extract_skill_frontmatter(raw):
        if not raw.startswith("---"):
            return {}
        end = raw.find("\n---", 3)
        if end < 0:
            return {}
        block = raw[3:end]
        data = {}
        lines = block.splitlines()
        index = 0
        while index < len(lines):
            line = lines[index]
            if ":" not in line:
                index += 1
                continue
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()
            if value in {"|", ">"}:
                index += 1
                parts = []
                while index < len(lines):
                    next_line = lines[index]
                    if next_line and not next_line.startswith((" ", "\t")) and ":" in next_line:
                        break
                    parts.append(next_line.strip())
                    index += 1
                data[key] = "\n".join(part for part in parts if part).strip()
                continue
            data[key] = value.strip('"').strip("'")
            index += 1
        return data

    @staticmethod
    def parse_skill_bool(value):
        text = str(value or "").strip().lower()
        return text in {"1", "true", "yes", "y", "on", "enable", "enabled", "是", "开启", "启用", "自动", "always"}

    @staticmethod
    def parse_skill_list(value):
        if value is None:
            return []
        if isinstance(value, (list, tuple, set)):
            raw_items = value
        else:
            text = str(value or "").strip()
            if not text:
                return []
            text = re.sub(r"^\[|\]$", "", text)
            raw_items = re.split(r"[,，、;\n|]+", text)
        items = []
        for item in raw_items:
            item = str(item or "").strip().strip("\"'")
            if item and item not in items:
                items.append(item)
        return items

    @staticmethod
    def read_skill_display_name(folder):
        yaml_path = Path(folder) / "agents" / "openai.yaml"
        if not yaml_path.exists():
            return ""
        raw = yaml_path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"display_name:\s*[\"']?([^\"'\n]+)", raw)
        return match.group(1).strip() if match else ""

    @staticmethod
    def safe_skill_folder_name(name):
        text = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff_-]+", "-", str(name or "").strip()).strip("-")
        return text or "custom-skill"

    def set_skill_manager_status(self, text, color=None):
        self.skill_manager_status_text = str(text or "").strip()
        self.skill_manager_status_color = color or self.colors["muted"]
        if hasattr(self, "skill_manager_status_label") and self.skill_manager_status_label.winfo_exists():
            self.skill_manager_status_label.configure(text=self.skill_manager_status_text, fg=self.skill_manager_status_color)

    @staticmethod
    def is_backend_hidden_skill_name(name):
        return str(name or "").strip().lower() in CLIENT_SKILL_BACKEND_HIDDEN_NAMES

    @classmethod
    def is_backend_hidden_client_skill(cls, item):
        name = str(getattr(item, "name", "") or "").strip().lower()
        return cls.is_backend_hidden_skill_name(name)

    @classmethod
    def is_read_only_client_skill(cls, item):
        return (
            bool(getattr(item, "read_only", False))
            or str(getattr(item, "source", "") or "") == "内置"
            or bool(getattr(item, "protected", False))
            or cls.is_backend_hidden_client_skill(item)
        )

    @classmethod
    def should_hide_client_skill(cls, item):
        return cls.is_backend_hidden_client_skill(item)
