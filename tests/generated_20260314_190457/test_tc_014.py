import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class AuthenticationPage(BasePage):
    def enter_email(self, email):
        self.page.fill("#ap_email", email)
        self.page.click("#continue")

    def enter_password(self, password):
        self.page.fill("#ap_password", password)
        self.page.click("#signInSubmit")


@pytest.mark.negative
def test_tc_014_wrong_password_error(page, app_url):
    """Verify error message is displayed when an incorrect password is entered."""
    auth_page = AuthenticationPage(page, app_url)
    page.goto(f"{app_url}/ap/signin")
    auth_page.enter_email("validuser@example.com")
    auth_page.enter_password("WrongPassword")
    error_box = page.locator("#auth-error-message-box")
    expect(error_box).to_be_visible()
    error_text = error_box.inner_text().lower()
    assert "problem" in error_text or "protect your account" in error_text, "Expected authentication error message for wrong password"
