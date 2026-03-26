import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SearchPage(BasePage):
    def search_product(self, term):
        self.page.fill("#twotabsearchtextbox", term)
        self.page.click("#nav-search-submit-button")


@pytest.mark.smoke
def test_tc_001_successful_product_search(page, app_url):
    """Verify that searching for a product returns relevant results."""
    search_page = SearchPage(page, app_url)
    search_page.navigate()
    search_page.search_product("iPhone 15")
    results_text = page.locator(".a-color-state.a-text-bold")
    expect(results_text).to_be_visible()
    assert "iPhone 15" in results_text.inner_text(), "Failure: Search results do not contain the expected search term 'iPhone 15'"
