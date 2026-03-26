import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class RegistrationPage(BasePage):
    def fill_registration_passwords(self, password, confirm_password):
        self.page.fill("#ap_password", password)
        self.page.fill("#ap_password_check", confirm_password)
        self.page.click("#continue")


@pytest.mark.negative
def test_tc_012_password_confirmation_mismatch(page, app_url):
    """Verify error message when password and confirmation password do not match."""
    reg_page = RegistrationPage(page, app_url)
    # Navigating directly to registration page for the test
    page.goto(f"{app_url}/ap/register")
    reg_page.fill_registration_passwords("Password123", "Password321")
    error_locator = page.locator("#auth-password-mismatch-alert")
    expect(error_locator).to_be_visible()
    assert "Passwords must match" in error_locator.inner_text(), "Expected 'Passwords must match' error message"
