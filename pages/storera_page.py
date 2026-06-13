from playwright.sync_api import Page
import os
from dotenv import load_dotenv

load_dotenv()


class storera_page:
    def __init__(self, page: Page):
        self.page = page
        self.LOGIN_URL = "https://storera.ge/admin"
        self.ADD_PRODUCT_URL = "https://itteq.storera.ge/admin/?p=products&add_prod"

        # --- Locators ---
        self.PASSWORD_INPUT = page.locator("#password")
        self.SUBMIT_BUTTON = page.locator("button[type='submit']")

        # Product Fields
        self.PRODUCT_NAME_INPUT = page.locator("#mtitle_1")
        self.PRICE_FIELD = page.locator("#price")
        self.OLD_PRICE_FIELD = page.locator("#old_price")
        self.FEATURED_CHECKBOX = page.locator("#featured")

        # Image Upload Locators
        self.IMAGE_TAB_BUTTON = page.locator("button:has-text('სურათი')")
        self.IMAGE_UPLOAD_INPUT = page.locator("input[type='file']")
        # Success indicator is used to detect when an image is fully uploaded
        # In Selenium this was used to count elements.
        self.UPLOAD_SUCCESS_INDICATOR = page.locator(
            ".qq-upload-success"
        )  # Generic example, adjust if known

        self.SAVE_BUTTON = page.locator("button:has-text('შენახვა')")

    def add_product(self, title, description, price, old_price=None, image_paths=None):
        """
        Main method to add a product, converted from Selenium logic.
        """
        # 1. Title
        print(f"Entering title: {title}")
        self.PRODUCT_NAME_INPUT.fill(title)

        # 4. Description (CKEditor)
        if description:
            description_html = str(description).replace("\n", "<br>")
            print("Setting CKEditor content...")
            self.page.evaluate(
                """
                (content) => {
                    if (typeof CKEDITOR !== 'undefined' && CKEDITOR.instances.mtext_1) {
                        CKEDITOR.instances.mtext_1.setData(content);
                    } else {
                        // Fallback for slow loading CKEditor
                        var checkExist = setInterval(function() {
                           if (typeof CKEDITOR !== 'undefined' && CKEDITOR.instances.mtext_1) {
                              CKEDITOR.instances.mtext_1.setData(content);
                              clearInterval(checkExist);
                           }
                        }, 500);
                        setTimeout(function() { clearInterval(checkExist); }, 5000);
                    }
                }
            """,
                description_html,
            )

        # 5. Price
        print(f"Entering price: {price}")
        self.PRICE_FIELD.fill(str(price))

        # 5a. Old Price
        if old_price:
            print(f"Entering old price: {old_price}")
            self.OLD_PRICE_FIELD.fill(str(old_price))

        # 6. Image Upload
        if image_paths:
            print("Switching to image tab...")
            self.IMAGE_TAB_BUTTON.click()

            for image_path in image_paths:
                if os.path.exists(image_path):
                    print(f"Uploading image: {os.path.basename(image_path)}")
                    try:
                        # In Playwright, set_input_files handles the file selection
                        self.IMAGE_UPLOAD_INPUT.set_input_files(image_path)

                        # Optional: Wait for upload to complete if the site uses AJAX
                        # self.page.wait_for_timeout(2000)
                    except Exception as e:
                        print(f"Warning: Image upload failed for {image_path}: {e}")

        # 7. Save
        self.page.wait_for_timeout(1000)  # Final stabilization wait
        print("Clicking save...")

        # Use SAVE_BUTTON if visible, otherwise SUBMIT_BUTTON
        if self.SAVE_BUTTON.is_visible():
            self.SAVE_BUTTON.click()
        else:
            self.SUBMIT_BUTTON.click()

        # Wait for the URL to change back to confirm success
        try:
            self.page.wait_for_url(lambda url: "add_prod" not in url, timeout=10000)
            print("Product saved successfully.")
        except:
            print("Warning: Save confirmation timeout, but continuing...")

    def get_current_title(self):
        return self.PRODUCT_NAME_INPUT.input_value()

    def change_title(self, title, model_name):
        if not model_name:
            print("No model name provided, skipping title change.")
            return False

        model_name_str = str(model_name).strip()
        title_strip = title.strip()

        # Check if the title already ends with the model name to avoid duplicates
        if not title_strip.endswith(model_name_str):
            new_title = f"{title_strip} {model_name_str}"
            print(f"Updating title to: {new_title}")
            self.PRODUCT_NAME_INPUT.fill(new_title)
            return True
        else:
            print(
                f"Model name '{model_name_str}' already at the end of title: '{title}'"
            )
            return False

    def upload_image(self, image_path):
        """Individual image upload method if needed."""
        if not self.IMAGE_TAB_BUTTON.is_visible():
            # Try to switch to image tab if not already there
            try:
                self.IMAGE_TAB_BUTTON.click()
            except:
                pass

        if os.path.exists(image_path):
            self.IMAGE_UPLOAD_INPUT.set_input_files(image_path)

    def login(self, password=None):
        """
        Logs into the storera admin panel using the provided password
        or the STORERA_PASSWORD environment variable.
        """
        if not password:
            password = os.getenv("STORERA_PASSWORD")

        if not password:
            print("Error: No password provided for login and STORERA_PASSWORD not set.")
            return False

        print(f"Navigating to {self.LOGIN_URL}...")
        self.page.goto(self.LOGIN_URL)

        print("Entering password and submitting...")
        self.PASSWORD_INPUT.fill(password)
        self.SUBMIT_BUTTON.click()

        # Wait for navigation to complete
        self.page.wait_for_load_state("networkidle")

        # Check if we are still on the login page (simple check)
        # Using a small timeout to check if the password input is still there
        try:
            if self.PASSWORD_INPUT.is_visible(timeout=5000):
                print("Login failed: Password input still visible.")
                return False
        except:
            pass
        
        print("Login successful.")
        return True
