import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class LoginPage(BasePage):
    def __init__(self, page, url):
        super().__init__(page)
        self.url = url

    def navigate(self):
        self.page.goto(self.url)

    def login(self, email, password):
        self.fill("#userEmail", email)
        self.fill("#userPassword", password)
        self.click("button:has-text('Login')")


@pytest.mark.smoke
def test_tc_001_successful_login(page, app_url):
    """Successful login with valid credentials"""
    login_page = LoginPage(page, app_url)
    login_page.navigate()
    login_page.login("validuser@example.com", "Password123")
    assert "login" not in page.url, "User should be redirected to the dashboard/home page."
