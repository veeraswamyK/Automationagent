from pathlib import Path
from typing import List, Dict
import ast

from config.settings import Settings


FALLBACK_SCRIPT = """
import pytest
from pages.base_page import BasePage


@pytest.mark.smoke
def test_page_loads(page, app_url):

    base = BasePage(page, app_url)

    base.navigate()

    assert page.title() != "", "Page title should not be empty"
"""


class ScriptConverter:

    def __init__(self, settings: Settings):
        self.settings = settings

    # ─────────────────────────────────────────────────────
    # MAIN WRITE
    # ─────────────────────────────────────────────────────

    def write(
        self,
        scripts: Dict[str, str],
        output_dir: Path,
        app_url: str,
    ) -> List[Path]:

        output_dir.mkdir(parents=True, exist_ok=True)

        generated_files: List[Path] = []

        # POM scaffold
        generated_files.extend(
            self._create_framework(output_dir, app_url)
        )

        # Fallback
        if not scripts:
            print("    ⚠️ No scripts generated — using fallback")
            scripts = {"TC_GENERIC": FALLBACK_SCRIPT}

        for tc_id, code in scripts.items():

            tc_id = tc_id.replace("-", "_").upper()

            if not self._is_valid_script(code):
                print(f"    ⚠️ Invalid script for {tc_id} — fallback used")
                code = FALLBACK_SCRIPT

            file_name = f"test_{tc_id.lower()}.py"

            file_path = output_dir / file_name

            # UTF-8 safe
            file_path.write_text(
                code,
                encoding="utf-8",
                errors="ignore"
            )

            generated_files.append(file_path)

            print(f"    ✅ {file_name}")

        return generated_files

    # ─────────────────────────────────────────────────────
    # VALIDATION
    # ─────────────────────────────────────────────────────

    def _is_valid_script(self, code: str) -> bool:

        if not code:
            return False

        # Prevent dangerous imports
        blocked = [
            "os.system",
            "subprocess",
            "shutil.rmtree",
            "__import__"
        ]

        for item in blocked:
            if item in code:
                return False

        # Must contain test function
        if "def test_" not in code:
            return False

        try:
            ast.parse(code)
            return True

        except SyntaxError:
            return False

    # ─────────────────────────────────────────────────────
    # FRAMEWORK GENERATION
    # ─────────────────────────────────────────────────────

    def _create_framework(
        self,
        output_dir: Path,
        app_url: str
    ) -> List[Path]:

        generated = []

        # pages/
        pages_dir = output_dir / "pages"
        pages_dir.mkdir(exist_ok=True)

        # __init__
        init_file = pages_dir / "__init__.py"
        init_file.write_text("", encoding="utf-8")
        generated.append(init_file)

        # base_page.py
        base_page = pages_dir / "base_page.py"

        base_page.write_text(
            BASE_PAGE_TEMPLATE.format(app_url=app_url),
            encoding="utf-8"
        )

        generated.append(base_page)

        # conftest.py
        conftest = output_dir / "conftest.py"

        conftest.write_text(
            CONFTEST_TEMPLATE.format(
                app_url=app_url,
                browser=self.settings.browser,
                headless=str(self.settings.headless),
                slow_mo=self.settings.slow_mo,
            ),
            encoding="utf-8"
        )

        generated.append(conftest)

        # pytest.ini
        pytest_ini = output_dir / "pytest.ini"

        pytest_ini.write_text(
            PYTEST_INI,
            encoding="utf-8"
        )

        generated.append(pytest_ini)

        return generated


# ─────────────────────────────────────────────────────
# PYTEST CONFIG
# ─────────────────────────────────────────────────────

PYTEST_INI = """
[pytest]
addopts = -v --tb=short

markers =
    smoke: Smoke tests
    regression: Regression tests
    negative: Negative tests
    boundary: Boundary tests
"""


# ─────────────────────────────────────────────────────
# CONFTEST
# ─────────────────────────────────────────────────────

CONFTEST_TEMPLATE = """
import pytest
from pathlib import Path
from playwright.sync_api import sync_playwright


APP_URL = "{app_url}"


@pytest.fixture(scope="session")
def app_url():
    return APP_URL


@pytest.fixture(scope="session")
def browser_instance():

    with sync_playwright() as p:

        browser_launcher = getattr(p, "{browser}")

        browser = browser_launcher.launch(
            headless={headless},
            slow_mo={slow_mo}
        )

        yield browser

        browser.close()


@pytest.fixture(scope="function")
def page(browser_instance):

    context = browser_instance.new_context(
        viewport={{"width": 1366, "height": 768}}
    )

    page = context.new_page()

    yield page

    context.close()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):

    outcome = yield

    rep = outcome.get_result()

    if rep.when == "call" and rep.failed:

        page = item.funcargs.get("page")

        if page:

            screenshot_dir = Path("reports/screenshots")

            screenshot_dir.mkdir(parents=True, exist_ok=True)

            path = screenshot_dir / f"{{item.name}}.png"

            try:
                page.screenshot(path=str(path))
                print(f"\\n📸 Screenshot saved: {{path}}")

            except Exception as e:
                print(f"Screenshot failed: {{e}}")
"""


# ─────────────────────────────────────────────────────
# BASE PAGE
# ─────────────────────────────────────────────────────

BASE_PAGE_TEMPLATE = """
from playwright.sync_api import expect


class BasePage:

    def __init__(self, page, base_url="{app_url}"):

        self.page = page
        self.base_url = base_url

    def navigate(self, path=""):

        self.page.goto(self.base_url + path)

        self.page.wait_for_load_state("networkidle")

    def click(self, selector):

        self.page.locator(selector).click()

    def fill(self, selector, value):

        locator = self.page.locator(selector)

        locator.fill(str(value))

    def wait(self, selector):

        self.page.wait_for_selector(selector)

    def text(self, selector):

        return self.page.locator(selector).inner_text()

    def visible(self, selector):

        return self.page.locator(selector).is_visible()

    def assert_visible(self, selector):

        expect(self.page.locator(selector)).to_be_visible()

    def assert_text(self, selector, text):

        expect(self.page.locator(selector)).to_contain_text(text)

    def screenshot(self, name="screenshot"):

        return self.page.screenshot(path=f"reports/screenshots/{{name}}.png")
"""