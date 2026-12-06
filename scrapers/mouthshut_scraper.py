"""MouthShut scraper implementation for SNITCH."""

import logging
from pathlib import Path
from typing import Any, Callable

from bs4 import BeautifulSoup
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from config import (
    MOUTHSHUT_PROFILE_DIR,
    MOUTHSHUT_REVIEW_CONTAINER_SELECTOR,
    MOUTHSHUT_URL,
    ScraperConfig,
)
from scrapers.base_scraper import BaseScraper
from utils.cleaner import clean_review_text
from utils.pagination import discover_mouthshut_next_page

logger = logging.getLogger(__name__)


class MouthShutScraper(BaseScraper):
    """Extracts SNITCH customer reviews from MouthShut."""

    source_name = "MouthShut"
    start_url = MOUTHSHUT_URL
    output_filename = "mouthshut_reviews.json"

    def __init__(
        self,
        config: ScraperConfig,
        profile_dir: Path | None = None,
        cookies_file: Path | None = None,
        progress_callback: Callable[[str], None] | None = None,
        access_challenge_handler: Callable[[str, int], bool] | None = None,
    ) -> None:
        super().__init__(
            config=config,
            profile_dir=profile_dir or MOUTHSHUT_PROFILE_DIR,
            cookies_file=cookies_file,
            progress_callback=progress_callback,
            access_challenge_handler=access_challenge_handler,
        )

    def wait_for_content(self, page: Page) -> None:
        """Wait briefly for MouthShut review containers to render."""
        try:
            page.wait_for_selector(MOUTHSHUT_REVIEW_CONTAINER_SELECTOR, timeout=5000)
        except PlaywrightTimeoutError:
            logger.debug(
                "MouthShut review container selector did not appear within 5s; continuing with rendered HTML."
            )

    def parse_reviews(
        self, soup: BeautifulSoup, page_number: int, source_url: str
    ) -> list[dict[str, Any]]:
        """Extract review containers and combine nested <p> tags into one review."""
        reviews: list[dict[str, Any]] = []
        containers = soup.select(MOUTHSHUT_REVIEW_CONTAINER_SELECTOR)

        for container in containers:
            paragraphs = container.find_all("p")
            if not paragraphs:
                continue

            combined_parts = [p.get_text(separator=" ") for p in paragraphs]
            cleaned = clean_review_text("\n".join(combined_parts))
            if not cleaned:
                continue

            reviews.append(
                {
                    "review_text": cleaned,
                    "page_number": page_number,
                    "source_url": source_url,
                }
            )

        return reviews

    def discover_next_page(
        self,
        soup: BeautifulSoup,
        current_url: str,
        current_page: int,
        visited_urls: set[str],
    ) -> tuple[int | None, str | None]:
        """Discover the next MouthShut page from rendered pagination controls."""
        return discover_mouthshut_next_page(
            soup=soup,
            current_url=current_url,
            current_page=current_page,
            visited_urls=visited_urls,
        )
