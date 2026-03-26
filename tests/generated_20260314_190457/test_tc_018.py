import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SignInPage(BasePage):
    def is_continue_enabled(self):
        return self.page.is_enabled("input#continue")


@pytest.mark.regression
def test_tc_018_verify_signin_button_state(page, app_url):
    """Verify Sign-In/Continue button is enabled by default."""
    signin_page = SignInPage(page, app_url)
    page.goto(f"{app_url}/ap/signin?openid.pape.max_auth_age=0&openid.return_to=https%3A%2F%2Fwww.amazon.in%2F%3Fref_%3Dnav_signin&openid.identity=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.assoc_handle=inflex&openid.mode=checkid_setup&openid.claimed_id=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select&openid.ns=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0")
    assert signin_page.is_continue_enabled(), "Continue button should be enabled by default"
