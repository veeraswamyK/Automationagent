import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class AuthenticationPage(BasePage):
    def enter_email(self, email):
        self.page.fill("#ap_email", email)
        self.page.click("#continue")

    def submit_empty_password(self):
        self.page.fill("#ap_password", "")
        self.page.click("#signInSubmit")


@pytest.mark.negative
def test_tc_015_missing_password_error(page, app_url):
    """Verify inline error message when the password field is left blank."""
    auth_page = AuthenticationPage(page, app_url)
    page.goto(f"{app_url}/ap/signin")
    auth_page.enter_email("validuser@example.com")
    auth_page.submit_empty_password()
    error_locator = page.locator("#auth-password-missing-alert")
    expect(error_locator).to_be_visible()
    assert "Enter your password" in error_locator.inner_text(), "Expected inline error message 'Enter your password'"
