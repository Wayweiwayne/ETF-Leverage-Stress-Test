"""SPEC-v40 7-1: an unexpected error shows a plain message, never a traceback; control flow passes through."""
import logging
import os
import sys
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "app.py")
ZH = "網站正在更新或暫時故障，請稍後重新整理。"
EN = "The site is updating or temporarily down. Please refresh in a minute."
FORBIDDEN = ("Traceback", "ImportError", "ModuleNotFoundError", ".py", "market_data", "import ")


def texts(at):
    out = [e.value for e in at.error] + [e.value for e in at.markdown] + [e.value for e in at.warning]
    out += [str(e.value) for e in at.exception]
    return out


class Broken:
    """Make `import market_data` (hence main_page.py) fail the way a bad deploy does."""

    def __enter__(self):
        self._saved = sys.modules.pop("market_data", None)
        sys.modules["market_data"] = None  # import raises ImportError
        return self

    def __exit__(self, *exc):
        sys.modules.pop("market_data", None)
        if self._saved is not None:
            sys.modules["market_data"] = self._saved


class ErrorScreen(unittest.TestCase):
    def run_app(self, url=None):
        at = AppTest.from_file(APP, default_timeout=60)
        if url:
            at.query_params["lang"] = url
        with Broken():
            return at.run()

    def assert_plain(self, at, shown, hidden):
        self.assertEqual(len(at.exception), 0)
        self.assertEqual([e.value for e in at.error], shown)
        blob = "\n".join(texts(at))
        for bad in FORBIDDEN + tuple(hidden):
            self.assertNotIn(bad, blob)

    def test_chinese_default(self):
        with self.assertLogs("etf_stress_test", "ERROR") as cm:
            at = self.run_app()
        self.assert_plain(at, [ZH], [EN])
        self.assertIn("Traceback", "\n".join(cm.output))  # full traceback goes to the log

    def test_english(self):
        with self.assertLogs("etf_stress_test", "ERROR"):
            at = self.run_app("en")
        self.assert_plain(at, [EN], [ZH])

    def test_i18n_broken_shows_both(self):
        at = AppTest.from_file(APP, default_timeout=60)
        saved = sys.modules.pop("i18n", None)
        sys.modules["i18n"] = None
        try:
            with self.assertLogs("etf_stress_test", "ERROR"):
                at.run()
        finally:
            sys.modules.pop("i18n", None)
            if saved is not None:
                sys.modules["i18n"] = saved
        self.assertEqual([e.value for e in at.error], [ZH, EN])

    def test_rerun_passes_through(self):
        with open(APP, encoding="utf-8") as f:
            source = f.read()
        source = source.replace(
            "    pg.run()", "    if not st.session_state.get('x'):\n        st.session_state['x'] = 1\n"
            "        st.rerun()\n    pg.run()\n    st.write('after-rerun')")
        path = os.path.join(HERE, "_tmp_rerun_app.py")  # next to the pages, so st.Page paths resolve
        with open(path, "w", encoding="utf-8") as f:
            f.write(source)
        try:
            with patch.object(logging.getLogger("etf_stress_test"), "error") as err:
                at = AppTest.from_file(path, default_timeout=60).run()
        finally:
            os.remove(path)
        err.assert_not_called()
        self.assertEqual(len(at.error), 0)
        self.assertEqual(len(at.exception), 0)
        self.assertIn("after-rerun", [m.value for m in at.markdown])

    def test_normal_app_unaffected(self):
        at = AppTest.from_file(APP, default_timeout=60).run()
        self.assertEqual(len(at.exception), 0)
        self.assertNotIn(ZH, [e.value for e in at.error])


if __name__ == "__main__":
    unittest.main()
