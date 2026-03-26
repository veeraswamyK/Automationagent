import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SearchPage(BasePage):
    def search_product(self, term):
        self.page.fill("#twotabsearchtextbox", term)
        self.page.click("#nav-search-submit-button")


@pytest.mark.negative
def test_tc_004_empty_search(page, app_url):
    """Verify behavior when submitting an empty search."""
    search_page = SearchPage(page, app_url)
    search_page.navigate()
    initial_url = page.url
    search_page.search_product("")
    # Amazon typically stays on the same page or appends empty query params
    assert page.url == initial_url or "k=" not in page.url or page.url.endswith("/"), "Failure: Page performed a search with empty input"
