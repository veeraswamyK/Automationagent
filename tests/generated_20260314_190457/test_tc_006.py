import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SearchPage(BasePage):
    def search(self, term):
        self.page.fill("#twotabsearchtextbox", term)
        self.page.click("#nav-search-submit-button")


@pytest.mark.boundary
def test_tc_006_search_special_characters(page, app_url):
    """Search with special characters and verify no results or filtering."""
    search_page = SearchPage(page, app_url)
    search_page.navigate()
    search_page.search("@#$%^&*")
    # Amazon typically shows a 'no results' message or the search term in a specific container
    results_text = page.locator("div.s-main-slot").inner_text()
    assert "@#$%^&*" in results_text or "No results for" in results_text, "System should display no results or handle special characters safely"