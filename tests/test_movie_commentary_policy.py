# -*- coding: utf-8 -*-

import unittest
from pathlib import Path
from types import SimpleNamespace

from shuying_app.agent_runtime.contracts import AgentComponent
from shuying_app.agent_runtime.movie_commentary_policy import (
    build_movie_commentary_product_contract,
    movie_commentary_objective_profile,
    resolve_project_length_profile,
)
from shuying_app.agent_runtime.skill_router import AgentSkillRouter
from shuying_app.features.script_workspace.opening_contract import (
    build_fallback_opening,
    resolve_opening_length_range,
    validate_opening_text,
)
from shuying_app.features.video_copywriting.generation_targets import (
    VideoCopywritingGenerationTargetsMixin,
)


ROOT = Path(__file__).resolve().parents[1]


def skill(name, *, description="", modes=(), auto_apply=False, skill_type=""):
    return SimpleNamespace(
        name=name,
        display_name=name,
        description=description,
        modes=tuple(modes),
        triggers=(),
        auto_apply=auto_apply,
        skill_type=skill_type,
        source="内置",
    )


class MovieCommentaryPolicyTest(unittest.TestCase):
    def test_project_length_uses_current_task_without_product_cap(self):
        profile = resolve_project_length_profile(
            {"requested_target_chars": 136800, "word_min": 135500, "word_max": 138000},
            source_chars=141200,
        )

        self.assertEqual(profile["source_chars"], 141200)
        self.assertEqual(profile["target_chars"], 136800)
        self.assertEqual(profile["word_min"], 135500)
        self.assertEqual(profile["word_max"], 138000)
        self.assertFalse(profile["has_fixed_product_cap"])

    def test_generation_target_keeps_user_value_above_old_limits(self):
        parser = VideoCopywritingGenerationTargetsMixin()
        profile = parser.parse_video_copywriting_target_word_range("本次按实际需要生成120000字")

        self.assertEqual(profile["target"], 120000)
        self.assertEqual(profile["min"], 117000)
        self.assertEqual(profile["max"], 123000)

    def test_opening_budget_scales_with_actual_script_target(self):
        short_range = resolve_opening_length_range({"target_chars": 600}, "剧情" * 500)
        long_range = resolve_opening_length_range({"target_chars": 6200}, "剧情" * 500)
        explicit_range = resolve_opening_length_range(
            {"opening_min_chars": 88, "opening_target_chars": 102, "opening_max_chars": 116},
            "剧情",
        )

        self.assertEqual(short_range, (55, 70, 90))
        self.assertEqual(long_range, (130, 155, 180))
        self.assertEqual(explicit_range, (88, 102, 116))

    def test_dynamic_fallback_opening_validates_for_short_medium_and_long_tasks(self):
        source = (
            "林野推开仓库门，地上的旧照片让他停住脚步。\n"
            "同伴催他离开，可林野没有动。\n"
            "门外突然传来脚步声。"
        )
        for target in (600, 1800, 6200):
            context = {"target_chars": target, "movie_name": "旧案", "presenter_name": "龟龟"}
            opening = build_fallback_opening(context, source)
            self.assertEqual(
                validate_opening_text(opening, context=context, source_text=source),
                opening,
            )

    def test_product_contract_prioritizes_story_and_retention(self):
        contract = build_movie_commentary_product_contract(AgentComponent.WASH)
        profile = movie_commentary_objective_profile(AgentComponent.WASH)

        self.assertIn("事实正确", contract)
        self.assertIn("悬念", contract)
        self.assertIn("原创", contract)
        self.assertIn("不设固定产品上限", contract)
        self.assertEqual(profile["project_length_policy"], "actual_user_task")

    def test_skill_router_keeps_domain_core_and_filters_generic_auto_apply(self):
        router = AgentSkillRouter(max_skills=4)
        core = skill("shuying-ip-writer", description="电影解说事实、因果与口播")
        retention = skill(
            "movie-retention",
            description="电影解说悬念兑现与观看留存",
            modes=("wash",),
        )
        ui = skill("dashboard-ui", description="frontend dashboard design", auto_apply=True, skill_type="ui")

        def dispatch(_messages):
            return '{"selected":[{"name":"movie-retention","reason":"当前任务需要留存节奏"}]}'

        selected, report = router.select_with_report(
            [(core, "电影解说"), (retention, "悬念兑现"), (ui, "UI design")],
            mode="wash",
            user_text="提高原创度和观看留存",
            ai_complete=dispatch,
        )

        self.assertEqual([item.name for item, _raw in selected], ["shuying-ip-writer", "movie-retention"])
        self.assertIn("dashboard-ui", report["filtered_out"])
        self.assertEqual(report["selected"][0]["source"], "protected_core")

    def test_unrelated_auto_apply_skill_is_not_a_default_fallback(self):
        router = AgentSkillRouter(max_skills=4)
        ui = skill("generic-helper", description="通用自动工具", auto_apply=True, skill_type="ui")

        selected, report = router.select_with_report(
            [(ui, "通用工具")],
            mode="selected",
            user_text="把电影剧情讲顺",
        )

        self.assertEqual(selected, [])
        self.assertEqual(report["source"], "domain_filter")

    def test_generic_wash_pipeline_contains_no_old_project_characters(self):
        source = (ROOT / "shuying_app" / "features" / "wash" / "pipeline_full_style.py").read_text(encoding="utf-8")
        for leaked_term in ("小张", "老蒋", "张学良", "杨虎城", "澡盆", "西安事变"):
            self.assertNotIn(leaked_term, source)


if __name__ == "__main__":
    unittest.main()
