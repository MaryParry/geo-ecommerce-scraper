from playwright.sync_api import Page


class product_page:
    def __init__(self, page: Page):
        self.page = page

        # Search elements
        self.search_input = page.locator("input[name='keyword']").first
        self.search_button = page.locator(".search__button").first
        # The first product link in search results - targeting the title link which is more reliable
        self.first_search_result = page.locator(
            ".bls__product-name a, .bls__product-img a"
        ).first

        # Target the main product info section specifically
        self.main_info_container = page.locator(".bls__product-details-infor")
        self.product_title = self.main_info_container.locator(".bls__product-title")

        # Tabs and Description
        self.description_tab = page.locator(
            "a:has-text('აღწერა'), a:has-text('Description')"
        ).first
        self.product_description = page.locator(
            ".tab-panel, #product-description"
        ).first

        # Breadcrumbs for product type
        self.product_type = page.locator(".bls__breadcrumb-link")

        # Main images gallery - specifically the main one, not related products
        self.media_gallery = page.locator(
            "media-gallery, .bls__product-main-image, .product__media-list"
        )
        self.gallery_images = self.media_gallery.locator("img")
