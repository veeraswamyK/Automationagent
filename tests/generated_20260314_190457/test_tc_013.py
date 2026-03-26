import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SessionPage(BasePage):
    def logout(self):
        self.page.hover("#nav-link-accountList")
        self.page.click("#nav-item-signout")


@pytest.mark.smoke
def test_tc_013_logout_functionality(page, app_url):
    """Verify user is logged out and redirected to the Sign-In page."""
    session_page = SessionPage(page, app_url)
    session_page.navigate()
    # Pre-condition: User should be logged in; performing logout steps
    session_page.logout()
    expect(page).to_have_url(lambda url: "signin" in url)
    header = page.locator("h1")
    assert "Sign in" in header.inner_text() or "Sign-In" in header.inner_text(), "User should be redirected to Sign-In page after logout"
