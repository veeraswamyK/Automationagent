import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class LoginPage(BasePage):
    def enter_email_and_continue(self, email):
        self.page.click("#nav-link-accountList")
        self.page.fill("#ap_email", email)
        self.page.click("#continue")


@pytest.mark.negative
def test_tc_003_login_invalid_email(page, app_url):
    """Verify error message for invalid email format during login."""
    login_page = LoginPage(page, app_url)
    login_page.navigate()
    login_page.enter_email_and_continue("invalid-email-format")
    error_message = page.locator("#auth-error-message-box")
    expect(error_message).to_be_visible()
    assert error_message.is_visible(), "Failure: Error message not displayed for invalid email format"
