import logging

import streamlit as st

# Shown instead of any traceback (SPEC-v40 7-1). Plain text on purpose: it must work when i18n itself is broken.
_DOWN = {
    "zh": "網站正在更新或暫時故障，請稍後重新整理。",
    "en": "The site is updating or temporarily down. Please refresh in a minute.",
}


def _is_control_flow(exc):
    """st.rerun / st.stop / st.switch_page raise these; they are not errors (BaseException subclasses)."""
    return any(c.__name__ in ("ScriptControlException", "RerunException", "StopException")
               for c in type(exc).__mro__)


def _show_down(lang=None):
    texts = [_DOWN[lang]] if lang in _DOWN else list(_DOWN.values())
    for text in texts:
        st.error(text, icon="🛠️")


def _run():
    import i18n
    import ui_state as ui
    from i18n import t
    from version import APP_VERSION

    i18n.set_lang(ui.read_lang())  # before anything else is drawn: the page names below are already in this language

    st.set_page_config(page_title=t("借錢投資 ETF 壓力測試 {APP_VERSION}", APP_VERSION=APP_VERSION), layout="wide")

    pg = st.navigation([
        st.Page("main_page.py", title=t("壓力測試"), default=True),
        st.Page("pages/1_Model_Details.py", title=t("計算方法說明"), icon="🧮"),
    ])
    pg.run()


try:
    _run()
except BaseException as exc:  # noqa: BLE001 - control flow is re-raised below, everything else gets the plain screen
    if _is_control_flow(exc) or not isinstance(exc, Exception):
        raise
    logging.getLogger("etf_stress_test").error("Page failed: %s", exc, exc_info=True)  # full traceback, server log only
    try:
        import i18n as _i18n
        _lang = _i18n.lang()
    except Exception:  # noqa: BLE001 - the language module is itself broken: show both languages
        _lang = None
    try:
        st.set_page_config(page_title="ETF", layout="wide")  # no-op error if the run already set it
    except Exception:  # noqa: BLE001
        pass
    _show_down(_lang)
