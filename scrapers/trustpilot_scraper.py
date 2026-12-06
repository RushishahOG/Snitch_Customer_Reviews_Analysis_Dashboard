"""Trustpilot scraper implementation for SNITCH."""

import logging
import re
from pathlib import Path
from typing import Any, Callable

from bs4 import BeautifulSoup
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from config import (
    TRUSTPILOT_COOKIES_FILE,
    TRUSTPILOT_HTML_DIR,
    TRUSTPILOT_PAGINATION_SELECTOR,
    TRUSTPILOT_PROFILE_DIR,
    TRUSTPILOT_REVIEW_SELECTOR,
    TRUSTPILOT_URL,
    ScraperConfig,
)
from scrapers.base_scraper import BaseScraper, ScrapeResult
from utils.cleaner import clean_review_text, deduplicate_reviews
from utils.exporter import export_source_json
from utils.pagination import discover_trustpilot_next_page

logger = logging.getLogger(__name__)

_PAGE_NUM_IN_FILENAME_RE = re.compile(r"(\d+)")


class TrustpilotScraper(BaseScraper):
    """Extracts SNITCH customer reviews from Trustpilot."""

    source_name = "Trustpilot"
    start_url = TRUSTPILOT_URL
    output_filename = "trustpilot_reviews.json"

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
            profile_dir=profile_dir or TRUSTPILOT_PROFILE_DIR,
            cookies_file=(
                cookies_file if cookies_file is not None else config.cookies_file
            )
            or TRUSTPILOT_COOKIES_FILE,
            progress_callback=progress_callback,
            access_challenge_handler=access_challenge_handler,
        )

    def wait_for_content(self, page: Page) -> None:
        """Wait briefly for Trustpilot review elements to render."""
        try:
            page.wait_for_selector(TRUSTPILOT_REVIEW_SELECTOR, timeout=5000)
        except PlaywrightTimeoutError:
            logger.debug(
                "Trustpilot review selector did not appear within 5s; continuing with rendered HTML."
            )

    def parse_reviews(
        self, soup: BeautifulSoup, page_number: int, source_url: str
    ) -> list[dict[str, Any]]:
        """Extract review texts using Trustpilot's review typography selector."""
        reviews: list[dict[str, Any]] = []
        elements = soup.select(TRUSTPILOT_REVIEW_SELECTOR)

        for element in elements:
            raw_text = element.get_text(separator="\n")
            cleaned = clean_review_text(raw_text)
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
        """Discover the next Trustpilot page via aria-label pagination links."""
        return discover_trustpilot_next_page(
            soup=soup,
            current_url=current_url,
            current_page=current_page,
            visited_urls=visited_urls,
            selector=TRUSTPILOT_PAGINATION_SELECTOR,
        )

    def run_from_local_html(self, html_dir: Path | None = None) -> ScrapeResult:
        """Extract Trustpilot reviews from locally saved HTML files."""
        target_dir = html_dir or TRUSTPILOT_HTML_DIR
        self.config.output_dir.mkdir(parents=True, exist_ok=True)

        if not target_dir.exists():
            msg = f"Trustpilot HTML directory not found: {target_dir}"
            logger.error(msg)
            self._emit_progress(f"[Trustpilot] Error: {msg}")
            return ScrapeResult(
                source=self.source_name,
                website=self.start_url,
                pages_visited=0,
                total_reviews=0,
                duplicates_removed=0,
                stopped_reason="html_dir_not_found",
                errors=[{"error": msg}],
            )

        def _sort_key(path: Path) -> tuple[int, str]:
            match = _PAGE_NUM_IN_FILENAME_RE.search(path.stem)
            return (int(match.group(1)) if match else 10**9, path.name.lower())

        html_files = sorted(target_dir.glob("*.html"), key=_sort_key)
        if not html_files:
            msg = f"No .html files found in {target_dir}"
            logger.warning(msg)
            self._emit_progress(f"[Trustpilot] {msg}")
            return ScrapeResult(
                source=self.source_name,
                website=self.start_url,
                pages_visited=0,
                total_reviews=0,
                duplicates_removed=0,
                stopped_reason="no_html_files_found",
                errors=[{"error": msg}],
            )

        logger.info(
            "Starting %s local HTML extraction from %s (%d file(s))",
            self.source_name,
            target_dir,
            len(html_files),
        )
        self._emit_progress(
            f"Starting {self.source_name} extraction from {len(html_files)} local HTML file(s)..."
        )

        collected_reviews: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        pages_visited = 0

        for idx, html_path in enumerate(html_files, start=1):
            match = _PAGE_NUM_IN_FILENAME_RE.search(html_path.stem)
            page_number = int(match.group(1)) if match else idx
            source_url = (
                self.start_url
                if page_number == 1
                else f"{self.start_url}?page={page_number}"
            )

            try:
                html = html_path.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                logger.error("Failed to read %s: %s", html_path, exc)
                errors.append({"file": str(html_path), "error": str(exc)})
                continue

            pages_visited += 1
            soup = BeautifulSoup(html, "html.parser")
            page_reviews = self.parse_reviews(soup, page_number, source_url)

            logger.info(
                "%s | Page %d (%s) | Extracted %d review(s)",
                self.source_name,
                page_number,
                html_path.name,
                len(page_reviews),
            )
            self._emit_progress(
                f"[{self.source_name}] Page {page_number} ({html_path.name}): "
                f"extracted {len(page_reviews)} review(s)"
            )
            collected_reviews.extend(page_reviews)

        unique_reviews, duplicates_removed = deduplicate_reviews(collected_reviews)
        logger.info(
            "%s | Local HTML completed: %d unique review(s), %d duplicate(s) removed across %d page(s).",
            self.source_name,
            len(unique_reviews),
            duplicates_removed,
            pages_visited,
        )

        output_path = self.config.output_dir / self.output_filename
        export_source_json(
            output_path=output_path,
            source=self.source_name,
            website=self.start_url,
            pages_visited=pages_visited,
            reviews=unique_reviews,
        )

        return ScrapeResult(
            source=self.source_name,
            website=self.start_url,
            pages_visited=pages_visited,
            total_reviews=len(unique_reviews),
            duplicates_removed=duplicates_removed,
            reviews=unique_reviews,
            output_path=output_path,
            stopped_reason="completed",
            errors=errors,
        )
