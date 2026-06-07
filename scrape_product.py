import csv
import os
import requests
import re
import time
import sys
from playwright.sync_api import sync_playwright
from pages.allmarket_product_page import product_page

def slugify(text):
    """Converts text into a URL-friendly slug."""
    text = text.lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    text = text.strip('-')
    return text

def download_image(url, folder, filename):
    """Downloads an image and saves it to the specified folder."""
    if not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)
    if not url.startswith('http'):
        if url.startswith('//'):
            url = 'https:' + url
        else:
            print(f"  [SKIPPED] Invalid URL format: {url}")
            return False
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
        response = requests.get(url, stream=True, timeout=15, headers=headers)
        if response.status_code == 200:
            with open(os.path.join(folder, filename), 'wb') as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            return True
        else:
            print(f"  [ERROR] HTTP {response.status_code} for {url}")
    except Exception as e:
        print(f"  [ERROR] Failed to download {url}: {e}")
    return False

def scrape(product_url):
    print("\n" + "="*50)
    print(f"STARTING SCRAPER FOR: {product_url}")
    print("="*50)
    
    with sync_playwright() as p:
        print("[1/6] Launching browser...")
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        
        print(f"[2/6] Navigating to page (waiting for network to be idle)...")
        try:
            page.goto(product_url, wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(3000) # Give dynamic scripts a bit more time
        except Exception as e:
            print(f"  [FATAL ERROR] Navigation failed: {e}")
            browser.close()
            return

        prod_page = product_page(page)
        
        print("[3/6] Extracting basic product info...")
        # Name
        try:
            name = prod_page.product_title.inner_text().strip()
            name_slug = slugify(name)
            print(f"  > Name: {name}")
        except:
            print("  [ERROR] Could not find product title.")
            name = "Unknown Product"
            name_slug = f"unknown-{int(time.time())}"
        
        # Price
        try:
            price = prod_page.product_price.inner_text().strip()
            price = " ".join(price.split())
            print(f"  > Price: {price}")
        except Exception as e:
            print(f"  [WARNING] Price extraction failed: {e}")
            price = "Not found"
            
        # Description
        print("  > Attempting to open description tab...")
        try:
            if prod_page.description_tab.is_visible():
                prod_page.description_tab.click()
                page.wait_for_timeout(1000)
            description = prod_page.product_description.inner_text().strip()
            # Replace newlines with <br> to prevent Excel from creating new rows
            description = description.replace('\r\n', '<br>').replace('\n', '<br>').replace('\r', '<br>')
            print(f"  > Description: Found and reformatted ({len(description)} characters)")
        except:
            print("  [WARNING] Description not found.")
            description = "Not found"
            
        # Product type
        try:
            product_types = prod_page.product_type.all_inner_texts()
            product_type = product_types[-1].strip() if product_types else "Not found"
            print(f"  > Category: {product_type}")
        except:
            product_type = "Not found"
        
        print("[4/6] Processing images...")
        image_urls = []
        product_image_folder = os.path.join("data/images", name_slug)
        
        if not os.path.exists(product_image_folder):
            os.makedirs(product_image_folder, exist_ok=True)
        print(f"  > Target Folder: {product_image_folder}")

        gallery_imgs = prod_page.gallery_images.all()
        print(f"  > Found {len(gallery_imgs)} candidate image elements in gallery.")
        
        download_count = 0
        for i, img in enumerate(gallery_imgs):
            try:
                # Prioritize data-zoom
                url = img.get_attribute("data-zoom") or img.get_attribute("src") or img.get_attribute("data-src")
                if not url:
                    continue
                    
                if url.startswith('//'):
                    url = 'https:' + url
                elif url.startswith('/'):
                    url = 'https://allmarket.ge' + url

                # Filtering logic
                if url in image_urls:
                    continue
                
                is_product_source = ("cdn.allmarket.ge" in url or "/images/products/" in url)
                is_ui_element = any(x in url.lower() for x in ["logo", "icon", "star", "wishlist", "cart", "banner"])
                
                if is_product_source and not is_ui_element:
                    image_urls.append(url)
                    download_count += 1
                    filename = f"{download_count}.jpg"
                    print(f"    [DOWNLOADING] Image {download_count}: {url}")
                    if download_image(url, product_image_folder, filename):
                        pass
                else:
                    # Logging why it was skipped if you want to be very verbose
                    pass
            except Exception as e:
                print(f"    [ERROR] Processing image element {i}: {e}")

        print(f"[5/6] Saving data to CSV...")
        csv_file = "data/product_data.csv"
        file_exists = os.path.isfile(csv_file)
        
        try:
            with open(csv_file, mode='a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=["name", "description", "price", "product type", "image folder"])
                if not file_exists:
                    writer.writeheader()
                writer.writerow({
                    "name": name,
                    "description": description,
                    "price": price,
                    "product type": product_type,
                    "image folder": product_image_folder
                })
            print(f"  > CSV updated successfully.")
        except Exception as e:
            print(f"  [ERROR] Could not write to CSV: {e}")
            
        print("[6/6] Cleaning up...")
        browser.close()
        print("\n" + "="*50)
        print("SCRAPING COMPLETED SUCCESSFULLY")
        print(f"Images saved to: {product_image_folder}")
        print("="*50 + "\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\n[!] ERROR: No URL provided.")
        print("Usage: scrape <product_url>")
        sys.exit(1)
    
    url = sys.argv[1]
    scrape(url)
