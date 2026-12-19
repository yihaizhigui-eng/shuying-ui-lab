# -*- coding: utf-8 -*-

import pathlib
import unittest

from shuying_app.agent_runtime.contracts import AgentComponent
from shuying_app.agent_runtime.requirements import build_agent_requirements


ROOT = pathlib.Path(__file__).resolve().parents[1]


class SelectedWebOpeningContractTest(unittest.TestCase):
    def test_agent_requirements_accept_web_selected_opening_keys(self):
        requirements = build_agent_requirements(
            AgentComponent.SELECTED,
            "按照当前精选作品设置处理整篇文案",
            {
                "supplementOpening": True,
                "openingStyle": "悬念提问",
                "supplementEnding": False,
                "tvEnding": True,
            },
        )

        self.assertTrue(requirements.supplement_opening)
        self.assertEqual(requirements.opening_style, "悬念提问")
        self.assertTrue(requirements.tv_ending)
        self.assertFalse(requirements.supplement_ending)

    def test_web_selected_payload_carries_opening_contract_switches(self):
        app_source = (ROOT / "app.js").read_text(encoding="utf-8")

        self.assertIn("supplementOpening", app_source)
        self.assertIn("supplement_opening", app_source)
        self.assertIn("openingStyle", app_source)
        self.assertIn("opening_style", app_source)
        self.assertIn("selectedContractOpening", app_source)
        self.assertIn("selectedOpeningLengthContract", app_source)
        self.assertIn("fixedPhraseTemplate", (ROOT / "server.js").read_text(encoding="utf-8"))

    def test_server_selected_local_result_uses_dynamic_movie_contract(self):
        server_source = (ROOT / "server.js").read_text(encoding="utf-8")

        self.assertIn("buildSelectedContractOpening", server_source)
        self.assertIn("selectedOpeningLengthContract", server_source)
        self.assertIn('fixedPhraseTemplate: false', server_source)
        self.assertIn("本次实际字数与首场戏动态锁定", server_source)

    def test_server_runtime_searches_bundled_legacy_tool_paths(self):
        server_source = (ROOT / "server.js").read_text(encoding="utf-8")

        self.assertIn(
            'underLegacy("runtime_local", "resources", "extra_resources", "ffmpeg", "ffmpeg.exe")',
            server_source,
        )
        self.assertIn(
            'underLegacy("runtime_local", "resources", "extra_resources", "downloaders", runtimeDir, executable)',
            server_source,
        )


if __name__ == "__main__":
    unittest.main()
