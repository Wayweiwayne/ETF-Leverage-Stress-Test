#!/usr/bin/env python3
"""Daily health check of the live Streamlit web app (SPEC-v40 section 17).

Opens the app in headless Chromium, wakes it if it is asleep, and waits for the
home page to show its result metrics. Exit 0 = healthy, exit 1 = broken
(all attempts failed). Playwright is imported lazily so the classification logic
can be unit-tested without it.

Usage: python check_site.py [URL]      (or env SITE_URL)
"""
import os
import sys
import time

DEFAULT_URL = "https://etf-leverage-stress-test.streamlit.app"
TITLE_MARK = "借錢投資 ETF 壓力測試"

# Strings that mean the app is definitely broken, wherever they appear.
FATAL_MARKERS = (
    "Traceback",
    "ImportError",
    "ModuleNotFoundError",
    "網站正在更新或暫時故障",
    "The site is updating or temporarily down",
    "Oh no.",
    "Error running app",
)
SLEEP_MARKERS = ("gone to sleep", "get this app back up")

ATTEMPTS = 3
WAIT_BETWEEN = 180          # seconds between attempts
ATTEMPT_TIMEOUT = 300       # seconds per attempt (cold start can take 1-3 min)
SCREENSHOT = "last_failure.png"


def classify(page_text, has_exception, has_metrics, title):
    """Return (ok, reason) for one snapshot of the page."""
    page_text = page_text or ""
    title = title or ""
    if has_exception:
        return False, "Streamlit exception element on the page"
    for marker in FATAL_MARKERS:
        if marker in page_text:
            return False, f"error text on the page: {marker}"
    if has_metrics and TITLE_MARK in title:
        return True, "home page rendered with result metrics"
    if "Error" in page_text and not has_metrics:
        return False, "error text on the page: Error"
    if any(m in page_text for m in SLEEP_MARKERS):
        return False, "app is asleep (not woken yet)"
    if not has_metrics:
        return False, "result metrics not shown (yet)"
    return False, f"page title does not contain {TITLE_MARK!r}"


def is_final(reason):
    """True when a failed classification is a definite breakage (stop waiting)."""
    return reason.startswith(("Streamlit exception", "error text"))


def _snapshot(page):
    """Collect text / exception / metrics / title across the page and its frames."""
    texts, titles = [], []
    exc = metrics = False
    for frame in page.frames:
        try:
            texts.append(frame.inner_text("body", timeout=3000))
            titles.append(frame.title())
            exc = exc or frame.locator('[data-testid="stException"]').count() > 0
            metrics = metrics or frame.locator('[data-testid="stMetric"]').count() > 0
        except Exception:
            continue
    return "\n".join(texts), exc, metrics, " | ".join(titles)


def _wake(page):
    for frame in page.frames:
        try:
            btn = frame.get_by_role("button", name="Yes, get this app back up!")
            if btn.count() > 0:
                btn.first.click(timeout=5000)
                return True
        except Exception:
            continue
    return False


def run_attempt(browser, url, timeout=ATTEMPT_TIMEOUT):
    """One attempt. Returns (ok, reason, page); the page stays open for screenshots."""
    page = browser.new_page(viewport={"width": 1400, "height": 1000})
    deadline = time.time() + timeout
    reason = "timeout"
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
    except Exception as exc:
        return False, f"could not open page: {type(exc).__name__}", page
    woke = False
    while time.time() < deadline:
        text, exc, metrics, title = _snapshot(page)
        ok, reason = classify(text, exc, metrics, title)
        if ok:
            return True, reason, page
        if is_final(reason):
            return False, reason, page
        if _wake(page) and not woke:
            woke = True
            print("  app was asleep, clicked the wake-up button", flush=True)
        time.sleep(5)
    return False, f"timeout after {timeout}s; last state: {reason}", page


def write_summary(lines):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except OSError:
        pass


def main(argv=None):
    from playwright.sync_api import sync_playwright  # lazy: tests do not need it

    argv = sys.argv[1:] if argv is None else argv
    url = argv[0] if argv else os.environ.get("SITE_URL") or DEFAULT_URL
    wait = int(os.environ.get("RETRY_WAIT", WAIT_BETWEEN))
    timeout = int(os.environ.get("ATTEMPT_TIMEOUT", ATTEMPT_TIMEOUT))
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for n in range(1, ATTEMPTS + 1):
            print(f"Attempt {n}/{ATTEMPTS}: {url}", flush=True)
            try:
                ok, reason, page = run_attempt(browser, url, timeout)
            except Exception as exc:  # never crash without a verdict
                ok, reason, page = False, f"check crashed: {type(exc).__name__}: {exc}", None
            print(f"  {'OK' if ok else 'FAIL'}: {reason}", flush=True)
            results.append((n, ok, reason))
            if ok:
                break
            if page is not None:
                try:
                    page.screenshot(path=SCREENSHOT, full_page=True)
                except Exception:
                    pass
                page.close()
            if n < ATTEMPTS:
                time.sleep(wait)
        browser.close()
    healthy = results[-1][1]
    lines = [f"## Site check: {'healthy' if healthy else 'BROKEN'}", "", f"URL: {url}", ""]
    lines += [f"- Attempt {n}: {'OK' if ok else 'FAIL'} - {r}" for n, ok, r in results]
    write_summary(lines)
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())
