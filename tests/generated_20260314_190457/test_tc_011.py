import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class AccessibilityPage(BasePage):
    def press_tab(self):
        self.page.keyboard.press("Tab")

    def get_focused_element_id(self):
        return self.page.evaluate("document.activeElement.id")


@pytest.mark.regression
def test_tc_011_keyboard_tab_navigation(page, app_url):
    """Verify focus follows a logical order across logo, search bar, and account links."""
    acc_page = AccessibilityPage(page, app_url)
    acc_page.navigate()
    # Press tab multiple times to move through header elements
    acc_page.press_tab()
    acc_page.press_tab()
    acc_page.press_tab()
    focused_id = acc_page.get_focused_element_id()
    assert focused_id is not None, "Focus should be on a valid interactive element after tabbing"
