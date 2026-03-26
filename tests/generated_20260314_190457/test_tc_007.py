import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class HomePage(BasePage):
    def get_search_placeholder(self):
        return self.page.get_attribute("#twotabsearchtextbox", "placeholder")


@pytest.mark.regression
def test_tc_007_verify_search_bar_placeholder(page, app_url):
    """Verify the search bar placeholder text is correct."""
    home_page = HomePage(page, app_url)
    home_page.navigate()
    placeholder = home_page.get_search_placeholder()
    assert placeholder == "Search Amazon.in", f"Expected placeholder 'Search Amazon.in', but found '{placeholder}'"