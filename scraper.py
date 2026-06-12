
import json
import time
import sys
import os
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

URL = "https://www.gooddog.com/dachshund/denver-co?utm_source=google&utm_medium=cpc&utm_campaign=Dachshund&utm_adgroup=Dachshund_Puppies&utm_term=dachshund%20puppies&utm_content=&gad_source=1&gad_campaignid=6458769516&gbraid=0AAAAADBK4T4QsUCD3kfZsbHURo6Q5ElmR&gclid=Cj0KCQjw2_TQBhCnARIsAF3-Xhz0A0qOD0uRxy9uYy0HpDPlweryb0e8alMoby6O_Bim12kjsXO4_mUaAuyVEALw_wcB#results_type=puppies&gender=female"
OUTPUT_FILE = os.path.join("data_files", "raw_data.json")
MAX_PAGES = 2


def extract_photo_url(card_html: str) -> str | None:
    """Extracts the first image URL from the background-image style attribute."""
    card_soup = BeautifulSoup(card_html, "html.parser")
    first_image_div = card_soup.find("div", class_="SmartImage__image")
    
    if first_image_div and first_image_div.has_attr('style'):
        style_text = first_image_div['style']
        if 'url(' in style_text:
            # Safely pull out the clean HTTP link between the quotes
            return style_text.split('url("')[1].split('")')[0]
    return None


def scrape_detail_page(context, current_card) -> tuple[str, str]:
    """Clicks a card to open a popup detail page, extracts its contents, and closes it."""
    with context.expect_page() as popup_info:
        current_card.click(force=True)

    detail_page = popup_info.value
    detail_page.wait_for_load_state("networkidle")

    detail_html = detail_page.content()
    detail_soup = BeautifulSoup(detail_html, "html.parser")
    raw_page_text = detail_soup.body.get_text(separator=" | ", strip=True)
    source_url = detail_page.url

    detail_page.close()
    time.sleep(1)

    return source_url, raw_page_text


def process_card(current_card, context, global_id: int) -> dict | None:
    """Parses a single search result card, and grabs detail data."""
    card_text = current_card.inner_text()

    # Parse basic text info
    card_lines = [line.strip() for line in card_text.split('\n') if line.strip()]
    puppy_name = card_lines[0] if card_lines else "Unknown"

    # Extract photo URL
    card_html = current_card.inner_html()
    photo_url = extract_photo_url(card_html)

    # Ingest data from the popup
    source_url, raw_content = scrape_detail_page(context, current_card)

    return {
        "id": global_id,
        "puppy_name_extracted": puppy_name,
        "first_photo_url": photo_url,
        "source_page": source_url,
        "raw_content": raw_content
    }


def handle_pagination(page) -> bool:
    """Attempts to click the next page button. Returns True if successful, False otherwise."""
    next_button = page.locator(r"a.DSPageLink:has(use[xlink\:href='#icon-fetch-arrow-right'])")
    
    if next_button.is_visible() and next_button.is_enabled():
        print("Moving to next page of results...")
        next_button.click()
        page.wait_for_load_state("networkidle")
        return True
    return False


def save_data(data: list, file_path: str):
    """Saves the extracted list data into a clean JSON format."""
    # Ensure target directory exists
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    print(f"\nDownloaded {len(data)} puppy profiles! (saved to {file_path})")


def run_scraper(headless: bool = True):
    all_raw_data = []
    global_id = 1 

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        context = browser.new_context()
        page = context.new_page()
        page.goto(URL, wait_until="networkidle")

        for current_page_num in range(1, MAX_PAGES + 1):

            page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)

            cards = page.locator(".PuppySearchResultsCard__container")
            card_count = cards.count()

            for i in range(card_count):
                try:
                    puppy_data = process_card(cards.nth(i), context, global_id)
                    if puppy_data:
                        all_raw_data.append(puppy_data)
                        global_id += 1
                except Exception as e:
                    print(f"Skipped card {i+1} due to an error: {e}")

            # Check if pagination is possible; if not, break the loop
            if not handle_pagination(page):
                break

        browser.close()

    save_data(all_raw_data, OUTPUT_FILE)


if __name__ == "__main__":
    # Allow running this module directly with optional headless arg: python scraper.py false
    headless = True
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        if arg in ("false", "play"):
            headless = False
    run_scraper(headless=headless)
