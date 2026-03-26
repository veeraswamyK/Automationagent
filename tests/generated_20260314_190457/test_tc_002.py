import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class LoginPage(BasePage):
    def login(self, email, password):
        self.page.click("#nav-link-accountList")
        self.page.fill("#ap_email", email)
        self.page.click("#continue")
        self.page.fill("#ap_password", password)
        self.page.click("#signInSubmit")


@pytest.mark.smoke
def test_tc_002_login_valid_credentials(page, app_url):
    """Verify user can login with valid credentials."""
    login_page = LoginPage(page, app_url)
    login_page.navigate()
    login_page.login("validuser@example.com", "ValidPassword123")
    user_header = page.locator("#nav-link-accountList-nav-line-1")
    expect(user_header).to_be_visible()
    assert "Hello" in user_header.inner_text(), "Failure: User name header not found after login"
