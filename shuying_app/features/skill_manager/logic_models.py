# -*- coding: utf-8 -*-
"""Skill manager data models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class ClientSkill:
    name: str
    display_name: str
    description: str
    source: str
    status: str
    path: Path
    skill_file: Path
    skill_text: str = ""
    protected: bool = False
    auto_apply: bool = False
    triggers: tuple[str, ...] = ()
    modes: tuple[str, ...] = ()
    skill_type: str = ""
    read_only: bool = False
    backend_hidden: bool = False
    registry_id: str = ""
    enabled: bool = True
    version: str = ""
    content_sha256: str = ""
