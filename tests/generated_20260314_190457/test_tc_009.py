import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SecurityPage(BasePage):
    def search(self, term):
        self.page.fill("#twotabsearchtextbox", term)
        self.page.click("#nav-search-submit-button")


@pytest.mark.negative
def test_tc_009_sql_injection_search_bar(page, app_url):
    """Verify search bar handles SQL injection strings as literal strings."""
    sec_page = SecurityPage(page, app_url)
    sec_page.navigate()
    sql_payload = "' OR 1=1 --"
    sec_page.search(sql_payload)
    # Check that no database error messages are displayed
    body_text = page.locator("body").inner_text().lower()
    assert "sql error" not in body_text and "database error" not in body_text, "System should not expose database errors"
    expect(page.locator("#twotabsearchtextbox")).to_have_value(sql_payload)