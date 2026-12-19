# -*- coding: utf-8 -*-
"""Import, delete, and open actions for client skills."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from tkinter import filedialog, messagebox


class SkillManagerActionsMixin:
    def import_client_skill_folder(self):
        self.ensure_skill_manager_state()
        source_file = filedialog.askopenfilename(
            title="选择要导入的 SKILL.md 文件；如果它在 Skill 文件夹内，会整套导入",
            filetypes=(("Markdown Skill", "*.md"), ("All files", "*.*")),
        )
        if not source_file:
            return

        source = Path(source_file)
        if not self.is_skill_markdown_file(source):
            messagebox.showwarning("审查 Skill", "请选择一个 .md 格式的 Skill 文件。")
            return

        info = self.parse_client_skill_file(source, "用户")
        target_root = self.get_user_skill_dir()
        target_root.mkdir(parents=True, exist_ok=True)
        import_as_folder = source.name.lower() == "skill.md" and source.parent.is_dir()
        target = target_root / self.safe_skill_folder_name(info.name) if import_as_folder else target_root / f"{self.safe_skill_folder_name(info.name)}.md"
        source_resolved = source.resolve()
        target_resolved = target.resolve()
        source_container = source.parent.resolve() if import_as_folder else source_resolved

        if source_resolved == target_resolved or source_container == target_resolved:
            self.append_backend_log(f"Skill 已在用户目录中：{info.name}")
            self.refresh_skill_manager_page()
            messagebox.showinfo("审查 Skill", "这个 Skill 已经在用户目录里，已刷新列表。")
            return

        if target.exists():
            if not messagebox.askyesno("审查 Skill", f"用户 Skill「{target.name}」已经存在，是否覆盖？"):
                return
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
            self.append_backend_log(f"已导入客户端 Skill 文件夹：{info.name}")
        else:
            shutil.copy2(source, target)
            self.append_backend_log(f"已导入客户端 Skill 文件：{info.name}")
        self.refresh_skill_manager_page()
        messagebox.showinfo("审查 Skill", "Skill 已导入，刷新后可以在列表里看到。")

    def delete_client_skill(self, item):
        self.ensure_skill_dirs()
        read_only = bool(getattr(item, "read_only", False))
        if hasattr(self, "is_read_only_client_skill"):
            read_only = read_only or self.is_read_only_client_skill(item)
        if read_only:
            messagebox.showinfo("只读 Skill", "这个 Skill 是只读资产，用户不能在客户端删除或修改。")
            return

        skill_path = Path(item.path).resolve()
        allowed_roots = [self.get_user_skill_dir().resolve()]
        if not any(skill_path == root or root in skill_path.parents for root in allowed_roots):
            messagebox.showerror("审查 Skill", "这个 Skill 不在客户端技能目录里，不能删除。")
            return

        title = item.display_name or item.name
        if not messagebox.askyesno("删除 Skill", f"确定删除用户 Skill「{title}」吗？"):
            return

        try:
            if skill_path.is_dir():
                shutil.rmtree(skill_path)
            else:
                skill_path.unlink()
        except Exception as error:
            messagebox.showerror("删除 Skill", f"删除失败：{error}")
            return

        self.append_backend_log(f"已删除客户端 Skill：{item.name}")
        self.refresh_skill_manager_page()
        messagebox.showinfo("删除 Skill", "Skill 已删除。")

    def open_client_skill_dir(self, target="user"):
        self.ensure_skill_dirs()
        if target != "user":
            messagebox.showinfo("内置 Skill", "内置 Skill 是软件内部资产，已加密保护，不提供目录浏览。")
            return
        self.open_client_skill_path(self.get_user_skill_dir())

    def open_client_skill_item_path(self, item):
        read_only = bool(getattr(item, "read_only", False))
        if hasattr(self, "is_read_only_client_skill"):
            read_only = read_only or self.is_read_only_client_skill(item)
        if read_only:
            messagebox.showinfo("只读 Skill", "这个 Skill 是只读资产，用户不能打开目录进行修改。")
            return
        path = Path(item.path)
        self.open_client_skill_path(path if path.is_dir() else path.parent)

    def open_client_skill_path(self, path):
        path = Path(path)
        try:
            if os.name == "nt":
                os.startfile(path)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception as error:
            messagebox.showerror("审查 Skill", f"打开目录失败：{error}")
