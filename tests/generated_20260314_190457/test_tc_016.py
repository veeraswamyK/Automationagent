import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class RegistrationPage(BasePage):
    def enter_mobile(self, mobile):
        self.page.fill("#ap_email", mobile)

    def click_continue(self):
        self.page.click("input#continue")

    def get_error_message(self):
        return self.page.locator(".a-alert-content").first.inner_text()


@pytest.mark.negative
def test_tc_016_phone_format_validation(page, app_url):
    """Verify error message for short phone number."""
    reg_page = RegistrationPage(page, app_url)
    page.goto(f"{app_url}/ap/signin?openid.pape.max_auth_age=0&openid.return_to=https%3A%2F%2Fwww.amazon.in%2F%3Fref_%3Dnav_signin&openid.identity=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.assoc_handle=inflex&openid.mode=checkid_setup&openid.claimed_id=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.ns=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0")
    reg_page.enter_mobile("12345")
    reg_page.click_continue()
    error = reg_page.get_error_message()
    assert len(error) > 0, "Expected error message for invalid phone format"
