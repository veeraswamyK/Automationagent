import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class NavigationPage(BasePage):
    def click_about_us(self):
        self.page.locator("footer a:has-text('About Us')").click()


@pytest.mark.regression
def test_tc_019_footer_link_redirection(page, app_url):
    """Verify About Us footer link redirects correctly."""
    nav_page = NavigationPage(page, app_url)
    page.goto(app_url)
    nav_page.click_about_us()
    assert "aboutamazon" in page.url or "About" in page.title(), "Should redirect to About Us page"
