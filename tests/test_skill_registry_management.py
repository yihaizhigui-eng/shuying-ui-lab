# -*- coding: utf-8 -*-

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from shuying_app.features.skill_manager.logic import SkillManagerLogicMixin
from shuying_app.services.skill_review_bridge import export_user_skills, import_skill_path


SKILL_TEXT = """---
name: movie-commentary
description: 电影解说文案写作与改写。
version: 1.2.0
modes: video_copywriting, selected, wash
---

# 电影解说

按当前项目证据写电影解说文案。
"""


class SkillHarness(SkillManagerLogicMixin):
    def __init__(self, root: Path):
        self.root = Path(root)
        self.colors = {"muted": "muted", "green": "green", "orange": "orange"}
        self.backend_logs = []

    def get_builtin_skill_dir(self):
        return self.root / "builtin"

    def get_user_skill_dir(self):
        return self.root / "user_skills"

    def get_protected_skill_bundle_path(self):
        return self.root / "missing-protected.bin"

    def append_backend_log(self, message, level="INFO"):
        self.backend_logs.append((level, str(message)))


class SkillRegistryManagementTest(unittest.TestCase):
    def test_toggle_persists_and_filters_prompt_candidates(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            skill_dir = root / "builtin" / "movie-commentary"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(SKILL_TEXT, encoding="utf-8")
            manager = SkillHarness(root)

            first = manager.scan_client_skills()
            self.assertEqual(len(first), 1)
            self.assertTrue(first[0].enabled)
            self.assertEqual(first[0].version, "1.2.0")
            self.assertEqual(len(first[0].content_sha256), 64)

            manager.set_client_skill_enabled(first[0].registry_id, False)
            disabled = manager.scan_client_skills()[0]
            self.assertFalse(disabled.enabled)
            self.assertEqual(manager.get_global_writing_skill_items(mode="video_copywriting"), [])

            manager.set_client_skill_enabled(disabled.registry_id, True)
            enabled = manager.scan_client_skills()[0]
            self.assertTrue(enabled.enabled)
            self.assertEqual(len(manager.get_global_writing_skill_items(mode="video_copywriting")), 1)

            registry = json.loads(manager.get_skill_registry_path().read_text(encoding="utf-8"))
            self.assertTrue(registry["skills"][enabled.registry_id]["enabled"])
            self.assertEqual(registry["skills"][enabled.registry_id]["version"], "1.2.0")

    def test_zip_import_defaults_disabled_and_can_be_exported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manager = SkillHarness(root)
            source_zip = root / "skills.zip"
            with zipfile.ZipFile(source_zip, "w") as archive:
                archive.writestr("skills/movie-commentary/SKILL.md", SKILL_TEXT)
                archive.writestr("skills/movie-commentary/references/rules.md", "# rules\n")

            imported = import_skill_path(manager, str(source_zip))
            self.assertTrue(imported["ok"])
            self.assertEqual(imported["importedCount"], 1)
            user_skill = next(item for item in manager.scan_client_skills() if item.source == "用户")
            self.assertFalse(user_skill.enabled)
            self.assertTrue((Path(user_skill.path) / "references" / "rules.md").exists())

            exported = export_user_skills(manager)
            self.assertEqual(exported["count"], 1)
            export_path = Path(exported["exportPath"])
            self.assertTrue(export_path.exists())
            with zipfile.ZipFile(export_path) as archive:
                names = set(archive.namelist())
            self.assertIn("shuying_skill_manifest.json", names)
            self.assertIn("skills/movie-commentary/SKILL.md", names)


if __name__ == "__main__":
    unittest.main()
