# -*- coding: utf-8 -*-
"""Headless bridge for the legacy client Skill manager."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from shuying_app.app.app_config_paths import (
    BASE_DIR,
    SKILL_MANAGER_BUILTIN_DIR,
    SKILL_MANAGER_PROTECTED_BUNDLE,
    SKILL_MANAGER_USER_DIR,
)
from shuying_app.features.skill_manager.logic import (
    SkillManagerLogicMixin,
    configure_skill_manager_logic_dependencies,
)

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


configure_skill_manager_logic_dependencies(
    BASE_DIR=BASE_DIR,
    SKILL_MANAGER_BUILTIN_DIR=SKILL_MANAGER_BUILTIN_DIR,
    SKILL_MANAGER_PROTECTED_BUNDLE=SKILL_MANAGER_PROTECTED_BUNDLE,
    SKILL_MANAGER_USER_DIR=SKILL_MANAGER_USER_DIR,
)


class HeadlessSkillManager(SkillManagerLogicMixin):
    def __init__(self):
        self.colors = {
            "muted": "#94a3b8",
            "green": "#17b86a",
            "orange": "#f59e0b",
        }
        self.backend_logs: list[dict[str, str]] = []

    def append_backend_log(self, message, level="INFO"):
        self.backend_logs.append({"level": str(level or "INFO"), "message": str(message or "")})

    def refresh_skill_manager_page(self):
        return self.scan_client_skills()


def asset_summary(item) -> str:
    if getattr(item, "protected", False):
        return "内部资产 · 已加密保护"
    if item.source == "内置":
        return "内部资产 · 只读保护"
    if getattr(item, "backend_hidden", False) or getattr(item, "read_only", False):
        return "只读保护"

    root = Path(item.path)
    if root.is_file():
        root = root.parent
    parts = []
    for name in ("references", "scripts", "assets"):
        directory = root / name
        if directory.is_dir():
            count = sum(1 for child in directory.rglob("*") if child.is_file())
            parts.append(f"{name} {count}")
    return " · ".join(parts) if parts else "无附加资产目录"


def dispatch_reason(item) -> str:
    if getattr(item, "backend_hidden", False):
        return "后台调度隐藏，仅在审查界面展示为只读资产。"
    if not bool(getattr(item, "enabled", True)):
        return "已停用，不会进入 Skill 调度，也不会注入生成提示词。"
    if getattr(item, "auto_apply", False):
        return "SKILL.md 标记为自动调用，调度 Agent 会优先纳入判断。"
    triggers = [str(value) for value in (getattr(item, "triggers", ()) or ()) if str(value).strip()]
    modes = [str(value) for value in (getattr(item, "modes", ()) or ()) if str(value).strip()]
    if modes or triggers:
        details = []
        if modes:
            details.append("流程：" + "、".join(modes[:3]))
        if triggers:
            details.append("触发：" + "、".join(triggers[:4]))
        return "；".join(details)
    return "由旧版 Skill 管理器读取 SKILL.md 描述后交给调度 Agent 判断。"


def item_to_dict(item) -> dict:
    backend_hidden = bool(getattr(item, "backend_hidden", False))
    read_only = bool(getattr(item, "read_only", False)) or item.source == "内置" or bool(getattr(item, "protected", False)) or backend_hidden
    enabled = bool(getattr(item, "enabled", True))
    tags = [item.source, "已启用" if enabled else "已停用"]
    if read_only and "只读" not in tags:
        tags.append("只读")
    if backend_hidden:
        tags.append("后台隐藏")
    if getattr(item, "auto_apply", False):
        tags.append("自动调用")
    for mode in getattr(item, "modes", ()) or ():
        if mode and len(tags) < 4:
            tags.append(str(mode))
    return {
        "id": str(Path(item.path)),
        "title": item.display_name or item.name,
        "slug": item.name,
        "tags": tags[:4],
        "asset": asset_summary(item),
        "desc": item.description or "这个 Skill 缺少中文简介，建议补齐 SKILL.md 里的 description_zh。",
        "reason": dispatch_reason(item),
        "path": str(Path(item.path)),
        "skillFile": str(Path(item.skill_file)),
        "source": item.source,
        "status": item.status,
        "registryId": str(getattr(item, "registry_id", "") or ""),
        "version": str(getattr(item, "version", "") or ""),
        "contentHash": str(getattr(item, "content_sha256", "") or ""),
        "protected": bool(getattr(item, "protected", False)),
        "readOnly": read_only,
        "backendHidden": backend_hidden,
        "active": enabled,
        "autoApply": bool(getattr(item, "auto_apply", False)),
    }


def scan_payload(manager: HeadlessSkillManager) -> dict:
    items = manager.scan_client_skills()
    builtin_count = sum(1 for item in items if item.source == "内置")
    user_count = sum(1 for item in items if item.source == "用户")
    enabled_count = sum(1 for item in items if bool(getattr(item, "enabled", True)))
    return {
        "ok": True,
        "stats": [
            {"label": "全部 Skill", "value": str(len(items))},
            {"label": "已启用", "value": str(enabled_count)},
            {"label": "内置", "value": str(builtin_count)},
            {"label": "用户导入", "value": str(user_count)},
        ],
        "status": manager.skill_manager_status_text,
        "statusColor": manager.skill_manager_status_color,
        "builtinDirectory": str(manager.get_builtin_skill_dir()),
        "userDirectory": str(manager.get_user_skill_dir()),
        "protectedBundle": str(manager.get_protected_skill_bundle_path()),
        "registryPath": str(manager.get_skill_registry_path()),
        "skills": [item_to_dict(item) for item in items],
        "logs": manager.backend_logs,
    }


def _import_single_skill(manager: HeadlessSkillManager, source: Path, *, overwrite: bool = False, skip_existing: bool = False) -> dict:
    if source.is_dir():
        source = source / "SKILL.md"
    if not manager.is_skill_markdown_file(source):
        raise ValueError("请选择一个 .md 格式的 Skill 文件，或包含 SKILL.md 的文件夹。")

    info = manager.parse_client_skill_file(source, "用户")
    target_root = manager.get_user_skill_dir()
    target_root.mkdir(parents=True, exist_ok=True)
    import_as_folder = source.name.lower() == "skill.md" and source.parent.is_dir()
    target = target_root / manager.safe_skill_folder_name(info.name) if import_as_folder else target_root / f"{manager.safe_skill_folder_name(info.name)}.md"
    source_resolved = source.resolve()
    target_resolved = target.resolve()
    source_container = source.parent.resolve() if import_as_folder else source_resolved

    if source_resolved == target_resolved or source_container == target_resolved:
        return {
            "ok": True,
            "imported": False,
            "message": "这个 Skill 已经在用户目录里，已刷新列表。",
            "scan": scan_payload(manager),
        }

    if target.exists():
        if not overwrite:
            if skip_existing:
                return {"imported": False, "name": info.name, "target": str(target), "message": "同名 Skill 已存在"}
            raise FileExistsError(f"用户 Skill「{target.name}」已经存在。")
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        else:
            target.unlink(missing_ok=True)

    if import_as_folder:
        shutil.copytree(
            source.parent,
            target,
            ignore=shutil.ignore_patterns("__pycache__", ".git", ".svn", ".DS_Store", "*.pyc", "*.tmp"),
        )
        manager.append_backend_log(f"已导入客户端 Skill 文件夹：{info.name}")
    else:
        shutil.copy2(source, target)
        manager.append_backend_log(f"已导入客户端 Skill 文件：{info.name}")

    registry_id = manager.register_imported_client_skill(info.name, target, enabled=False)
    return {
        "imported": True,
        "name": info.name,
        "target": str(target),
        "registryId": registry_id,
        "message": "Skill 已导入，默认保持停用；确认用途后再启用。",
    }


def _extract_skill_zip(source: Path, target: Path) -> None:
    target_root = target.resolve()
    with zipfile.ZipFile(source, "r") as archive:
        members = archive.infolist()
        if len(members) > 2000:
            raise ValueError("Skill 压缩包文件数量过多，已拒绝导入。")
        if sum(max(int(member.file_size or 0), 0) for member in members) > 128 * 1024 * 1024:
            raise ValueError("Skill 压缩包解压后超过 128 MB，已拒绝导入。")
        for member in members:
            member_target = (target / member.filename).resolve()
            if member_target != target_root and target_root not in member_target.parents:
                raise ValueError("Skill 压缩包包含不安全路径，已拒绝导入。")
        archive.extractall(target)


def import_skill_path(manager: HeadlessSkillManager, source_value: str, overwrite: bool = False) -> dict:
    manager.ensure_skill_manager_state()
    source = Path(source_value).expanduser()
    if source.is_file() and source.suffix.lower() == ".zip":
        imported = []
        skipped = []
        with tempfile.TemporaryDirectory(prefix="shuying-skill-import-") as temporary:
            extracted = Path(temporary)
            _extract_skill_zip(source, extracted)
            skill_files = sorted(extracted.rglob("SKILL.md"), key=lambda item: str(item).lower())
            if not skill_files:
                raise ValueError("压缩包中没有找到 SKILL.md。")
            for skill_file in skill_files:
                result = _import_single_skill(
                    manager,
                    skill_file,
                    overwrite=overwrite,
                    skip_existing=True,
                )
                (imported if result.get("imported") else skipped).append(result)
        return {
            "ok": True,
            "imported": bool(imported),
            "importedCount": len(imported),
            "skippedCount": len(skipped),
            "message": f"已导入 {len(imported)} 个 Skill，跳过 {len(skipped)} 个同名项；新导入项默认停用。",
            "items": imported,
            "scan": scan_payload(manager),
        }

    result = _import_single_skill(manager, source, overwrite=overwrite)

    return {
        "ok": True,
        **result,
        "scan": scan_payload(manager),
    }


def set_skill_enabled(manager: HeadlessSkillManager, identifier: str, enabled: bool) -> dict:
    result = manager.set_client_skill_enabled(identifier, enabled)
    return {
        "ok": True,
        **result,
        "message": f"Skill 已{'启用' if enabled else '停用'}。",
        "scan": scan_payload(manager),
    }


def export_user_skills(manager: HeadlessSkillManager) -> dict:
    manager.ensure_skill_dirs()
    items = [item for item in manager.scan_client_skills() if item.source == "用户"]
    export_dir = manager.get_user_skill_dir().parent / "skill_exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = export_dir / f"shuying_skills_{stamp}.zip"
    manifest = {
        "format": "shuying-skill-backup",
        "version": 1,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "skills": [
            {
                "name": item.name,
                "display_name": item.display_name,
                "version": str(getattr(item, "version", "") or ""),
                "enabled": bool(getattr(item, "enabled", True)),
                "content_sha256": str(getattr(item, "content_sha256", "") or ""),
            }
            for item in items
        ],
    }
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("shuying_skill_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        for item in items:
            root = Path(item.path)
            arc_root = Path("skills") / manager.safe_skill_folder_name(item.name)
            if root.is_file():
                archive.write(root, (arc_root / "SKILL.md").as_posix())
                continue
            for child in sorted(root.rglob("*"), key=lambda entry: str(entry).lower()):
                if not child.is_file() or child.name.endswith((".pyc", ".tmp")) or "__pycache__" in child.parts:
                    continue
                archive.write(child, (arc_root / child.relative_to(root)).as_posix())
    return {
        "ok": True,
        "count": len(items),
        "exportPath": str(target),
        "message": f"已备份 {len(items)} 个用户 Skill。",
    }


def open_user_directory(manager: HeadlessSkillManager) -> dict:
    manager.ensure_skill_dirs()
    directory = manager.get_user_skill_dir()
    if os.name == "nt":
        os.startfile(directory)  # noqa: S606
    else:
        manager.open_client_skill_path(directory)
    return {"ok": True, "directory": str(directory)}


def emit(payload: dict) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("scan", "import", "toggle", "export", "open-dir"))
    parser.add_argument("path", nargs="?")
    parser.add_argument("state", nargs="?")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    manager = HeadlessSkillManager()

    try:
        if args.command == "scan":
            return emit(scan_payload(manager))
        if args.command == "import":
            if not args.path:
                raise ValueError("需要提供要导入的 Skill 路径。")
            return emit(import_skill_path(manager, args.path, overwrite=args.overwrite))
        if args.command == "toggle":
            if not args.path:
                raise ValueError("需要提供 Skill 标识。")
            enabled = str(args.state or "").strip().lower() in {"1", "true", "yes", "on", "enabled", "启用"}
            return emit(set_skill_enabled(manager, args.path, enabled))
        if args.command == "export":
            return emit(export_user_skills(manager))
        if args.command == "open-dir":
            return emit(open_user_directory(manager))
    except Exception as error:
        return emit({"ok": False, "message": str(error)})
    return emit({"ok": False, "message": "未知命令。"})


if __name__ == "__main__":
    raise SystemExit(main())
