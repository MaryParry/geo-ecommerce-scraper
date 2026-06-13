import csv
import os
import requests
import re
import openpyxl
from playwright.sync_api import sync_playwright
from pages.allmarket_product_page import product_page

# --- SETTINGS ---
START_ROW = 2  # Starting row in Excel
HEADED = False  # Set to False to run in headless mode
CSV_FILE = "data/product_data.csv"
# ----------------


def slugify(text):
    """Converts text into a URL-friendly slug."""
    text = str(text).lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    text = text.strip("-")
    return text


def download_image(url, folder, filename):
    """Downloads an image and saves it to the specified folder."""
    if not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)
    if not url.startswith("http"):
        if url.startswith("//"):
            url = "https:" + url
        else:
            return False
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        response = requests.get(url, stream=True, timeout=20, headers=headers)
        if response.status_code == 200:
            with open(os.path.join(folder, filename), "wb") as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            return True
    except Exception as e:
        print(f"    [ERROR] Failed to download {url}: {e}")
    return False


def scrape_product_details(page, excel_model, excel_new_price, excel_product_type):
    prod_page = product_page(page)

    # 1. Website Title
    website_title = "Not found"
    try:
        website_title = prod_page.product_title.inner_text().strip()
    except:
        pass

    full_title = f"{website_title} {excel_model}".strip()

    print(f"  > Processing: {full_title}")

    # 2. Description
    description = "Not found"
    try:
        if prod_page.description_tab.is_visible():
            prod_page.description_tab.click()
            page.wait_for_timeout(1000)
        description = prod_page.product_description.inner_text().strip()
        description = (
            description.replace("\r\n", "<br>")
            .replace("\n", "<br>")
            .replace("\r", "<br>")
        )
    except:
        pass

    # 3. Images
    product_image_folder = os.path.join("data", "images", excel_model)
    os.makedirs(product_image_folder, exist_ok=True)

    gallery_imgs = prod_page.gallery_images.all()
    download_count = 0
    image_urls = []
    for img in gallery_imgs:
        try:
            url = (
                img.get_attribute("data-zoom")
                or img.get_attribute("src")
                or img.get_attribute("data-src")
            )
            if not url:
                continue
            if url.startswith("//"):
                url = "https:" + url
            elif url.startswith("/"):
                url = "https://allmarket.ge" + url

            if (
                "cdn.allmarket.ge" in url or "/images/products/" in url
            ) and url not in image_urls:
                if not any(
                    x in url.lower()
                    for x in ["logo", "icon", "star", "wishlist", "cart", "banner"]
                ):
                    image_urls.append(url)
                    download_count += 1
                    filename = f"{download_count}.jpg"
                    download_image(url, product_image_folder, filename)
        except:
            pass

    print(f"  > Downloaded {download_count} images into {product_image_folder}")

    # Save to CSV
    file_exists = os.path.isfile(CSV_FILE)
    with open(CSV_FILE, mode="a", newline="", encoding="utf-8") as f:
        fieldnames = [
            "name",
            "description",
            "price",
            "model",
            "product type",
            "image folder",
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "name": full_title,
                "description": description,
                "price": excel_new_price,
                "model": excel_model,
                "product type": excel_product_type,
                "image folder": product_image_folder,
            }
        )


def find_product_link(page):
    """Tries various selectors to find the product link, preferring the last one in the results grid."""
    grid_selectors = [
        "#bls__product-grid",
        ".product-grid",
        "#search-results",
        ".bls__grid",
    ]
    link_sub_selectors = ["a[itemprop='url']", ".bls__product-name a", "a.bls__img-url"]

    for g_sel in grid_selectors:
        grid = page.locator(g_sel)
        if grid.count() > 0:
            for l_sel in link_sub_selectors:
                links = grid.locator(l_sel)
                if links.count() > 0:
                    return links.first

    for l_sel in link_sub_selectors:
        try:
            all_links = page.locator(l_sel)
            if all_links.count() > 0:
                return all_links.last
        except:
            continue
    return None


def run_batch_scrape():
    print(">>> SCRAPER STARTING...")
    excel_path = "data/test_file.xlsx"
    if not os.path.exists(excel_path):
        print(f"[!] Excel file not found at {excel_path}")
        return

    print(f"Opening Excel file: {excel_path}...")
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    sheet = wb.active

    print(f"Processing rows starting from {START_ROW}...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not HEADED)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        page = context.new_page()

        for current_row_idx in range(START_ROW, sheet.max_row + 1):
            if (
                current_row_idx in sheet.row_dimensions
                and sheet.row_dimensions[current_row_idx].hidden
            ):
                continue

            row = [cell.value for cell in sheet[current_row_idx]]

            # Column mapping (0-indexed):
            # Product Type: B (Index 1)
            # Model: E (Index 4)
            # New Price (B2B): H (Index 7)
            excel_product_type = str(row[2]).strip() if row[2] else "Not found"
            raw_model = str(row[4]).strip() if row[4] else ""
            excel_new_price = row[9]

            if not raw_model or raw_model == "None":
                continue

            excel_model = raw_model.replace(".EU", "").strip()
            print(f"\n[Row {current_row_idx}] Searching for: {excel_model}")

            try:
                search_url = (
                    f"https://allmarket.ge/ka/searchresult?l=ka&keyword={excel_model}"
                )
                page.goto(search_url, wait_until="networkidle", timeout=45000)

                product_link = find_product_link(page)

                if not product_link and "-" in excel_model:
                    short_model = excel_model.split("-")[0]
                    print(f"  [RETRY] Trying '{short_model}'...")
                    search_url = f"https://allmarket.ge/ka/searchresult?l=ka&keyword={short_model}"
                    page.goto(search_url, wait_until="load")
                    page.wait_for_timeout(3000)
                    product_link = find_product_link(page)

                if product_link:
                    href = product_link.get_attribute("href")
                    if href:
                        if not href.startswith("http"):
                            href = "https://allmarket.ge" + href
                        print(f"  > Navigating to: {href}")
                        page.goto(href, wait_until="load")
                        page.wait_for_timeout(2000)
                        scrape_product_details(
                            page,
                            excel_model,
                            excel_new_price,
                            excel_product_type,
                        )
                        print(f"  [SUCCESS] Row {current_row_idx} done.")
                else:
                    print(f"  [SKIP] No result found.")
            except Exception as e:
                print(f"  [ERROR] Row {current_row_idx} failed: {e}")

        browser.close()
    print("\nBatch processing completed.")


if __name__ == "__main__":
    run_batch_scrape()
