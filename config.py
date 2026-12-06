"""Central configuration for SNITCH Review Scraper & Customer Intelligence System."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

# Scraper directories & settings
CONFIG_DIR = BASE_DIR / "config"
BROWSER_DATA_DIR = BASE_DIR / "browser_data"
DEFAULT_OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

TRUSTPILOT_URL = "https://www.trustpilot.com/review/www.snitch.co.in"
MOUTHSHUT_URL = "https://www.mouthshut.com/product-reviews/snitch-reviews-926133110"

TRUSTPILOT_REVIEW_SELECTOR = 'p[data-service-review-text-typography="true"]'
TRUSTPILOT_PAGINATION_SELECTOR = 'a[aria-label^="Go to page "]'
MOUTHSHUT_REVIEW_CONTAINER_SELECTOR = "div.more.reviewdata"

TRUSTPILOT_PROFILE_DIR = BROWSER_DATA_DIR / "trustpilot_profile"
MOUTHSHUT_PROFILE_DIR = BROWSER_DATA_DIR / "mouthshut_profile"
TRUSTPILOT_COOKIES_FILE = CONFIG_DIR / "trustpilot_cookies.json"
TRUSTPILOT_HTML_DIR = BASE_DIR / "html_pages" / "Trust Pilot Pages"

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
}

ACCESS_DENIED_STATUS_CODES: frozenset[int] = frozenset({401, 403, 429})

# Intelligence & Strategy Dashboard directories & settings
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
EXPORTS_DIR = DATA_DIR / "exports"
REPORTS_DIR = BASE_DIR / "reports"

RAW_REVIEWS_XLS = RAW_DATA_DIR / "snitch_combined_reviews.xls"
RAW_REVIEWS_XLSX = RAW_DATA_DIR / "snitch_combined_reviews.xlsx"
CASE_STUDY_PDF = RAW_DATA_DIR / "6b1008bbc2cde_ps_snitch_fast_delivery_261203_082934.PDF"

RANDOM_SEED = int(os.getenv("SNITCH_RANDOM_SEED", "42"))

CASE_STUDY_CONSTRAINTS = {
    "company": "SNITCH",
    "hq_city": "Bengaluru",
    "target_audience": "Gen Z and young millennials",
    "product_initiative": "Snitch Now (60-minute fast apparel delivery)",
    "current_direct_share_pct": 15,
    "target_direct_share_pct": 40,
    "timeline_months": 12,
    "budget_inr_crore": 30,
    "max_cities": 3,
    "delivery_promise_minutes": 60,
    "quick_commerce_partners": ["Blinkit", "Zepto", "Swiggy Instamart"],
    "guardrail": "Total fast-delivery orders must not decline; no deep-discount war; quick-commerce platforms remain partners.",
}


@dataclass
class ScraperConfig:
    """Runtime configuration for browser and scraper execution."""

    headless: bool = False
    max_pages: int = 10
    page_timeout_ms: int = 30000
    navigation_delay_sec: float = 2.0
    max_retries: int = 2
    output_dir: Path = field(default_factory=lambda: DEFAULT_OUTPUT_DIR)
    log_file: Path = field(default_factory=lambda: LOGS_DIR / "scraper.log")
    cookies_file: Path | None = field(default_factory=lambda: TRUSTPILOT_COOKIES_FILE)

    @property
    def debug_dir(self) -> Path:
        return self.output_dir / "debug"


def ensure_directories(output_dir: Path | None = None) -> None:
    """Create required application directories if they do not exist."""
    target_output = output_dir or DEFAULT_OUTPUT_DIR
    for directory in (
        CONFIG_DIR,
        BROWSER_DATA_DIR,
        TRUSTPILOT_PROFILE_DIR,
        MOUTHSHUT_PROFILE_DIR,
        target_output,
        target_output / "debug",
        LOGS_DIR,
        DATA_DIR,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        EXPORTS_DIR,
        REPORTS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
