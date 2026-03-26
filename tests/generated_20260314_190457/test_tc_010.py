import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class SecurityPage(BasePage):
    def search(self, term):
        self.page.fill("#twotabsearchtextbox", term)
        self.page.click("#nav-search-submit-button")


@pytest.mark.negative
def test_tc_010_xss_in_search_bar(page, app_url):
    """Verify search bar sanitizes XSS payloads and does not execute scripts."""
    sec_page = SecurityPage(page, app_url)
    sec_page.navigate()
    
    dialog_appeared = False
    def handle_dialog(dialog):
        nonlocal dialog_appeared
        dialog_appeared = True
        dialog.dismiss()
    
    page.on("dialog", handle_dialog)
    xss_payload = "<script>alert('XSS')</script>"
    sec_page.search(xss_payload)
    
    assert not dialog_appeared, "XSS script was executed: alert box appeared"
    # Verify the payload is treated as text
    expect(page.locator("body")).to_contain_text("<script>")