"""Base Page Object Model — reusable actions for all page objects."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.sync_api import Page, expect


class BasePage:
    """Base class for all Page Objects — TestNG-style POM."""

    def __init__(self, page: Page, base_url: str = "https://dev.urbuddi.com/login"):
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
        assert part in self.page.url, \
            f"Expected URL to contain '{part}', got '{self.page.url}'"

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
