from pages.storera_page import storera_page
from playwright.sync_api import sync_playwright

# SETTINGS 
HEADED = True
START_ROW = 0

def upload_products():
    with sync playwright as p:
        browser = p.chromium.launch(headless=not HEADED)
        page = browser.new_page()
        storera = storera_page(page)

        # Login
        page.goto(storera.LOGIN_URL)
        storera.PASSWORD_INPUT.fill("your_password_here")  # Replace with actual password
        storera.SUBMIT_BUTTON.click()
        page.wait_for_load_state("networkidle")

        # Add Product
        page.goto(storera.ADD_PRODUCT_URL)
        page.wait_for_load_state("networkidle")

        # Example product details (replace with actual data)
        title = "Sample Product"
        description = "This is a sample product description."
        price = "19.99"
        old_price = "29.99"

        storera.add_product(title, description, price, old_price, image_paths)

        # Close browser
        browser.close()


