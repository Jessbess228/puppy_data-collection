"""Playwright scraper for GoodDog puppy search results."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from threading import Event

from bs4 import BeautifulSoup
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Error as PlaywrightError,
    Locator,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from puppy_data.config import MAX_PUPPIES, RAW_JSON_PATH, SCRAPE_URL

logger = logging.getLogger(__name__)


def run_scraper(headless: bool = True, stop_event: Event | None = None) -> None:
    all_raw_data: list[dict] = []
    stop = stop_event or Event()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            try:
                _collect_puppies(browser, stop, all_raw_data)
            finally:
                _safe_close_browser(browser)
    finally:
        # Save whatever we got, even if Playwright raises on interrupt.
        if all_raw_data:
            save_data(all_raw_data)
        elif stop.is_set():
            logger.info("Shutdown before any profiles were scraped; nothing to save.")


def _collect_puppies(browser: Browser, stop: Event, results: list[dict]) -> None:
    """Navigate listing pages and append puppy profiles until limit, stop, or no more pages."""
    global_id = 1
    context = browser.new_context()
    page = context.new_page()
    page.goto(SCRAPE_URL, wait_until="networkidle")

    while True:
        if stop.is_set():
            logger.info("Shutdown requested; stopping scrape loop.")
            return

        page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)

        cards = page.locator(".PuppySearchResultsCard__container")
        card_count = cards.count()

        for i in range(card_count):
            if stop.is_set():
                logger.info("Shutdown requested; stopping card loop.")
                return

            puppy_data = _scrape_card(cards, i, context, global_id)
            if not puppy_data:
                continue

            results.append(puppy_data)
            count = len(results)
            label = "puppy" if count == 1 else "puppies"
            logger.info("Found %s %s", count, label)
            global_id += 1
            if len(results) >= MAX_PUPPIES:
                logger.info("Reached limit of %s puppies.", MAX_PUPPIES)
                return

        if stop.is_set() or not handle_pagination(page):
            return


def _scrape_card(
    cards: Locator,
    index: int,
    context: BrowserContext,
    global_id: int,
) -> dict | None:
    """Scrape one listing card; skip on timeout/parse errors, let fatal errors raise."""
    try:
        return process_card(cards.nth(index), context, global_id)
    except PlaywrightTimeoutError as e:
        logger.warning("Skipped card %s due to a browser timeout: %s", index + 1, e)
        return None
    except (AttributeError, IndexError, KeyError, ValueError) as e:
        logger.warning("Skipped card %s due to a parse error: %s", index + 1, e)
        return None


def process_card(
    current_card: Locator,
    context: BrowserContext,
    global_id: int,
) -> dict | None:
    """Parses a single search result card and grabs detail data."""
    card_text = current_card.inner_text()

    card_lines = [line.strip() for line in card_text.split("\n") if line.strip()]
    puppy_name = card_lines[0] if card_lines else "Unknown"

    card_html = current_card.inner_html()
    photo_url = extract_photo_url(card_html)

    source_url, raw_content = scrape_detail_page(context, current_card)

    return {
        "id": global_id,
        "puppy_name_extracted": puppy_name,
        "first_photo_url": photo_url,
        "source_page": source_url,
        "raw_content": raw_content,
    }


def extract_photo_url(card_html: str) -> str | None:
    """Extracts the first image URL from the background-image style attribute."""
    card_soup = BeautifulSoup(card_html, "html.parser")
    first_image_div = card_soup.find("div", class_="SmartImage__image")

    if first_image_div and first_image_div.has_attr("style"):
        style_text = first_image_div["style"]
        if "url(" in style_text:
            return style_text.split('url("')[1].split('")')[0]
    return None


def scrape_detail_page(context: BrowserContext, current_card: Locator) -> tuple[str, str]:
    """Clicks a card to open a popup detail page, extracts contents, and closes it."""
    with context.expect_page() as popup_info:
        current_card.click(force=True)

    detail_page = popup_info.value
    detail_page.wait_for_load_state("networkidle")

    detail_html = detail_page.content()
    detail_soup = BeautifulSoup(detail_html, "html.parser")
    body = detail_soup.body
    raw_page_text = body.get_text(separator=" | ", strip=True) if body else ""
    source_url = detail_page.url

    detail_page.close()
    time.sleep(1)

    return source_url, raw_page_text


def handle_pagination(page: Page) -> bool:
    """Attempts to click the next page button. Returns True if successful."""
    next_button = page.locator(
        r"a.DSPageLink:has(use[xlink\:href='#icon-fetch-arrow-right'])"
    )

    if next_button.is_visible() and next_button.is_enabled():
        logger.info("Moving to next page of results...")
        next_button.click()
        page.wait_for_load_state("networkidle")
        return True
    return False


def _safe_close_browser(browser: Browser) -> None:
    try:
        browser.close()
    except PlaywrightError:
        pass


def save_data(data: list[dict], file_path: str | Path | None = None) -> None:
    """Saves the extracted list data into JSON."""
    out = RAW_JSON_PATH if file_path is None else Path(file_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    logger.info("Downloaded %s puppy profiles (saved to %s)", len(data), out)
