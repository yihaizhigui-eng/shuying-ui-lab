# -*- coding: utf-8 -*-

import unittest

from shuying_app.features.script_workspace.ending_contract import (
    count_ending_chars,
    get_ending_contract,
)
from shuying_app.features.script_workspace.length_target import resolve_length_target_context
from shuying_app.features.script_workspace.tv_ending import (
    build_tv_ending_messages,
    compose_tv_ending,
    validate_tv_ending_text,
)


class TvEndingContractTests(unittest.TestCase):
    def test_wash_tv_ending_length_contract_is_user_range(self):
        contract = get_ending_contract("wash", "tv")

        self.assertEqual(contract.target_chars, 125)
        self.assertEqual(contract.min_chars, 100)
        self.assertEqual(contract.max_chars, 150)
        self.assertEqual(contract.range_text, "一百至一百五十个汉字")

    def test_selected_tv_ending_length_contract_stays_at_selected_range(self):
        contract = get_ending_contract("selected", "tv")

        self.assertEqual(contract.target_chars, 300)
        self.assertEqual(contract.min_chars, 280)
        self.assertEqual(contract.max_chars, 320)

    def test_tv_ending_enters_total_target(self):
        source = "林野翻出旧照片，发现十年前的失踪案并没有结束。" * 6

        base = resolve_length_target_context(
            "wash",
            source,
            source_chars=count_ending_chars(source),
        )
        with_tv = resolve_length_target_context(
            "wash",
            source,
            tv_ending=True,
            source_chars=count_ending_chars(source),
        )
        contract = get_ending_contract("wash", "tv")

        self.assertGreaterEqual(with_tv["story_floor_chars"], base["story_floor_chars"] + contract.min_chars)
        self.assertGreater(with_tv["word_min"], base["word_min"])
        self.assertGreater(with_tv["word_max"], base["word_max"])


class TvEndingPromptTests(unittest.TestCase):
    def test_prompt_requires_internal_scope_judgment_without_outputting_it(self):
        messages = build_tv_ending_messages(
            "林野把证据交出去，旧案里躲着的人终于露面。",
            "wash",
            context={"movie_name": "旧案迷踪第12集"},
        )
        prompt = "\n".join(message["content"] for message in messages)

        self.assertIn("必须先在内部判断", prompt)
        self.assertIn("不要输出判断过程", prompt)
        self.assertNotIn("不要称呼它为单集", prompt)

    def test_validate_allows_episode_language_but_rejects_meta_scope(self):
        ending = (
            "本集最后，林野没有等来一个轻松答案，他选择把证据交出去，也把自己推到更难的位置。"
            "那些沉默的人还在躲，可他已经明白，真相不是用来安慰人的，是要有人替它付出代价。"
            "他付出的不是一时勇气，而是从此再也不能回到安全角落里的平静。"
        )

        self.assertEqual(validate_tv_ending_text(ending, mode="wash"), ending)
        with self.assertRaisesRegex(RuntimeError, "泄露素材范围判断过程"):
            validate_tv_ending_text("当前文案覆盖的是单集，所以这里只总结本集。", mode=None)

    def test_validate_rejects_future_episode_and_ai_cliche(self):
        with self.assertRaisesRegex(RuntimeError, "补写了后续剧情"):
            validate_tv_ending_text("下一集林野会继续追查真正的幕后人物。", mode=None)

        with self.assertRaisesRegex(RuntimeError, "AI总结套话"):
            validate_tv_ending_text("总的来说，这段故事说明真相迟早会出现。", mode=None)

    def test_compose_tv_ending_keeps_user_signoff_at_the_end(self):
        signoff = "好了今天就聊到这里，感谢你把这段时间留给电影，也留给我。我是龟龟。"
        body = f"林野把证据交出去。\n\n{signoff}"
        ending = "这一刻，他失去的不是退路，而是继续装作不知道的可能。"

        composed = compose_tv_ending(body, ending)

        self.assertIn("林野把证据交出去。\n\n这一刻", composed)
        self.assertTrue(composed.endswith(signoff))
        self.assertLess(composed.index(ending), composed.index(signoff))


if __name__ == "__main__":
    unittest.main()
