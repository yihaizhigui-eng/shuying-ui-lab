# -*- coding: utf-8 -*-

import inspect
import re
import unittest

from shuying_app.features.script_workspace.ending_contract import get_ending_contract
from shuying_app.features.script_workspace.length_target import (
    _component_minimum_output_chars,
    resolve_length_target_context,
)
from shuying_app.features.script_workspace.movie_ending import compose_movie_ending
from shuying_app.features.script_workspace.opening_contract import (
    OPENING_MAX_CHARS,
    OPENING_MIN_CHARS,
    OPENING_TARGET_CHARS,
    build_reserved_body_context,
    strip_independent_opening_from_delivery,
)
from shuying_app.features.selected.logic_worker import SelectedLogicWorkerMixin
from shuying_app.features.wash.pipeline_finish import WashPipelineFinishMixin
from shuying_app.features.wash.pipeline_full_style import WashPipelineFullStyleMixin
from shuying_app.features.wash.pipeline_lifecycle import WashPipelineLifecycleMixin
from shuying_app.features.wash.similarity_score import WashSimilarityScoreMixin
from shuying_app.services.output_length_control import (
    apply_output_length_contract_to_payload,
    build_output_length_contract,
    estimate_output_token_cap,
)


class WashHarness(WashPipelineFullStyleMixin, WashSimilarityScoreMixin):
    def count_wash_text_chars(self, text):
        return len(re.sub(r"\s+", "", str(text or "")))

    def normalize_dialogue_marker_format(self, text):
        return str(text or "")

    def strip_dialogue_marker_word(self, text):
        return str(text or "").strip()

    def is_wash_dialogue_line_for_similarity(self, line):
        return bool(self.get_wash_full_canonical_dialogue_line(line))


class WashDeliveryHarness(WashPipelineLifecycleMixin):
    def __init__(self):
        self.repair_context = None

    def count_wash_text_chars(self, text):
        return len(re.sub(r"\s+", "", str(text or "")))

    def get_wash_full_length_issue(self, text, context=None):
        count = self.count_wash_text_chars(text)
        low = int((context or {}).get("word_min") or 0)
        high = int((context or {}).get("word_max") or 0)
        if low and count < low:
            return f"当前约 {count} 字，低于目标下限 {low} 字"
        if high and count > high:
            return f"当前约 {count} 字，超过目标上限 {high} 字"
        return ""

    def get_wash_full_length_distance(self, text, context=None):
        count = self.count_wash_text_chars(text)
        low = int((context or {}).get("word_min") or 0)
        high = int((context or {}).get("word_max") or 0)
        if low and count < low:
            return low - count
        if high and count > high:
            return count - high
        return 0

    def repair_wash_full_length_if_needed(self, api, task_id, source_text, current_text, selected_model, context):
        self.repair_context = dict(context or {})
        return "B" * 100, True

    def repair_wash_full_local_overlength_if_needed(self, source_text, current_text, context):
        return current_text, False

    def wash_full_dialogue_blocks_preserved(self, source_text, result_text):
        return True

    def normalize_wash_pipeline_text_for_delivery(self, text, context=None):
        return str(text or "").strip()


class BoolVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value


class WashLengthDialogueContractsTest(unittest.TestCase):
    def test_tv_ending_enters_total_target_and_body_budget(self):
        source = "\n".join(["body line with enough detail for the script budget."] * 80)
        no_ending = resolve_length_target_context("wash", source, tv_ending=False)
        with_tv = resolve_length_target_context("wash", source, tv_ending=True)
        tv_contract = get_ending_contract("wash", "tv")

        self.assertGreaterEqual(with_tv["story_floor_chars"], no_ending["story_floor_chars"] + tv_contract.min_chars)
        self.assertGreaterEqual(with_tv["target_chars"], no_ending["target_chars"])
        self.assertGreaterEqual(with_tv["word_min"], no_ending["word_min"])
        self.assertGreaterEqual(with_tv["word_max"], no_ending["word_max"])

        body_context = build_reserved_body_context(with_tv, tv_contract.target_chars)
        self.assertEqual(body_context["word_max"], max(1, with_tv["word_max"] - tv_contract.target_chars))
        self.assertEqual(body_context["target_chars"], max(1, with_tv["target_chars"] - tv_contract.target_chars))

    def test_tv_ending_checkbox_raises_minimum_output_chars(self):
        source = "\n".join(["body line with enough detail for the script budget."] * 80)
        source_chars = len(re.sub(r"\s+", "", source))
        no_ending_context = resolve_length_target_context("wash", source, tv_ending=False, source_chars=source_chars)
        tv_contract = get_ending_contract("wash", "tv")
        host = type(
            "Host",
            (),
            {
                "wash_supplement_ending_var": BoolVar(False),
                "wash_tv_ending_var": BoolVar(True),
            },
        )()

        minimum = _component_minimum_output_chars(host, "wash", source, source_chars)

        self.assertEqual(minimum, no_ending_context["story_floor_chars"] + tv_contract.min_chars)

    def test_movie_ending_delivery_length_repair_uses_total_budget(self):
        harness = WashDeliveryHarness()
        context = {"word_min": 100, "word_max": 140, "target_chars": 120}
        body = "B" * 130
        ending = "E" * 30

        repaired_body, delivery, did_repair = harness.repair_wash_delivery_length_after_independent_ending_if_needed(
            api=None,
            task_id=1,
            source_text="source",
            body_text=body,
            ending_text=ending,
            selected_model="test-model",
            context=context,
            compose_ending=compose_movie_ending,
            label="movie ending",
        )

        self.assertTrue(did_repair)
        self.assertEqual(repaired_body, "B" * 100)
        self.assertIn(ending, delivery)
        self.assertEqual(harness.count_wash_text_chars(delivery), 130)
        self.assertLessEqual(harness.repair_context["word_max"], context["word_max"] - len(ending))

    def test_opening_contract_is_independent_from_delivery_body(self):
        self.assertEqual(OPENING_MIN_CHARS, 150)
        self.assertEqual(OPENING_TARGET_CHARS, 165)
        self.assertEqual(OPENING_MAX_CHARS, 180)

        original_opening = "ORIGINALOPENING"
        opening_text = "GENERATEDOPENING"
        intro_text = "INTRO."
        body_text = "BODYTEXT"
        delivery_text = "\n\n".join([original_opening, opening_text, intro_text, body_text])

        self.assertEqual(
            strip_independent_opening_from_delivery(
                delivery_text,
                original_opening,
                opening_text,
                intro_text,
            ),
            body_text,
        )

    def test_opening_and_tv_ending_pipeline_reserve_and_repair_delivery_length(self):
        wash_source = inspect.getsource(WashPipelineLifecycleMixin._wash_pipeline_worker_impl)
        selected_source = inspect.getsource(SelectedLogicWorkerMixin._selected_pipeline_worker_impl)
        wash_tv_append_block = wash_source.split("tv_ending_text = generate_tv_ending", 1)[1].split(
            'payload["body_text"]',
            1,
        )[0]

        self.assertIn('get_ending_contract("wash", "tv").target_chars', wash_source)
        self.assertIn('get_ending_contract("selected", "tv").target_chars', selected_source)
        self.assertNotIn("opening_reserved_chars", wash_source)
        self.assertNotIn("opening_reserved_chars", selected_source)
        self.assertIn("repair_wash_delivery_length_after_independent_ending_if_needed", wash_tv_append_block)
        self.assertIn("strip_independent_opening_from_delivery", wash_source)
        self.assertIn("strip_independent_opening_from_delivery", selected_source)
        self.assertIn('payload["effective_word_count"] = payload["word_count"]', wash_source)
        self.assertIn('payload["effective_word_count"] = payload["word_count"]', selected_source)

    def test_dialogue_ratio_issue_flags_non_dialogue_expansion(self):
        harness = WashHarness()
        source = "\n".join(
            [
                "[张三]你要干什么？",
                "[李四]我只是想问清楚。",
                "张三转身离开。",
                "李四站在原地沉默。",
            ]
        )
        expanded = "\n".join(
            [
                "[张三]你要干什么？",
                "[李四]我只是想问清楚。",
                "张三转身离开。",
                "李四站在原地沉默。",
                "这一刻局面已经变得很紧，屋里屋外的人都不敢再轻易开口。",
                "真正的压力不是一句话能解释清楚的，它压在所有人的选择上。",
            ]
        )

        self.assertEqual(harness.get_wash_full_dialogue_ratio_issue(source, source), "")
        issue = harness.get_wash_full_dialogue_ratio_issue(source, expanded)
        self.assertIn("对白占比改变", issue)

    def test_final_quality_issue_blocks_export(self):
        source = inspect.getsource(WashPipelineFinishMixin.finish_wash_pipeline)

        self.assertIn("hard_quality_issue = bool(length_issue or density_issue or final_quality_issue)", source)
        self.assertIn('exportable = not (similarity_status in {"high", "severe"} or hard_quality_issue)', source)
        self.assertIn("self.wash_result_ready = False", source)
        self.assertIn("不能导出", source)

    def test_openai_length_contract_uses_completion_token_limit(self):
        contract = build_output_length_contract(
            target_chars=1200,
            min_chars=1180,
            max_chars=1220,
            task_kind="wash_full",
            source="test",
        )
        payload = {
            "model": "gpt-5.5",
            "messages": [{"role": "user", "content": "写一段中文文案。"}],
            "max_tokens": 12000,
        }

        applied = apply_output_length_contract_to_payload(
            payload,
            provider={"name": "OpenAI", "base_url": "https://api.openai.com/v1"},
            task_kind="wash_full_generation",
            contract=contract,
        )

        self.assertIn("max_completion_tokens", applied)
        self.assertNotIn("max_tokens", applied)
        self.assertLess(applied["max_completion_tokens"], 12000)
        self.assertLessEqual(contract.hard_max_chars, 1280)

        non_reasoning = apply_output_length_contract_to_payload(
            {**payload, "model": "gpt-4o-mini"},
            provider={"name": "OpenAI", "base_url": "https://api.openai.com/v1"},
            task_kind="wash_full_generation",
            contract=contract,
        )
        self.assertIn("max_completion_tokens", non_reasoning)
        self.assertNotIn("max_tokens", non_reasoning)

    def test_reasoning_models_get_larger_completion_budget(self):
        contract = build_output_length_contract(
            target_chars=1200,
            min_chars=1180,
            max_chars=1220,
            task_kind="wash_full",
            source="test",
        )

        standard_cap = estimate_output_token_cap(
            contract,
            "gpt-4o-mini",
            {"name": "OpenAI", "base_url": "https://api.openai.com/v1"},
        )
        reasoning_cap = estimate_output_token_cap(
            contract,
            "gpt-5.5",
            {"name": "OpenAI", "base_url": "https://api.openai.com/v1"},
        )

        self.assertGreater(reasoning_cap, standard_cap)

    def test_baidu_length_contract_adds_completion_token_limit(self):
        contract = build_output_length_contract(
            target_chars=1200,
            min_chars=1180,
            max_chars=1220,
            task_kind="wash_full",
            source="test",
        )
        applied = apply_output_length_contract_to_payload(
            {
                "model": "ERNIE-X1",
                "messages": [{"role": "user", "content": "写一段中文文案。"}],
                "max_tokens": 12000,
            },
            provider={"name": "百度千帆", "base_url": "https://qianfan.baidubce.com/v2"},
            task_kind="wash_full_generation",
            contract=contract,
        )

        self.assertIn("max_completion_tokens", applied)
        self.assertIn("max_tokens", applied)
        self.assertEqual(applied["max_completion_tokens"], applied["max_tokens"])
        self.assertLess(applied["max_completion_tokens"], 12000)


if __name__ == "__main__":
    unittest.main()
