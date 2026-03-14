"""
ScriptConverter — writes pre-generated Playwright scripts to disk.
Script GENERATION is now done inside TestCaseGenerator (parallel with test cases).
This module handles: POM scaffolding, conftest, pytest.ini, and file writing.
"""

from pathlib import Path
from typing import List, Dict, Any

from config.settings import Settings


FALLBACK_SCRIPT = """import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


@pytest.mark.smoke
def test_page_loads(page, app_url):
    \"\"\"Verify the page loads successfully.\"\"\"
    base = BasePage(page, app_url)
    base.navigate()
    assert page.title() != "", "Page title should not be empty"
"""


class ScriptConverter:
    """Writes pre-generated scripts to disk with full POM scaffolding."""

    def __init__(self, settings: Settings):
        self.settings = settings

    def write(
        self,
        scripts: Dict[str, str],
        output_dir: Path,
        app_url: str,
    ) -> List[Path]:
        """
        Write scripts dict {tc_id: python_code} to output_dir.
        Also creates conftest.py, pytest.ini, and BasePage POM.
        Returns list of all created file paths.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        generated: List[Path] = []

        # ── POM base page ──────────────────────────────────────────────────────
        pom_dir = output_dir / "pages"
        pom_dir.mkdir(exist_ok=True)

        pom_path = pom_dir / "base_page.py"
        pom_path.write_text(BASE_PAGE_TEMPLATE.format(app_url=app_url), encoding="utf-8")
        generated.append(pom_path)

        init_path = pom_dir / "__init__.py"
        init_path.write_text("", encoding="utf-8")
        generated.append(init_path)

        # ── conftest.py ────────────────────────────────────────────────────────
        conftest_path = output_dir / "conftest.py"
        conftest_path.write_text(CONFTEST_TEMPLATE.format(
            app_url=app_url,
            browser=self.settings.browser,
            headless=str(self.settings.headless),
            slow_mo=self.settings.slow_mo,
        ), encoding="utf-8")
        generated.append(conftest_path)

        # ── pytest.ini ─────────────────────────────────────────────────────────
        pytest_ini_path = output_dir / "pytest.ini"
        pytest_ini_path.write_text(PYTEST_INI, encoding="utf-8")
        generated.append(pytest_ini_path)

        # ── individual test scripts ────────────────────────────────────────────
        if not scripts:
            print("    ⚠️  No scripts provided — writing fallback script")
            scripts = {"TC_GENERIC": FALLBACK_SCRIPT}

        for tc_id, script_code in scripts.items():
            file_name = f"test_{tc_id.lower().replace('-', '_')}.py"
            script_path = output_dir / file_name
            script_path.write_text(script_code, encoding="utf-8")
            generated.append(script_path)
            print(f"{file_name}")

        return generated


# ── pytest.ini ────────────────────────────────────────────────────────────────

PYTEST_INI = """[pytest]
markers =
    smoke: Critical smoke tests (like TestNG smoke group)
    regression: Full regression suite (like TestNG regression group)
    negative: Negative test cases
    boundary: Boundary value tests
    ui: UI and visual tests
    navigation: Navigation and link tests
addopts = -v --tb=short
"""

# ── conftest.py template ──────────────────────────────────────────────────────

CONFTEST_TEMPLATE = """import pytest
import sys
import os
from playwright.sync_api import sync_playwright, Page
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

APP_URL = "{app_url}"
BROWSER_NAME = "{browser}"
HEADLESS = {headless}
SLOW_MO = {slow_mo}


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
        viewport={{"width": 1366, "height": 768}},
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
            path = screenshot_dir / f"{{item.name}}_FAILED.png"
            try:
                page_fixture.screenshot(path=str(path))
                print(f"\\nScreenshot saved: {{path}}")
            except Exception:
                pass
"""

# ── base_page.py template ─────────────────────────────────────────────────────

BASE_PAGE_TEMPLATE = """\"\"\"Base Page Object Model — reusable actions for all page objects.\"\"\"
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import Page, expect


class BasePage:
    \"\"\"Base class for all Page Objects — TestNG-style POM.\"\"\"

    def __init__(self, page: Page, base_url: str = "{app_url}"):
        self.page = page
        self.base_url = base_url

    def navigate(self, path: str = ""):
        self.page.goto(self.base_url + path)
        self.page.wait_for_load_state("domcontentloaded")

    def click(self, selector: str, timeout: int = 10000):
        self.page.wait_for_selector(selector, timeout=timeout)
        self.page.click(selector)

    def fill(self, selector: str, value: str, timeout: int = 10000):
        self.page.wait_for_selector(selector, timeout=timeout)
        self.page.fill(selector, value)

    def select_option(self, selector: str, value: str):
        self.page.select_option(selector, value)

    def get_text(self, selector: str) -> str:
        return self.page.locator(selector).inner_text()

    def is_visible(self, selector: str, timeout: int = 5000) -> bool:
        try:
            self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception:
            return False

    def assert_text_visible(self, text: str, timeout: int = 10000):
        expect(self.page.get_by_text(text)).to_be_visible(timeout=timeout)

    def assert_visible(self, selector: str, timeout: int = 10000):
        expect(self.page.locator(selector)).to_be_visible(timeout=timeout)

    def assert_url_contains(self, part: str):
        assert part in self.page.url, \\
            f"Expected URL to contain '{{part}}', got '{{self.page.url}}'"

    def assert_element_has_text(self, selector: str, text: str):
        expect(self.page.locator(selector)).to_contain_text(text)

    def wait_for_load(self):
        self.page.wait_for_load_state("networkidle")

    def take_screenshot(self, name: str = "screenshot") -> bytes:
        return self.page.screenshot()

    def clear_and_fill(self, selector: str, value: str):
        self.page.fill(selector, "")
        self.page.fill(selector, value)

    def press_key(self, selector: str, key: str):
        self.page.press(selector, key)

    def get_element_count(self, selector: str) -> int:
        return self.page.locator(selector).count()
"""
