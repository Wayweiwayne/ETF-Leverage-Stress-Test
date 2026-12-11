"""Unit tests for the site monitor's page classification (no browser needed)."""
import importlib.util
import os
import unittest

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".github", "monitor", "check_site.py")
_spec = importlib.util.spec_from_file_location("check_site", _PATH)
check_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_site)

TITLE = "借錢投資 ETF 壓力測試 V40"


class ClassifyTests(unittest.TestCase):
    def test_healthy(self):
        ok, _ = check_site.classify("破產機率 3.0%", False, True, TITLE)
        self.assertTrue(ok)

    def test_exception_element(self):
        self.assertFalse(check_site.classify("x", True, True, TITLE)[0])

    def test_fatal_markers(self):
        for text in ("Traceback (most recent call last)", "ImportError: boom",
                     "網站正在更新或暫時故障，請稍後重新整理。",
                     "The site is updating or temporarily down", "Oh no.", "Error running app"):
            ok, reason = check_site.classify(text, False, True, TITLE)
            self.assertFalse(ok, text)
            self.assertTrue(check_site.is_final(reason), text)

    def test_generic_error_ignored_when_metrics_shown(self):
        self.assertTrue(check_site.classify("Error bars explained", False, True, TITLE)[0])

    def test_generic_error_without_metrics(self):
        self.assertFalse(check_site.classify("Error", False, False, TITLE)[0])

    def test_sleeping_is_not_final(self):
        ok, reason = check_site.classify("This app has gone to sleep due to inactivity", False, False, "")
        self.assertFalse(ok)
        self.assertFalse(check_site.is_final(reason))

    def test_loading_and_wrong_title(self):
        self.assertFalse(check_site.classify("", False, False, "")[0])
        self.assertFalse(check_site.classify("ok", False, True, "Streamlit")[0])
        self.assertFalse(check_site.is_final(check_site.classify("", False, False, "")[1]))

    def test_none_inputs(self):
        self.assertFalse(check_site.classify(None, False, False, None)[0])


if __name__ == "__main__":
    unittest.main()
