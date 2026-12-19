# -*- coding: utf-8 -*-
"""Persistent registry state for installed client skills."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path


SKILL_REGISTRY_VERSION = 1
_SKILL_REGISTRY_LOCK = threading.RLock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SkillManagerRegistryMixin:
    def get_skill_registry_path(self) -> Path:
        return self.get_user_skill_dir().parent / "skill_registry.json"

    @staticmethod
    def client_skill_registry_key(source: str, name: str) -> str:
        source_key = str(source or "unknown").strip().lower()
        name_key = str(name or "unnamed").strip().lower()
        return f"{source_key}:{name_key}"

    def load_client_skill_registry(self) -> dict:
        path = self.get_skill_registry_path()
        try:
            stat = path.stat()
            cache_key = (str(path.resolve()), stat.st_mtime_ns, stat.st_size)
        except OSError:
            return {"version": SKILL_REGISTRY_VERSION, "skills": {}}

        cached = getattr(self, "_client_skill_registry_cache", None)
        if isinstance(cached, tuple) and len(cached) == 2 and cached[0] == cache_key:
            return json.loads(json.dumps(cached[1], ensure_ascii=False))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        skills = data.get("skills")
        if not isinstance(skills, dict):
            skills = {}
        normalized = {
            "version": SKILL_REGISTRY_VERSION,
            "updated_at": str(data.get("updated_at") or ""),
            "skills": skills,
        }
        self._client_skill_registry_cache = (cache_key, normalized)
        return json.loads(json.dumps(normalized, ensure_ascii=False))

    def save_client_skill_registry(self, registry: dict) -> None:
        path = self.get_skill_registry_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = dict(registry or {})
        payload["version"] = SKILL_REGISTRY_VERSION
        payload["updated_at"] = _utc_now()
        payload["skills"] = payload.get("skills") if isinstance(payload.get("skills"), dict) else {}
        temporary = path.with_name(path.name + ".tmp")
        with _SKILL_REGISTRY_LOCK:
            temporary.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(path)
        self._client_skill_registry_cache = None

    def get_client_skill_enabled(self, source: str, name: str, *, default: bool = True) -> bool:
        registry = self.load_client_skill_registry()
        entry = registry.get("skills", {}).get(self.client_skill_registry_key(source, name))
        if not isinstance(entry, dict) or "enabled" not in entry:
            return bool(default)
        return bool(entry.get("enabled"))

    def sync_client_skill_registry(self, items) -> dict:
        registry = self.load_client_skill_registry()
        entries = registry.setdefault("skills", {})
        changed = False
        now = _utc_now()
        for item in items or []:
            key = str(getattr(item, "registry_id", "") or self.client_skill_registry_key(item.source, item.name))
            current = entries.get(key)
            if not isinstance(current, dict):
                current = {
                    "enabled": bool(getattr(item, "enabled", True)),
                    "installed_at": now,
                }
                entries[key] = current
                changed = True
            metadata = {
                "name": str(getattr(item, "name", "") or ""),
                "display_name": str(getattr(item, "display_name", "") or ""),
                "source": str(getattr(item, "source", "") or ""),
                "path": str(getattr(item, "path", "") or ""),
                "version": str(getattr(item, "version", "") or ""),
                "content_sha256": str(getattr(item, "content_sha256", "") or ""),
            }
            if any(current.get(field) != value for field, value in metadata.items()):
                current.update(metadata)
                current["content_updated_at"] = now
                changed = True
        if changed:
            self.save_client_skill_registry(registry)
        return registry

    def register_imported_client_skill(self, name: str, path: str | Path, *, enabled: bool = False) -> str:
        registry = self.load_client_skill_registry()
        key = self.client_skill_registry_key("用户", name)
        now = _utc_now()
        registry.setdefault("skills", {})[key] = {
            "name": str(name or ""),
            "source": "用户",
            "path": str(Path(path)),
            "enabled": bool(enabled),
            "installed_at": now,
            "content_updated_at": now,
        }
        self.save_client_skill_registry(registry)
        return key

    def set_client_skill_enabled(self, identifier: str, enabled: bool) -> dict:
        value = str(identifier or "").strip()
        if not value:
            raise ValueError("缺少 Skill 标识。")
        items = list(self.scan_client_skills())
        normalized = value.lower()
        selected = next(
            (
                item
                for item in items
                if normalized
                in {
                    str(getattr(item, "registry_id", "") or "").lower(),
                    str(getattr(item, "name", "") or "").lower(),
                    str(getattr(item, "path", "") or "").lower(),
                    str(getattr(item, "skill_file", "") or "").lower(),
                }
            ),
            None,
        )
        if selected is None:
            raise ValueError(f"未找到 Skill：{value}")
        if bool(getattr(selected, "backend_hidden", False)):
            raise ValueError("后台内部 Skill 不支持手动启停。")

        registry = self.load_client_skill_registry()
        key = str(getattr(selected, "registry_id", "") or self.client_skill_registry_key(selected.source, selected.name))
        entry = registry.setdefault("skills", {}).setdefault(key, {})
        entry.update(
            {
                "name": selected.name,
                "display_name": selected.display_name,
                "source": selected.source,
                "path": str(selected.path),
                "version": str(getattr(selected, "version", "") or ""),
                "content_sha256": str(getattr(selected, "content_sha256", "") or ""),
                "enabled": bool(enabled),
                "state_updated_at": _utc_now(),
            }
        )
        entry.setdefault("installed_at", _utc_now())
        self.save_client_skill_registry(registry)
        self._global_writing_skill_items_cache = {}
        return {
            "registry_id": key,
            "name": selected.name,
            "display_name": selected.display_name,
            "enabled": bool(enabled),
        }

