"""Base scraper with Playwright navigation, retries, diagnostics, and logging."""

import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from bs4 import BeautifulSoup
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Response, TimeoutError as PlaywrightTimeoutError

from config import ACCESS_DENIED_STATUS_CODES, ScraperConfig
from utils.browser import BrowserManager
from utils.cleaner import deduplicate_reviews
from utils.exporter import export_source_json

logger = logging.getLogger(__name__)


@dataclass
class ScrapeResult:
    """Summary of a single source scraping run."""

    source: str
    website: str
    pages_visited: int
    total_reviews: int
    duplicates_removed: int
    reviews: list[dict[str, Any]] = field(default_factory=list)
    output_path: Path | None = None
    stopped_reason: str = "completed"
    errors: list[dict[str, Any]] = field(default_factory=list)


class BaseScraper(ABC):
    """Abstract base scraper orchestrating Playwright rendering and BS4 parsing."""

    source_name: str = ""
    start_url: str = ""
    output_filename: str = ""

    def __init__(
        self,
        config: ScraperConfig,
        profile_dir: Path,
        cookies_file: Path | None = None,
        progress_callback: Callable[[str], None] | None = None,
        access_challenge_handler: Callable[[str, int], bool] | None = None,
    ) -> None:
        self.config = config
        self.profile_dir = profile_dir
        self.cookies_file = cookies_file
        self.progress_callback = progress_callback
        self.access_challenge_handler = access_challenge_handler

    def _emit_progress(self, message: str) -> None:
        if self.progress_callback:
            self.progress_callback(message)

    @abstractmethod
    def parse_reviews(
        self, soup: BeautifulSoup, page_number: int, source_url: str
    ) -> list[dict[str, Any]]:
        """Extract cleaned review dicts from parsed HTML."""

    @abstractmethod
    def discover_next_page(
        self,
        soup: BeautifulSoup,
        current_url: str,
        current_page: int,
        visited_urls: set[str],
    ) -> tuple[int | None, str | None]:
        """Discover the next page number and absolute URL, or (None, None)."""

    def wait_for_content(self, page: Page) -> None:
        """Optional hook for subclasses to wait for review elements to render."""
        return None

    def run(self) -> ScrapeResult:
        """Execute the full multi-page extraction workflow."""
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        self.config.debug_dir.mkdir(parents=True, exist_ok=True)

        logger.info("Starting %s extraction from %s", self.source_name, self.start_url)
        self._emit_progress(f"Starting {self.source_name} extraction...")

        collected_reviews: list[dict[str, Any]] = []
        visited_urls: set[str] = set()
        errors: list[dict[str, Any]] = []
        pages_visited = 0
        stopped_reason = "completed"

        current_page: int | None = 1
        current_url: str | None = self.start_url

        browser_manager = BrowserManager(
            profile_dir=self.profile_dir,
            headless=self.config.headless,
            page_timeout_ms=self.config.page_timeout_ms,
            cookies_file=self.cookies_file,
        )

        try:
            page = browser_manager.new_page()

            while current_url and current_page is not None:
                if pages_visited >= self.config.max_pages:
                    stopped_reason = f"reached_max_pages ({self.config.max_pages})"
                    logger.info(
                        "%s: Reached configured max_pages=%d. Stopping.",
                        self.source_name,
                        self.config.max_pages,
                    )
                    break

                if current_url in visited_urls:
                    stopped_reason = "pagination_loop_prevented"
                    logger.warning(
                        "%s: URL already visited (%s). Stopping to prevent loop.",
                        self.source_name,
                        current_url,
                    )
                    break

                visited_urls.add(current_url)
                logger.info(
                    "%s | Page %d | Navigating to %s",
                    self.source_name,
                    current_page,
                    current_url,
                )
                self._emit_progress(
                    f"[{self.source_name}] Page {current_page}: loading {current_url}"
                )

                response, html, nav_error = self._navigate_with_retry(page, current_url)
                status_code = response.status if response is not None else None
                logger.info(
                    "%s | Page %d | HTTP status: %s",
                    self.source_name,
                    current_page,
                    status_code,
                )

                if status_code in ACCESS_DENIED_STATUS_CODES:
                    logger.warning(
                        "%s | Page %d | Access restricted (HTTP %s) at %s",
                        self.source_name,
                        current_page,
                        status_code,
                        current_url,
                    )
                    self._save_diagnostic(
                        page_number=current_page,
                        url=current_url,
                        status_code=status_code,
                        reason=f"http_{status_code}",
                        html=html,
                    )
                    errors.append(
                        {
                            "page_number": current_page,
                            "url": current_url,
                            "status_code": status_code,
                            "error": f"Access denied / challenge (HTTP {status_code})",
                        }
                    )

                    # Allow user to interact in headful mode if handler provided
                    should_retry = False
                    if not self.config.headless and self.access_challenge_handler:
                        should_retry = self.access_challenge_handler(
                            current_url, status_code
                        )

                    if should_retry:
                        html = page.content()
                        logger.info(
                            "%s | Page %d | Re-reading page after manual interaction.",
                            self.source_name,
                            current_page,
                        )
                    else:
                        stopped_reason = f"access_denied_http_{status_code}"
                        self._emit_progress(
                            f"[{self.source_name}] Stopped at page {current_page}: HTTP {status_code}"
                        )
                        break

                if nav_error is not None and not html:
                    errors.append(
                        {
                            "page_number": current_page,
                            "url": current_url,
                            "status_code": status_code,
                            "error": nav_error,
                        }
                    )
                    self._save_diagnostic(
                        page_number=current_page,
                        url=current_url,
                        status_code=status_code,
                        reason="navigation_error",
                        html="",
                    )
                    stopped_reason = "navigation_error"
                    break

                pages_visited += 1
                soup = BeautifulSoup(html, "html.parser")
                page_reviews = self.parse_reviews(soup, current_page, current_url)

                logger.info(
                    "%s | Page %d | Extracted %d review(s)",
                    self.source_name,
                    current_page,
                    len(page_reviews),
                )
                self._emit_progress(
                    f"[{self.source_name}] Page {current_page}: extracted {len(page_reviews)} review(s)"
                )

                if not page_reviews:
                    logger.warning(
                        "%s | Page %d | 0 reviews found. Saving HTML diagnostic snapshot.",
                        self.source_name,
                        current_page,
                    )
                    self._save_diagnostic(
                        page_number=current_page,
                        url=current_url,
                        status_code=status_code,
                        reason="zero_reviews",
                        html=html,
                    )

                collected_reviews.extend(page_reviews)

                next_page, next_url = self.discover_next_page(
                    soup, current_url, current_page, visited_urls
                )
                if next_url and next_page is not None:
                    logger.info(
                        "%s | Pagination | Discovered next page %d -> %s",
                        self.source_name,
                        next_page,
                        next_url,
                    )
                    current_page = next_page
                    current_url = next_url
                    if (
                        pages_visited < self.config.max_pages
                        and self.config.navigation_delay_sec > 0
                    ):
                        time.sleep(self.config.navigation_delay_sec)
                else:
                    logger.info(
                        "%s | Pagination | No further page discovered after page %d.",
                        self.source_name,
                        current_page,
                    )
                    current_page = None
                    current_url = None
        finally:
            browser_manager.close()

        unique_reviews, duplicates_removed = deduplicate_reviews(collected_reviews)
        logger.info(
            "%s | Completed: %d unique review(s), %d duplicate(s) removed across %d page(s).",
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
            stopped_reason=stopped_reason,
            errors=errors,
        )

    def _navigate_with_retry(
        self, page: Page, url: str
    ) -> tuple[Response | None, str, str | None]:
        """Navigate to URL with retries for transient failures (never retries 401/403/429)."""
        attempts = self.config.max_retries + 1
        last_error: str | None = None

        for attempt in range(1, attempts + 1):
            try:
                response = page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=self.config.page_timeout_ms,
                )
                status = response.status if response is not None else None
                if status in ACCESS_DENIED_STATUS_CODES:
                    html = page.content()
                    return response, html, f"HTTP {status}"

                self.wait_for_content(page)
                html = page.content()
                return response, html, None
            except (PlaywrightTimeoutError, PlaywrightError) as exc:
                last_error = str(exc)
                logger.warning(
                    "%s | Navigation attempt %d/%d failed for %s: %s",
                    self.source_name,
                    attempt,
                    attempts,
                    url,
                    exc,
                )
                if attempt < attempts:
                    time.sleep(1.5)

        return None, "", last_error

    def _save_diagnostic(
        self,
        page_number: int,
        url: str,
        status_code: int | None,
        reason: str,
        html: str,
    ) -> None:
        """Save HTML snapshot and diagnostic metadata under output/debug/."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        slug = self.source_name.lower().replace(" ", "_")
        base_name = f"{slug}_page_{page_number}_{reason}_{timestamp}"

        meta_path = self.config.debug_dir / f"{base_name}.json"
        meta = {
            "source": self.source_name,
            "page_number": page_number,
            "url": url,
            "http_status": status_code,
            "reason": reason,
            "saved_at": datetime.now(timezone.utc).isoformat(),
        }
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        if html:
            html_path = self.config.debug_dir / f"{base_name}.html"
            html_path.write_text(html, encoding="utf-8")
            logger.info("Saved diagnostic HTML snapshot to %s", html_path)
        logger.info("Saved diagnostic metadata to %s", meta_path)
