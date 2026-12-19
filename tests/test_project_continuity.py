# -*- coding: utf-8 -*-

import unittest
import re

from shuying_app.agent_runtime.agents.quality_review import QualityReviewAgent
from shuying_app.agent_runtime.contracts import AgentComponent, QualityIssue
from shuying_app.agent_runtime.repairs import build_targeted_repair_messages
from shuying_app.features.ai_metrics import normalize_script_metrics
from shuying_app.features.video_copywriting.project_continuity import (
    build_project_continuity_ledger,
    extract_confirmed_characters,
    extract_project_story_beats,
    format_project_continuity_ledger,
)
from shuying_app.features.selected.logic_ai import SelectedLogicAIMixin
from shuying_app.features.selected.logic_prompts import SelectedLogicPromptsMixin
from shuying_app.features.wash.pipeline_full_style import WashPipelineFullStyleMixin
from shuying_app.features.video_copywriting.generation_prompt_messages import (
    VideoCopywritingGenerationPromptMessagesMixin,
)
from shuying_app.features.video_copywriting.prompt_stability_score import parse_target_range


EVIDENCE = """确认角色/稳定身份：林川、许安、周宁
电影解说主线段落表：
使用规则：按大段主线讲清因果。
01. [00:00-08:00] 段落主线：开场入局、关系压力；剧情顺序：林川发现房门反锁 -> 许安带来旧照片 -> 两人决定进入房间
02. [08:00-18:00] 段落主线：线索推进；剧情顺序：照片背面出现地址 -> 周宁否认见过照片 -> 林川开始追查地址
03. [18:00-30:00] 段落主线：冲突升级；剧情顺序：三人在仓库碰面 -> 周宁试图拿走证据 -> 许安阻止周宁
04. [30:00-43:00] 段落主线：局势失控；剧情顺序：仓库突然停电 -> 林川发现证据失踪 -> 许安被困在地下室
05. [43:00-57:00] 段落主线：真相揭开；剧情顺序：林川找到录音 -> 周宁承认隐瞒真实身份 -> 旧案真相被揭开
06. [57:00-70:00] 段落主线：尾声收束；剧情顺序：许安获救 -> 周宁被捕 -> 林川交出全部证据
"""

PLAIN_SCRIPT = """[林川]门怎么会从里面锁上？
林川退后一步，发现门缝里还压着一张旧照片。
许安赶到后认出照片上的仓库，两人决定立刻过去。
[许安]周宁一定知道这件事。
他们在仓库找到周宁，可周宁只承认来过这里。
灯光突然熄灭，桌上的录音也跟着消失。
许安被困进地下室，林川只能顺着脚印追出去。
林川重新拿到录音，周宁终于承认自己隐瞒了真实身份。
旧案真相被揭开，许安获救，林川把全部证据交给警方。
"""


class PromptHarness(VideoCopywritingGenerationPromptMessagesMixin):
    video_copywriting_last_result = ""

    def ensure_video_copywriting_full_writing_evidence_for_chat(self, text, _context):
        return str(text or "")

    def parse_video_copywriting_requirement_profile(self, _text, target_count=None):
        return {"target_info": dict(target_count or {})}

    def append_backend_log(self, *_args, **_kwargs):
        return None


class SelectedContinuityHarness(SelectedLogicAIMixin):
    def get_selected_length_target_range(self, _context=None, _fallback_text=""):
        return 5200, 8800, 9200


class WashContinuityHarness(WashPipelineFullStyleMixin):
    def get_wash_full_length_target_range(self, _context=None, _fallback_text=""):
        return 5200, 8800, 9200


class SelectedPromptHarness(SelectedLogicPromptsMixin):
    def count_wash_text_chars(self, text):
        return len(re.sub(r"\s+", "", str(text or "")))

    def build_data_feedback_instruction(self, **_kwargs):
        return ""

    def format_movie_rating_context_for_prompt(self, _context):
        return ""

    def get_selected_similarity_limit(self):
        return 45.0

    def get_ai_script_compliance_rule(self):
        return ""

    def build_selected_opening_hook_instruction(self, *_args, **_kwargs):
        return "开头服从首场戏。"

    def build_selected_story_bridge_instruction(self, _source_text):
        return ""


class ProjectContinuityTest(unittest.TestCase):
    def test_extracts_confirmed_characters(self):
        self.assertEqual(extract_confirmed_characters(EVIDENCE), ["林川", "许安", "周宁"])

    def test_dynamic_sections_preserve_all_beats_and_exact_target(self):
        ledger = build_project_continuity_ledger(
            EVIDENCE,
            {"target": 12000, "min": 11600, "max": 12400},
        )

        self.assertEqual(ledger["target_chars"], 12000)
        self.assertEqual(ledger["section_count"], 3)
        self.assertEqual(sum(item["target_chars"] for item in ledger["sections"]), 12000)
        beat_ids = [beat_id for item in ledger["sections"] for beat_id in item["beat_ids"]]
        self.assertEqual(beat_ids, ["B001", "B002", "B003", "B004", "B005", "B006"])
        self.assertFalse(ledger["has_fixed_product_cap"])
        self.assertTrue(ledger["sections"][1]["previous_outcome"])
        self.assertTrue(ledger["sections"][1]["next_pressure"])

    def test_large_user_target_is_not_capped(self):
        ledger = build_project_continuity_ledger(
            EVIDENCE,
            {"target": 120000, "min": 117000, "max": 123000},
        )

        self.assertEqual(ledger["target_chars"], 120000)
        self.assertEqual(sum(item["target_chars"] for item in ledger["sections"]), 120000)
        self.assertEqual(ledger["section_count"], 6)

    def test_plain_script_fallback_preserves_story_order(self):
        beats = extract_project_story_beats(PLAIN_SCRIPT, target_chars=9000)
        ledger = build_project_continuity_ledger(
            PLAIN_SCRIPT,
            {"target": 9000, "min": 8800, "max": 9200},
        )

        self.assertEqual(len(beats), 9)
        self.assertTrue(all(item["source"] == "plain_text" for item in beats))
        self.assertIn("门怎么会从里面锁上", beats[0]["events"][0])
        self.assertIn("全部证据交给警方", beats[-1]["events"][-1])
        self.assertEqual(ledger["beat_source"], "plain_text")
        self.assertEqual(ledger["section_count"], 2)
        self.assertEqual(sum(item["target_chars"] for item in ledger["sections"]), 9000)
        self.assertEqual(ledger["characters"], ["林川", "许安"])

    def test_selected_and_wash_replace_old_project_memory(self):
        old_context = {
            "target_chars": 9000,
            "project_continuity_ledger": {"characters": ["旧项目人物"]},
        }

        selected_block = SelectedContinuityHarness().build_selected_project_continuity_block(
            PLAIN_SCRIPT,
            old_context,
        )
        self.assertIn("当前电影项目连续性账本", selected_block)
        self.assertNotIn("旧项目人物", selected_block)
        self.assertEqual(old_context["project_continuity_ledger"]["characters"], ["林川", "许安"])

        wash_source = PLAIN_SCRIPT.replace("林川", "陈默").replace("许安", "苏禾")
        wash_block = WashContinuityHarness().build_wash_project_continuity_block(
            wash_source,
            old_context,
        )
        self.assertIn("陈默、苏禾", wash_block)
        self.assertNotIn("林川", wash_block)
        self.assertEqual(old_context["project_continuity_ledger"]["characters"], ["陈默", "苏禾"])

    def test_selected_supplement_opening_prompt_builds_without_name_error(self):
        context = {
            "movie_name": "测试电影",
            "supplement_opening": True,
            "supplement_ending": False,
            "selected_full_source_chars": 5200,
            "target_chars": 5500,
            "word_min": 5300,
            "word_max": 5700,
        }

        prompt = SelectedPromptHarness().build_selected_full_prompt(PLAIN_SCRIPT, "", context)

        self.assertIn("本次开头约", prompt)
        self.assertIn("控制在", prompt)
        self.assertIn("causal_continuity_score", prompt)
        self.assertIn("reveal_payoff_score", prompt)

    def test_hidden_metrics_normalize_four_movie_quality_scores(self):
        metrics = normalize_script_metrics(
            {
                "causalContinuityScore": 82,
                "原创重构评分": 87,
                "retention_score": 0.79,
                "悬念兑现评分": "84%",
            }
        )

        self.assertEqual(metrics["causal_continuity_score"], 82)
        self.assertEqual(metrics["originality_score"], 87)
        self.assertEqual(metrics["retention_score"], 79)
        self.assertEqual(metrics["reveal_payoff_score"], 84)

    def test_wash_coverage_contract_uses_complete_source_without_name_error(self):
        context = {
            "wash_original_opening": "[陈默]别开门。",
            "wash_full_source_chars": 5200,
            "target_chars": 5500,
            "word_min": 5300,
            "word_max": 5700,
        }

        contract = WashContinuityHarness().build_wash_full_coverage_contract(
            PLAIN_SCRIPT,
            "[陈默]别开门。",
            context,
        )

        self.assertIn("全文覆盖硬规则", contract)
        self.assertIn("本次实际目标", contract)
        self.assertIn("causal_continuity_score", WashContinuityHarness().build_wash_full_metrics_instruction())

    def test_stability_score_reads_large_user_target(self):
        target = parse_target_range("本次根据实际需要生成120000字")

        self.assertEqual(target["target"], 120000)
        self.assertEqual(target["min"], 117000)
        self.assertEqual(target["max"], 123000)

    def test_prompt_block_contains_handoffs_and_reveal_gate(self):
        block = format_project_continuity_ledger(
            build_project_continuity_ledger(EVIDENCE, {"target": 12000})
        )

        self.assertIn("当前电影项目连续性账本", block)
        self.assertIn("承接上一结果", block)
        self.assertIn("延迟揭示闸门", block)
        self.assertIn("最早 3", block)
        self.assertNotIn("输出单元标题", block.splitlines()[-1])

    def test_full_generation_messages_include_runtime_continuity_ledger(self):
        context = {
            "recognized_text": EVIDENCE,
            "writing_evidence_reference": EVIDENCE,
        }
        messages = PromptHarness().build_video_copywriting_jiying_full_script_messages(
            "生成一篇剧情连贯的电影解说",
            context,
            {"target": 12000, "min": 11600, "max": 12400},
        )

        self.assertEqual([item["role"] for item in messages], ["system", "user"])
        self.assertIn("当前电影项目连续性账本", messages[1]["content"])
        self.assertIn("这些单元只用于内部组织", messages[1]["content"])
        self.assertEqual(context["project_continuity_ledger"]["section_count"], 3)
        self.assertEqual(context["project_continuity_ledger"]["characters"], ["林川", "许安", "周宁"])

    def test_low_causal_score_becomes_repairable_hard_issue(self):
        report = QualityReviewAgent().review(
            AgentComponent.VIDEO_COPYWRITING,
            True,
            {
                "causal_continuity_score": 58,
                "originality_score": 82,
                "retention_score": 78,
                "reveal_payoff_score": 80,
            },
        )

        self.assertFalse(report.passed)
        self.assertIn("causal_continuity", [item.code for item in report.issues])
        self.assertIn(
            "causal_continuity",
            [item.code for item in QualityReviewAgent.repairable_issues(report)],
        )

    def test_near_threshold_score_is_warning_not_delivery_blocker(self):
        report = QualityReviewAgent().review(
            AgentComponent.VIDEO_COPYWRITING,
            True,
            {"retention_score": 70},
        )

        self.assertTrue(report.passed)
        self.assertEqual(report.issues[0].code, "retention")
        self.assertEqual(report.issues[0].severity, "warning")

    def test_targeted_repair_protocol_returns_updated_quality_scores(self):
        messages = build_targeted_repair_messages(
            AgentComponent.VIDEO_COPYWRITING,
            "林川看到门被反锁。",
            [
                QualityIssue(
                    code="causal_continuity",
                    message="因果连续性不足",
                    severity="error",
                    location="剧情拍点",
                )
            ],
            evidence_reference="林川发现门从里面反锁，于是决定寻找许安。",
        )

        self.assertIn("causal_continuity_score", messages[1]["content"])
        self.assertIn("reveal_payoff_score", messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
