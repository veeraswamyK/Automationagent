"""
FrameworkBuilder v3.0
Discovers all pages of a web application, builds a permanent reusable
POM-based test framework with one page class and one test file per page.
Supports authenticated crawling via saved session state.
"""

import json
import httpx
import asyncio
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse
from playwright.async_api import async_playwright

from config.settings import Settings


class FrameworkBuilder:

    def __init__(self, settings: Settings):
        self.settings = settings
        self._auth_state: Optional[str] = None

    async def build(self, app_url: str, output_dir: Path):
        """
        Main build process:
        1. Use saved auth state if available
        2. Discover all pages
        3. Generate POM class and test file per page
        4. Write shared framework files
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        # Check for saved auth state from test_generator login
        auth_path = Path("reports/.auth_state.json")
        if auth_path.exists():
            self._auth_state = str(auth_path)
            print(f"    Using existing auth state for framework build")

        # Discover all pages
        print(f"\n    Discovering pages on {app_url} ...")
        pages = await self._discover_pages(app_url)
        print(f"    Found {len(pages)} pages: {[p['name'] for p in pages]}")

        # Scaffold directory structure
        self._scaffold(output_dir)

        # Generate POM class for each page
        print(f"\n    Generating POM classes ...")
        for page_info in pages:
            await self._generate_page_object(page_info, output_dir, app_url)
            print(f"    pages/{page_info['name'].lower()}_page.py")
            await asyncio.sleep(1)

        # Generate test file for each page
        print(f"\n    Generating test files ...")
        for page_info in pages:
            await self._generate_test_file(page_info, output_dir, app_url)
            print(f"    tests/{page_info['suite']}/test_{page_info['name'].lower()}.py")
            await asyncio.sleep(1)

        # Write all shared framework files
        self._write_conftest(output_dir, app_url)
        self._write_pytest_ini(output_dir)
        self._write_test_data(output_dir, pages)
        self._write_run_script(output_dir, app_url)
        self._write_readme(output_dir, app_url, pages)

        print(f"\n    Framework complete at: {output_dir}/")

    # ── PAGE DISCOVERY ────────────────────────────────────────────────────────

    async def _discover_pages(self, base_url: str) -> List[Dict]:
        pages = []
        visited = set()
        base_domain = urlparse(base_url).netloc

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=self.settings.headless)

                if self._auth_state and Path(self._auth_state).exists():
                    context = await browser.new_context(
                        storage_state=self._auth_state)
                    print(f"    Crawling with authenticated session")
                else:
                    context = await browser.new_context()

                page = await context.new_page()
                await page.goto(base_url, wait_until="networkidle", timeout=30000)

                info = await self._analyze_page(page, base_url, "Home")
                pages.append(info)
                visited.add(base_url)

                # Collect all navigation links
                nav_links = await page.evaluate("""() => {
                    return Array.from(document.querySelectorAll(
                        'nav a, header a, .nav a, .menu a, .sidebar a, ' +
                        '[role="navigation"] a, .navbar a'))
                        .map(a => ({ text: a.textContent.trim(), href: a.href }))
                        .filter(a => a.text && a.href &&
                                !a.href.startsWith('javascript') &&
                                !a.href.startsWith('mailto') &&
                                !a.href.startsWith('tel'))
                        .slice(0, 30)
                }""")

                print(f"    Found {len(nav_links)} navigation links to explore")

                for link in nav_links:
                    href = link["href"]
                    text = link["text"].strip()

                    if not href or href in visited:
                        continue
                    if urlparse(href).netloc != base_domain:
                        continue
                    if any(x in href for x in ["#", ".pdf", ".jpg", ".png", ".css", ".js"]):
                        continue
                    if len(pages) >= 15:
                        break

                    visited.add(href)
                    try:
                        await page.goto(href, wait_until="domcontentloaded", timeout=15000)
                        await asyncio.sleep(0.5)
                        page_name = self._url_to_name(href, text)
                        info = await self._analyze_page(page, href, page_name)
                        pages.append(info)
                        print(f"    Discovered: {page_name} -> {href}")
                    except Exception as e:
                        print(f"    Skipped {href}: {e}")

                await context.close()
                await browser.close()

        except Exception as e:
            print(f"    Discovery warning: {e}")
            if not pages:
                pages = [{"name": "Home", "url": base_url, "title": base_url,
                          "forms": [], "buttons": [], "inputs": [], "headings": [],
                          "suite": "smoke"}]

        return pages

    async def _analyze_page(self, page, url: str, name: str) -> Dict:
        try:
            title = await page.title()
            forms = await page.evaluate("""() => Array.from(document.forms).map(f => ({
                id: f.id, action: f.action,
                fields: Array.from(f.elements).map(el => ({
                    tag: el.tagName, type: el.type, name: el.name,
                    id: el.id, placeholder: el.placeholder, required: el.required
                }))
            }))""")
            buttons = await page.evaluate("""() =>
                Array.from(document.querySelectorAll(
                    'button,[role=button],input[type=submit]'))
                .map(b => ({ text: b.textContent.trim()||b.value, id: b.id, type: b.type }))
                .filter(b => b.text).slice(0, 20)""")
            inputs = await page.evaluate("""() =>
                Array.from(document.querySelectorAll('input,select,textarea'))
                .map(el => ({
                    type: el.type||'text', name: el.name||'',
                    id: el.id||'', placeholder: el.placeholder||'',
                    required: el.required
                })).filter(el => el.type !== 'hidden').slice(0, 20)""")
            headings = await page.evaluate("""() =>
                Array.from(document.querySelectorAll('h1,h2,h3'))
                .map(h => h.textContent.trim()).filter(Boolean).slice(0, 10)""")
        except Exception:
            title, forms, buttons, inputs, headings = name, [], [], [], []

        name_lower = name.lower()
        if any(k in name_lower for k in ["home", "login", "signin", "landing"]):
            suite = "smoke"
        elif any(k in name_lower for k in ["cart", "checkout", "payment", "order"]):
            suite = "regression"
        else:
            suite = "sanity"

        return {
            "name": name,
            "url": url,
            "title": title,
            "forms": forms,
            "buttons": buttons,
            "inputs": inputs,
            "headings": headings,
            "suite": suite,
        }

    # ── CODE GENERATION ───────────────────────────────────────────────────────

    async def _generate_page_object(self, page_info: Dict, output_dir: Path, app_url: str):
        prompt = self._pom_prompt(page_info, app_url)
        code = await self._call_llm(prompt)
        code = self._clean_code(code)
        path = output_dir / "pages" / f"{page_info['name'].lower()}_page.py"
        path.write_text(code, encoding="utf-8")

    async def _generate_test_file(self, page_info: Dict, output_dir: Path, app_url: str):
        prompt = self._test_prompt(page_info, app_url)
        code = await self._call_llm(prompt)
        code = self._clean_code(code)
        suite_dir = output_dir / "tests" / page_info["suite"]
        suite_dir.mkdir(parents=True, exist_ok=True)
        path = suite_dir / f"test_{page_info['name'].lower()}.py"
        path.write_text(code, encoding="utf-8")

    def _pom_prompt(self, page: Dict, app_url: str) -> str:
        return f"""Generate a Python Playwright Page Object Model class for this web page.

Page name: {page['name']}
URL: {page['url']}
Title: {page['title']}
Inputs: {json.dumps(page['inputs'][:10])}
Buttons: {json.dumps([b.get('text','') for b in page['buttons']][:10])}
Forms: {json.dumps(page['forms'][:2])}
Headings: {json.dumps(page['headings'][:5])}

STRICT RULES:
1. Class name must be {page['name']}Page
2. Only these imports:
   from playwright.sync_api import Page, expect
   from pages.base_page import BasePage
3. Extend BasePage
4. Include a navigate() method with the exact page URL
5. Include one method per input field
6. Include one method per button
7. Include assertion methods for key page elements
8. Use real selectors inferred from the DOM data above
9. Add a docstring to every method
10. Do not import allure

Return ONLY the Python code. No markdown. No explanation."""

    def _test_prompt(self, page: Dict, app_url: str) -> str:
        return f"""Generate comprehensive Playwright pytest tests for this page.

Page name: {page['name']}
URL: {page['url']}
Suite: {page['suite']}
Inputs: {json.dumps(page['inputs'][:10])}
Buttons: {json.dumps([b.get('text','') for b in page['buttons']][:10])}
Headings: {json.dumps(page['headings'][:5])}

STRICT RULES:
1. Only these imports:
   import pytest
   from playwright.sync_api import expect
   from pages.{page['name'].lower()}_page import {page['name']}Page
   from utils.data_loader import load_test_data
2. Use fixtures: page, app_url from conftest.py
3. TestNG-style marks:
   @pytest.mark.smoke      for High priority
   @pytest.mark.regression for Medium priority
   @pytest.mark.sanity     for quick checks
   @pytest.mark.negative   for error cases
   @pytest.mark.boundary   for edge cases
4. Generate minimum 6 test functions:
   - test_page_loads: verify page loads and has a title
   - test_ui_elements_present: verify key elements are visible
   - At least 2 positive flow tests
   - At least 2 negative or boundary tests
5. Each test must start with def test_
6. Each test must have a clear docstring
7. Each test must use assert with a descriptive failure message
8. Use {page['name']}Page POM class
9. Do not import allure

Return ONLY the Python code. No markdown. No explanation."""

    # ── SHARED FRAMEWORK FILES ────────────────────────────────────────────────

    def _scaffold(self, output_dir: Path):
        dirs = [
            "pages", "tests/smoke", "tests/regression",
            "tests/sanity", "test_data", "utils", "reports", "config"
        ]
        for d in dirs:
            (output_dir / d).mkdir(parents=True, exist_ok=True)
        for d in ["pages", "tests", "tests/smoke", "tests/regression",
                  "tests/sanity", "utils", "config"]:
            init = output_dir / d / "__init__.py"
            if not init.exists():
                init.write_text("", encoding="utf-8")
        (output_dir / "pages" / "base_page.py").write_text(BASE_PAGE, encoding="utf-8")
        (output_dir / "utils" / "data_loader.py").write_text(DATA_LOADER, encoding="utf-8")
        (output_dir / "utils" / "helpers.py").write_text(HELPERS, encoding="utf-8")

    def _write_conftest(self, output_dir: Path, app_url: str):
        content = CONFTEST_TEMPLATE.format(
            app_url=app_url,
            browser=self.settings.browser,
            headless=str(self.settings.headless),
            slow_mo=self.settings.slow_mo,
        )
        (output_dir / "conftest.py").write_text(content, encoding="utf-8")

    def _write_pytest_ini(self, output_dir: Path):
        (output_dir / "pytest.ini").write_text(PYTEST_INI, encoding="utf-8")

    def _write_test_data(self, output_dir: Path, pages: List[Dict]):
        data = {
            "users": {
                "valid": {"username": "testuser@example.com", "password": "Test@1234"},
                "invalid": {"username": "invalid@x.com", "password": "wrongpass"},
                "admin": {"username": "admin@example.com", "password": "Admin@1234"}
            },
            "search": {
                "valid_keywords": ["test", "sample"],
                "invalid_keywords": ["xyzabc123", "!@#$%"],
            },
            "payment": {
                "valid_card": {"number": "4111111111111111", "expiry": "12/26", "cvv": "123"},
                "invalid_card": {"number": "0000000000000000", "expiry": "01/20", "cvv": "000"}
            },
            "pages": [{"name": p["name"], "url": p["url"]} for p in pages]
        }
        path = output_dir / "test_data" / "test_data.json"
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _write_run_script(self, output_dir: Path, app_url: str):
        content = f'''"""Single command runner for the test framework."""
import subprocess, sys, argparse, os
from pathlib import Path
from datetime import datetime

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default="all",
                        choices=["all", "smoke", "regression", "sanity"])
    parser.add_argument("--html", action="store_true")
    parser.add_argument("--mark", help="Run by pytest mark e.g. smoke")
    args = parser.parse_args()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    Path(f"reports/{{ts}}").mkdir(parents=True, exist_ok=True)

    cmd = [sys.executable, "-m", "pytest"]
    cmd.append("tests/" if args.suite == "all" else f"tests/{{args.suite}}/")
    cmd += ["-v", "--tb=short", f"--alluredir=reports/allure-results-{{ts}}"]

    if args.html:
        cmd += [f"--html=reports/report-{{ts}}.html", "--self-contained-html"]
    if args.mark:
        cmd += ["-m", args.mark]

    env = {{**os.environ, "APP_URL": "{app_url}"}}
    print(f"Running: {{' '.join(cmd)}}")
    result = subprocess.run(cmd, env=env)
    sys.exit(result.returncode)

if __name__ == "__main__":
    main()
'''
        (output_dir / "run.py").write_text(content, encoding="utf-8")

    def _write_readme(self, output_dir: Path, app_url: str, pages: List[Dict]):
        page_list = "\n".join([
            f"  - {p['name']} -> tests/{p['suite']}/test_{p['name'].lower()}.py  [{p['suite']}]"
            for p in pages
        ])
        content = f"""# AI Test Framework v3
Target: {app_url}

## Pages Covered
{page_list}

## How to Run
    pip install playwright pytest pytest-playwright pytest-html allure-pytest
    playwright install chromium

    python run.py                     Run all tests
    python run.py --suite smoke       Smoke tests only
    python run.py --suite regression  Regression tests only
    python run.py --html              With HTML report
    python run.py --mark negative     Negative tests only
    pytest tests/smoke/ -v            Direct pytest

## Test Marks
    smoke       Critical tests, run on every deploy
    regression  Full suite, run nightly
    sanity      Quick checks
    negative    Error and invalid input tests
    boundary    Edge case tests
"""
        (output_dir / "README.md").write_text(content, encoding="utf-8")

    # ── LLM ───────────────────────────────────────────────────────────────────

    async def _call_llm(self, prompt: str) -> str:
        for attempt in range(3):
            try:
                if self.settings.llm_provider == "anthropic":
                    return await self._call_anthropic(prompt)
                elif self.settings.llm_provider == "gemini":
                    return await self._call_gemini(prompt)
                else:
                    return await self._call_openai(prompt)
            except Exception as e:
                if attempt < 2:
                    await asyncio.sleep(2)
                else:
                    return f"# LLM generation failed: {e}\npass\n"
        return ""

    async def _call_openai(self, prompt: str) -> str:
        import openai
        client = openai.AsyncOpenAI(api_key=self.settings.openai_api_key)
        resp = await client.chat.completions.create(
            model=self.settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2, max_tokens=4000,
        )
        return resp.choices[0].message.content.strip()

    async def _call_anthropic(self, prompt: str) -> str:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=self.settings.anthropic_api_key)
        resp = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}],
        )
        return resp.content[0].text.strip()

    async def _call_gemini(self, prompt: str) -> str:
        api_key = self.settings.gemini_api_key
        model = self.settings.llm_model or "gemini-2.0-flash"
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model}:generateContent?key={api_key}")
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 8192},
        }
        async with httpx.AsyncClient(timeout=300) as client:
            resp = await client.post(url, json=payload)
        if resp.status_code != 200:
            raise ValueError(f"Gemini error {resp.status_code}: {resp.text}")
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    # ── HELPERS ───────────────────────────────────────────────────────────────

    @staticmethod
    def _url_to_name(url: str, link_text: str = "") -> str:
        if link_text and len(link_text) < 30:
            name = re.sub(r"[^a-zA-Z0-9\s]", "", link_text).strip().title()
            name = name.replace(" ", "")
            if name:
                return name
        path = urlparse(url).path.strip("/").split("/")[-1] or "Home"
        return path.replace("-", " ").replace("_", " ").title().replace(" ", "")

    @staticmethod
    def _clean_code(raw: str) -> str:
        raw = raw.strip()
        if raw.startswith("```"):
            lines = raw.split("\n")
            lines = lines[1:] if lines[0].startswith("```") else lines
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines)
        return raw.strip()


# ── TEMPLATES ─────────────────────────────────────────────────────────────────

BASE_PAGE = '''"""Base Page Object — reusable Playwright actions for all page objects."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from playwright.sync_api import Page, expect


class BasePage:
    """Base class for all Page Objects."""

    def __init__(self, page: Page, base_url: str = ""):
        self.page = page
        self.base_url = base_url

    def navigate(self, path: str = ""):
        """Navigate to the base URL or a sub-path."""
        self.page.goto(self.base_url + path)
        self.page.wait_for_load_state("domcontentloaded")

    def click(self, selector: str, timeout: int = 10000):
        """Click an element by selector."""
        self.page.wait_for_selector(selector, timeout=timeout)
        self.page.click(selector)

    def fill(self, selector: str, value: str, timeout: int = 10000):
        """Fill a text input with a value."""
        self.page.wait_for_selector(selector, timeout=timeout)
        self.page.fill(selector, value)

    def clear_and_fill(self, selector: str, value: str):
        """Clear an input field and fill it with a new value."""
        self.page.fill(selector, "")
        self.page.fill(selector, value)

    def select_option(self, selector: str, value: str):
        """Select a dropdown option by value."""
        self.page.select_option(selector, value)

    def get_text(self, selector: str) -> str:
        """Get the text content of an element."""
        return self.page.locator(selector).inner_text()

    def is_visible(self, selector: str, timeout: int = 5000) -> bool:
        """Return True if the element is visible within the timeout."""
        try:
            self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception:
            return False

    def assert_visible(self, selector: str, timeout: int = 10000):
        """Assert that an element is visible on the page."""
        expect(self.page.locator(selector)).to_be_visible(timeout=timeout)

    def assert_text_visible(self, text: str, timeout: int = 10000):
        """Assert that specific text is visible on the page."""
        expect(self.page.get_by_text(text)).to_be_visible(timeout=timeout)

    def assert_url_contains(self, part: str):
        """Assert that the current URL contains the given string."""
        assert part in self.page.url, f"URL should contain \'{part}\', got \'{self.page.url}\'"

    def assert_title_contains(self, text: str):
        """Assert that the page title contains the given string."""
        assert text.lower() in self.page.title().lower(), \\
            f"Title should contain \'{text}\', got \'{self.page.title()}\'"

    def assert_element_has_text(self, selector: str, text: str):
        """Assert that an element contains specific text."""
        expect(self.page.locator(selector)).to_contain_text(text)

    def assert_element_count_gt(self, selector: str, count: int):
        """Assert that the number of matching elements is greater than count."""
        actual = self.page.locator(selector).count()
        assert actual > count, f"Expected more than {count} elements, got {actual}"

    def wait_for_load(self):
        """Wait for the page network to be idle."""
        self.page.wait_for_load_state("networkidle")

    def press_key(self, selector: str, key: str):
        """Press a keyboard key on an element."""
        self.page.press(selector, key)

    def get_element_count(self, selector: str) -> int:
        """Return the count of elements matching the selector."""
        return self.page.locator(selector).count()

    def scroll_to_bottom(self):
        """Scroll the page to the bottom."""
        self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

    def take_screenshot(self) -> bytes:
        """Take and return a full-page screenshot."""
        return self.page.screenshot(full_page=True)
'''

DATA_LOADER = '''"""Test data loader — reads test data from the JSON file."""
import json
from pathlib import Path


def load_test_data(key: str = None) -> dict:
    """Load test data from test_data/test_data.json."""
    data_file = Path(__file__).parent.parent / "test_data" / "test_data.json"
    if not data_file.exists():
        return {}
    data = json.loads(data_file.read_text(encoding="utf-8"))
    return data.get(key, {}) if key else data
'''

HELPERS = '''"""Common helper utilities for the test framework."""
import os
from pathlib import Path
from datetime import datetime


def get_timestamp() -> str:
    """Return the current datetime as a formatted string."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def get_app_url() -> str:
    """Return the application URL from environment variables."""
    return os.getenv("APP_URL", "")


def save_screenshot(page, test_name: str, status: str = "") -> Path:
    """Save a screenshot to reports/screenshots/ and return the path."""
    screenshot_dir = Path("reports/screenshots")
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    path = screenshot_dir / f"{test_name}_{status}_{get_timestamp()}.png"
    page.screenshot(path=str(path), full_page=True)
    return path
'''

CONFTEST_TEMPLATE = '''import pytest
import sys
import os
from playwright.sync_api import sync_playwright, Page
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

APP_URL  = "{app_url}"
BROWSER  = "{browser}"
HEADLESS = {headless}
SLOW_MO  = {slow_mo}


def pytest_configure(config):
    for mark in ["smoke", "regression", "sanity", "negative", "boundary"]:
        config.addinivalue_line("markers", f"{{mark}}: {{mark}} tests")


@pytest.fixture(scope="session")
def app_url():
    """Return the application URL from environment or config."""
    return os.getenv("APP_URL", APP_URL)


@pytest.fixture(scope="session")
def browser_instance():
    """Create a shared browser instance for the test session."""
    with sync_playwright() as p:
        browser = getattr(p, BROWSER).launch(headless=HEADLESS, slow_mo=SLOW_MO)
        yield browser
        browser.close()


@pytest.fixture(scope="function")
def page(browser_instance) -> Page:
    """Create a new browser page for each test function."""
    context = browser_instance.new_context(viewport={{"width": 1366, "height": 768}})
    page = context.new_page()
    yield page
    context.close()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Take a screenshot automatically when a test fails."""
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" and rep.failed:
        page_fixture = item.funcargs.get("page")
        if page_fixture:
            screenshot_dir = Path("reports/screenshots")
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = screenshot_dir / f"{{item.name}}_FAILED_{{ts}}.png"
            try:
                page_fixture.screenshot(path=str(path), full_page=True)
                print(f"\\nScreenshot saved: {{path}}")
            except Exception as e:
                print(f"\\nScreenshot failed: {{e}}")
'''

PYTEST_INI = """[pytest]
markers =
    smoke: Critical smoke tests
    regression: Full regression suite
    sanity: Quick sanity checks
    negative: Negative test cases
    boundary: Boundary value tests
addopts = -v --tb=short
testpaths = tests
"""
