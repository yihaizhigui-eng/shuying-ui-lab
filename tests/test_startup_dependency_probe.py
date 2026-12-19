# -*- coding: utf-8 -*-

import unittest
from pathlib import Path

from startup_dependency_probe import _build_file_checks


class StartupDependencyProbeTest(unittest.TestCase):
    def test_source_mode_skips_frozen_only_files(self):
        root = Path(__file__).resolve().parents[1]
        checks = _build_file_checks(root, root / "_internal", frozen=False)

        self.assertTrue(checks["startup_errors_source"]["ok"])
        self.assertFalse(checks["startup_errors_source"].get("skipped", False))
        for name in (
            "ctypes_pyd",
            "libffi",
            "tkinter_pyd",
            "tcl_dll",
            "tk_dll",
            "native_launcher_internal",
            "powershell_launcher",
            "native_launcher_customer",
            "customer_bat",
        ):
            self.assertTrue(checks[name]["ok"])
            self.assertTrue(checks[name]["skipped"])


if __name__ == "__main__":
    unittest.main()
