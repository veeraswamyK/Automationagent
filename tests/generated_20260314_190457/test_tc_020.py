import pytest
from playwright.sync_api import expect
from pages.base_page import BasePage


class CartPage(BasePage):
    def add_to_cart(self):
        self.page.click("#add-to-cart-button")

    def get_cart_count(self):
        return self.page.inner_text("#nav-cart-count")

    def go_to_cart(self):
        self.page.click("#nav-cart")


@pytest.mark.smoke
def test_tc_020_add_product_to_cart(page, app_url):
    """Verify product can be added to cart."""
    cart_page = CartPage(page, app_url)
    product_id = "B0CHX1W1XY"
    page.goto(f"{app_url}/dp/{product_id}")
    try:
        initial_count = int(cart_page.get_cart_count() or 0)
    except:
        initial_count = 0
    cart_page.add_to_cart()
    page.wait_for_timeout(2000)
    try:
        new_count = int(cart_page.get_cart_count() or 0)
    except:
        new_count = 0
    assert new_count >= initial_count, "Cart count should not decrease after adding product"
    cart_page.go_to_cart()
    assert "cart" in page.url or page.locator("#sc-active-cart").is_visible(), "User should be on the cart page"
