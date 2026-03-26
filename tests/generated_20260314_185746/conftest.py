import pytest
import sys
import os
from playwright.sync_api import sync_playwright, Page
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

APP_URL = "https://dev.urbuddi.com/login"
BROWSER_NAME = "chromium"
HEADLESS = False
SLOW_MO = 500


def pytest_configure(config):
    config.addinivalue_line("markers", "smoke: smoke tests")
    config.addinivalue_line("markers", "regression: regression tests")
    config.addinivalue_line("markers", "negative: negative tests")
    config.addinivalue_line("markers", "boundary: boundary tests")


@pytest.fixture(scope="session")
def app_url():
    return os.getenv("APP_URL", APP_URL)


@pytest.fixture(scope="session")
def browser_instance():
    with sync_playwright() as p:
        launcher = getattr(p, BROWSER_NAME)
        browser = launcher.launch(headless=HEADLESS, slow_mo=SLOW_MO)
        yield browser
        browser.close()


@pytest.fixture(scope="function")
def page(browser_instance) -> Page:
    context = browser_instance.new_context(
        viewport={"width": 1366, "height": 768},
    )
    page = context.new_page()
    yield page
    context.close()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" and rep.failed:
        page_fixture = item.funcargs.get("page")
        if page_fixture:
            screenshot_dir = Path("reports/screenshots")
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            path = screenshot_dir / f"{item.name}_FAILED.png"
            try:
                page_fixture.screenshot(path=str(path))
                print(f"\nScreenshot saved: {path}")
            except Exception:
                pass
