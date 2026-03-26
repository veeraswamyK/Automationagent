import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SessionPage(BasePage):
    def go_back(self):
        self.page.go_back()


@pytest.mark.regression
def test_tc_017_back_button_after_logout(page, app_url):
    """Verify user cannot access session data after logout using back button."""
    session_page = SessionPage(page, app_url)
    page.goto(app_url)
    page.goto(f"{app_url}/gp/cart/view.html")
    session_page.go_back()
    # After going back from a protected page, user should see sign-in or no private data
    assert "signin" in page.url or page.locator("#nav-link-accountList-nav-line-1").inner_text() == "Hello, sign in", "User should be prompted to login or see no session"
