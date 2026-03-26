import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SearchPage(BasePage):
    def search_product(self, term):
        self.page.fill("#twotabsearchtextbox", term)
        self.page.click("#nav-search-submit-button")


@pytest.mark.boundary
def test_tc_005_search_max_chars(page, app_url):
    """Verify system handles maximum character limit in search bar."""
    search_page = SearchPage(page, app_url)
    search_page.navigate()
    long_term = "A" * 500
    search_page.search_product(long_term)
    # Verify the page handles the request without crashing (e.g., search box still exists or results container is present)
    search_box = page.locator("#twotabsearchtextbox")
    expect(search_box).to_be_visible()
    assert search_box.is_visible(), "Failure: System did not handle long search string gracefully"
