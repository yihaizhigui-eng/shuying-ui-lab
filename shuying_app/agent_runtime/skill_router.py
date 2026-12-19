# -*- coding: utf-8 -*-
"""Conservative skill selection for component agents."""

from __future__ import annotations

import json
import re
from typing import Any


_PROTECTED_CORE_SKILLS = {
    "shuying-ip-writer",
}

_KNOWN_WRITING_SUPPORT_SKILLS = {
    "humanizer",
    "writing-review",
    "auto-learning-memory",
}

_MOVIE_DOMAIN_TERMS = (
    "电影",
    "影视",
    "剧情",
    "解说",
    "对白",
    "角色",
    "悬念",
    "因果",
    "留存",
    "口播",
    "movie",
    "film",
    "commentary",
    "screenplay",
)

_NON_WRITING_TYPES = {
    "ui",
    "design",
    "frontend",
    "notion",
    "knowledge-capture",
    "image",
}

_MODE_KEYWORDS = {
    "video_copywriting": ("视频", "电影", "剧情", "解说", "角色", "对白", "video", "script"),
    "selected": ("精选", "改写", "润色", "开头", "结尾", "selected", "rewrite"),
    "wash": ("爆款", "洗稿", "改写", "相似度", "增量", "wash", "rewrite"),
}

_MODE_ALIASES = {
    "video_copywriting": {"video_copywriting", "video", "copywriting", "script", "视频文案", "视频识别", "文案", "解说"},
    "selected": {"selected", "rewrite", "精选", "精选作品", "精选改写"},
    "wash": {"wash", "rewrite", "爆款", "洗稿", "爆款洗稿"},
}


def _safe_lower(value: Any) -> str:
    return str(value or "").strip().lower()


def _split_terms(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        source = value
    else:
        source = re.split(r"[,，、;\n|]+", str(value or ""))
    terms = []
    for item in source:
        text = str(item or "").strip().lower()
        if text and text not in terms:
            terms.append(text)
    return terms


def _extract_json_object(text: str) -> dict[str, Any]:
    value = str(text or "").strip()
    if not value:
        return {}
    value = re.sub(r"^```(?:json)?\s*", "", value, flags=re.I).strip()
    value = re.sub(r"\s*```$", "", value).strip()
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        pass
    start = value.find("{")
    end = value.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(value[start : end + 1])
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


class AgentSkillDispatchAgent:
    """Small LLM-backed dispatcher that decides which installed skills apply."""

    def __init__(self, max_skills: int = 6):
        self.max_skills = max(int(max_skills or 1), 1)

    @staticmethod
    def _candidate_payload(pair: tuple[Any, str], score: int) -> dict[str, Any]:
        item, raw = pair
        body = AgentSkillRouter.strip_skill_frontmatter(raw)
        return {
            "name": str(getattr(item, "name", "") or "").strip(),
            "display_name": str(getattr(item, "display_name", "") or "").strip(),
            "source": str(getattr(item, "source", "") or "").strip(),
            "description": str(getattr(item, "description", "") or "").strip()[:700],
            "auto_apply": bool(getattr(item, "auto_apply", False))
            or bool(AgentSkillRouter.raw_auto_apply(raw)),
            "triggers": list(getattr(item, "triggers", ()) or [])[:16],
            "modes": list(getattr(item, "modes", ()) or [])[:8],
            "skill_type": str(getattr(item, "skill_type", "") or "").strip(),
            "rule_score": int(score or 0),
            "body_excerpt": body[:900],
        }

    def build_messages(self, *, mode: str, user_text: str, candidates: list[dict[str, Any]]) -> list[dict[str, str]]:
        payload = {
            "current_mode": mode,
            "user_request": str(user_text or "")[:1600],
            "max_select": self.max_skills,
            "candidates": candidates,
        }
        return [
            {
                "role": "system",
                "content": (
                    "你是述影AI客户端的 Skill 调度 Agent。你的任务只是在已安装 Skill 中选择当前任务应该调用的 Skill。"
                    "不要创作文案，不要修改 Skill，不要输出解释性段落。"
                    "选择规则：1. 当前用户请求、流程 mode、Skill description/triggers/modes/auto_apply 都要考虑；"
                    "2. auto_apply=true 的 Skill 通常应选，除非明显与当前任务无关；"
                    "3. 不要选择明显无关的 Skill；4. 最多选择 max_select 个；"
                    "5. 输出严格 JSON，格式为 {\"selected\":[{\"name\":\"skill-name\",\"reason\":\"一句话理由\"}]}"
                ),
            },
            {
                "role": "user",
                "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            },
        ]

    def select(
        self,
        items: list[tuple[Any, str]],
        *,
        mode: str,
        user_text: str,
        rule_scores: dict[str, int],
        ai_complete,
    ) -> tuple[list[tuple[Any, str]], dict[str, Any]]:
        if not callable(ai_complete) or not items:
            return [], {"source": "agent_unavailable", "selected": [], "error": "AI dispatcher unavailable"}
        by_name = {
            str(getattr(item, "name", "") or "").strip().lower(): (item, raw)
            for item, raw in items
            if str(getattr(item, "name", "") or "").strip()
        }
        candidates = [
            self._candidate_payload(pair, rule_scores.get(str(getattr(pair[0], "name", "") or "").strip().lower(), 0))
            for pair in items
        ]
        messages = self.build_messages(mode=mode, user_text=user_text, candidates=candidates)
        raw = ai_complete(messages)
        parsed = _extract_json_object(raw)
        selected_payload = parsed.get("selected") if isinstance(parsed.get("selected"), list) else []
        selected = []
        details = []
        seen = set()
        for entry in selected_payload:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip().lower()
            if not name or name in seen or name not in by_name:
                continue
            seen.add(name)
            pair = by_name[name]
            selected.append(pair)
            item, _raw = pair
            details.append(
                {
                    "name": str(getattr(item, "name", "") or "").strip(),
                    "display_name": str(getattr(item, "display_name", "") or getattr(item, "name", "")).strip(),
                    "reason": str(entry.get("reason") or "调度 Agent 判定与当前任务匹配").strip()[:180],
                    "score": rule_scores.get(name, 0),
                    "source": "agent",
                }
            )
            if len(selected) >= self.max_skills:
                break
        if not selected:
            return [], {"source": "agent_empty", "selected": [], "error": "AI dispatcher returned no valid skills"}
        return selected, {"source": "agent", "selected": details, "error": ""}


class AgentSkillRouter:
    def __init__(self, max_skills: int = 6):
        self.max_skills = max(int(max_skills or 1), 1)
        self.dispatch_agent = AgentSkillDispatchAgent(self.max_skills)
        self.last_report: dict[str, Any] = {"source": "none", "selected": [], "error": ""}

    @staticmethod
    def _skill_text(item: Any, raw: str) -> str:
        return "\n".join(
            (
                str(getattr(item, "name", "") or ""),
                str(getattr(item, "display_name", "") or ""),
                str(getattr(item, "description", "") or ""),
                str(raw or "")[:5000],
            )
        ).lower()

    @staticmethod
    def strip_skill_frontmatter(raw: str) -> str:
        value = str(raw or "").strip()
        if value.startswith("---"):
            end = value.find("\n---", 3)
            if end >= 0:
                value = value[end + 4 :]
        return value.strip()

    @staticmethod
    def raw_auto_apply(raw: str) -> bool:
        return bool(
            re.search(
                r"(?im)^\s*(?:auto_apply|always_apply|自动调用)\s*:\s*(?:true|yes|是|开启|启用|1|on)",
                str(raw or ""),
            )
        )

    @staticmethod
    def _mode_matches(item: Any, mode: str) -> bool:
        modes = set(_split_terms(getattr(item, "modes", ()) or ()))
        if not modes:
            return True
        aliases = _MODE_ALIASES.get(str(mode or ""), {str(mode or "").lower()})
        return bool(modes & aliases)

    @staticmethod
    def _explicitly_requested(item: Any, instruction: str) -> bool:
        request = str(instruction or "").strip().lower()
        if not request:
            return False
        names = {
            str(getattr(item, "name", "") or "").strip().lower(),
            str(getattr(item, "display_name", "") or "").strip().lower(),
        }
        return any(name and name in request for name in names)

    def _is_movie_task_candidate(
        self,
        pair: tuple[Any, str],
        *,
        mode: str,
        instruction: str,
    ) -> bool:
        item, raw = pair
        name = str(getattr(item, "name", "") or "").strip().lower()
        if name in _PROTECTED_CORE_SKILLS:
            return True
        if self._explicitly_requested(item, instruction):
            return True
        if not self._mode_matches(item, mode):
            return False
        explicit_modes = _split_terms(getattr(item, "modes", ()) or ())
        if explicit_modes:
            return True
        if name == "humanizer":
            return str(mode or "") in {"selected", "wash"} or bool(
                re.search(r"去\s*ai|ai\s*味|人味|真人口播|口语化", str(instruction or ""), flags=re.I)
            )
        if name == "writing-review":
            return bool(re.search(r"审查|质检|检查|验收|review", str(instruction or ""), flags=re.I))
        if name == "auto-learning-memory":
            return bool(re.search(r"学习|记忆|账号风格|个人\s*ip", str(instruction or ""), flags=re.I))
        skill_type = str(getattr(item, "skill_type", "") or "").strip().lower()
        if skill_type in _NON_WRITING_TYPES:
            return False
        text = self._skill_text(item, raw)
        has_movie_domain = any(term in text for term in _MOVIE_DOMAIN_TERMS)
        has_writing_scope = bool(
            re.search(r"文案|写作|改写|洗稿|口播|copywriting|writing|rewrite|humanizer|script", text)
        )
        return has_movie_domain and has_writing_scope

    def _merge_protected_core(
        self,
        selected: list[tuple[Any, str]],
        candidates: list[tuple[Any, str]],
    ) -> list[tuple[Any, str]]:
        result: list[tuple[Any, str]] = []
        seen: set[int] = set()
        for pair in candidates:
            name = str(getattr(pair[0], "name", "") or "").strip().lower()
            if name not in _PROTECTED_CORE_SKILLS:
                continue
            result.append(pair)
            seen.add(id(pair[0]))
        for pair in selected:
            if id(pair[0]) in seen:
                continue
            result.append(pair)
            seen.add(id(pair[0]))
            if len(result) >= self.max_skills:
                break
        return result[: self.max_skills]

    def _score_pair(self, pair: tuple[Any, str], *, mode: str, instruction: str, index: int) -> tuple[int, str]:
        item, raw = pair
        name = str(getattr(item, "name", "") or "").strip().lower()
        display_name = str(getattr(item, "display_name", "") or "").strip().lower()
        text = self._skill_text(item, raw)
        score = 0
        reasons = []
        if name in _PROTECTED_CORE_SKILLS:
            score += 1000
            reasons.append("述影电影解说领域内核")
        elif name in _KNOWN_WRITING_SUPPORT_SKILLS:
            score += 100
            reasons.append("电影写作辅助 Skill")
        if bool(getattr(item, "auto_apply", False)) or self.raw_auto_apply(raw):
            score += 20
            reasons.append("标记为自动调用，仅作为辅助加权")
        if self._mode_matches(item, mode):
            mode_terms = set(_split_terms(getattr(item, "modes", ()) or ()))
            if mode_terms:
                score += 35
                reasons.append("适用流程匹配")
        else:
            score -= 200
            reasons.append("适用流程不匹配")
        mode_keywords = _MODE_KEYWORDS.get(str(mode or ""), ())
        matched_mode_keywords = [keyword for keyword in mode_keywords if keyword.lower() in text]
        if matched_mode_keywords:
            score += min(len(matched_mode_keywords) * 8, 32)
            reasons.append("描述命中当前流程")
        triggers = _split_terms(getattr(item, "triggers", ()) or ())
        matched_triggers = [trigger for trigger in triggers if trigger and trigger in instruction]
        if matched_triggers:
            score += min(len(matched_triggers) * 45, 90)
            reasons.append("触发词命中用户需求")
        if instruction:
            if name and name in instruction:
                score += 70
                reasons.append("用户明确提到 Skill 名")
            if display_name and display_name in instruction:
                score += 70
                reasons.append("用户明确提到 Skill 显示名")
            instruction_terms = {term for term in re.findall(r"[\w\u4e00-\u9fff]{2,}", instruction) if len(term) >= 2}
            term_hits = sum(1 for term in instruction_terms if term in text)
            if term_hits:
                score += min(term_hits * 2, 20)
                reasons.append("用户需求与说明语义重合")
        if score > 0 and not reasons:
            reasons.append("规则匹配")
        return score, "、".join(reasons) or "未命中调度规则"

    def select_with_report(
        self,
        items: list[tuple[Any, str]],
        *,
        mode: str,
        user_text: str = "",
        ai_complete=None,
    ) -> tuple[list[tuple[Any, str]], dict[str, Any]]:
        instruction = str(user_text or "").lower()
        original_items = list(items or [])
        items = [
            pair
            for pair in original_items
            if self._is_movie_task_candidate(pair, mode=mode, instruction=instruction)
        ]
        filtered_names = [
            str(getattr(item, "name", "") or "").strip()
            for item, _raw in original_items
            if all(id(item) != id(candidate[0]) for candidate in items)
        ]
        if not items:
            report = {
                "source": "domain_filter",
                "selected": [],
                "filtered_out": filtered_names,
                "error": "没有适配当前电影解说流程的可选 Skill",
            }
            self.last_report = report
            return [], report
        if len(items) <= 1:
            selected = self._merge_protected_core(list(items), list(items))
            report = {
                "source": "single",
                "selected": [
                    {
                        "name": str(getattr(item, "name", "") or "").strip(),
                        "display_name": str(getattr(item, "display_name", "") or getattr(item, "name", "")).strip(),
                        "reason": (
                            "述影电影解说领域内核，固定应用"
                            if str(getattr(item, "name", "") or "").strip().lower() in _PROTECTED_CORE_SKILLS
                            else "只有一个适配当前电影解说流程的 Skill"
                        ),
                        "score": 1,
                        "source": "rule",
                    }
                    for item, _raw in selected
                ],
                "filtered_out": filtered_names,
                "error": "",
            }
            self.last_report = report
            return selected, report
        scored: list[tuple[int, int, tuple[Any, str], str]] = []
        rule_scores: dict[str, int] = {}
        rule_reasons: dict[str, str] = {}
        for index, pair in enumerate(items):
            item, raw = pair
            name = str(getattr(item, "name", "") or "").strip().lower()
            score, reason = self._score_pair(pair, mode=mode, instruction=instruction, index=index)
            rule_scores[name] = score
            rule_reasons[name] = reason
            if score > 0:
                scored.append((score, -index, pair, reason))
        if not scored:
            fallback = self._merge_protected_core([], items)
            fallback_report = {
                "source": "domain_core_only",
                "selected": [
                    {
                        "name": str(getattr(item, "name", "") or "").strip(),
                        "display_name": str(getattr(item, "display_name", "") or getattr(item, "name", "")).strip(),
                        "reason": "没有明确命中辅助项，仅保留电影解说领域内核",
                        "score": 0,
                        "source": "rule",
                    }
                    for item, _raw in fallback
                ],
                "filtered_out": filtered_names,
                "error": "",
            }
        else:
            scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
            fallback = [pair for _score, _index, pair, _reason in scored[: self.max_skills]]
            fallback_ids = {id(pair[0]) for pair in fallback}
            fallback = [pair for pair in items if id(pair[0]) in fallback_ids]
            fallback = self._merge_protected_core(fallback, items)
            fallback_report = {
                "source": "rule",
                "selected": [
                    {
                        "name": str(getattr(item, "name", "") or "").strip(),
                        "display_name": str(getattr(item, "display_name", "") or getattr(item, "name", "")).strip(),
                        "reason": rule_reasons.get(str(getattr(item, "name", "") or "").strip().lower(), "规则匹配"),
                        "score": rule_scores.get(str(getattr(item, "name", "") or "").strip().lower(), 0),
                        "source": "rule",
                    }
                    for item, _raw in fallback
                ],
                "filtered_out": filtered_names,
                "error": "",
            }
        if callable(ai_complete) and len(items) > 1:
            try:
                agent_selected, agent_report = self.dispatch_agent.select(
                    list(items),
                    mode=mode,
                    user_text=user_text,
                    rule_scores=rule_scores,
                    ai_complete=ai_complete,
                )
                if agent_selected:
                    agent_selected = self._merge_protected_core(agent_selected, items)
                    agent_report = dict(agent_report)
                    reported = {
                        str(item.get("name") or "").strip().lower()
                        for item in agent_report.get("selected") or []
                        if isinstance(item, dict)
                    }
                    for item, _raw in agent_selected:
                        name = str(getattr(item, "name", "") or "").strip().lower()
                        if name in _PROTECTED_CORE_SKILLS and name not in reported:
                            agent_report.setdefault("selected", []).insert(
                                0,
                                {
                                    "name": str(getattr(item, "name", "") or "").strip(),
                                    "display_name": str(
                                        getattr(item, "display_name", "") or getattr(item, "name", "")
                                    ).strip(),
                                    "reason": "述影电影解说领域内核，调度模型不可移除",
                                    "score": rule_scores.get(name, 1000),
                                    "source": "protected_core",
                                },
                            )
                    agent_report["filtered_out"] = filtered_names
                    self.last_report = agent_report
                    return agent_selected, agent_report
                fallback_report = dict(fallback_report)
                fallback_report["source"] = "rule_after_agent"
                fallback_report["error"] = agent_report.get("error", "")
            except Exception as error:
                fallback_report = dict(fallback_report)
                fallback_report["source"] = "rule_after_agent_error"
                fallback_report["error"] = str(error)[:300]
        self.last_report = fallback_report
        return fallback, fallback_report

    def select(self, items: list[tuple[Any, str]], *, mode: str, user_text: str = "", ai_complete=None) -> list[tuple[Any, str]]:
        selected, _report = self.select_with_report(items, mode=mode, user_text=user_text, ai_complete=ai_complete)
        return selected
