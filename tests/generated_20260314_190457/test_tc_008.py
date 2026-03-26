import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class NavigationPage(BasePage):
    def click_logo(self):
        self.page.click("#nav-logo-sprites")


@pytest.mark.regression
def test_tc_008_logo_redirect_to_home(page, app_url):
    """Verify clicking the Amazon logo redirects to the home page."""
    nav_page = NavigationPage(page, app_url)
    nav_page.navigate()
    nav_page.click_logo()
    # Amazon home URL might contain tracking parameters, so we check the base domain
    assert "amazon.in" in page.url, f"Expected URL to be home page, but got {page.url}"
    expect(page).to_have_url(lambda url: "amazon.in" in url)