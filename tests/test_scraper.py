"""Unit and integration tests using HTML fixtures and a local test HTTP server."""

import csv
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from config import ScraperConfig
from scrapers.mouthshut_scraper import MouthShutScraper
from scrapers.trustpilot_scraper import TrustpilotScraper
from utils.browser import BrowserManager, load_and_validate_cookies
from utils.cleaner import clean_review_text, deduplicate_reviews
from utils.exporter import export_combined_dataset, export_source_json
from utils.pagination import (
    discover_mouthshut_next_page,
    discover_trustpilot_next_page,
)

# ---------------------------------------------------------------------------
# HTML Fixtures
# ---------------------------------------------------------------------------

TRUSTPILOT_PAGE_1_HTML = """
<!DOCTYPE html>
<html>
<head><title>SNITCH Reviews - Page 1</title></head>
<body>
  <article>
    <p data-service-review-text-typography="true" class="CDS_Typography_appearance-default__1d30bc">
      Great   fabric quality and   fast delivery! 👍
    </p>
  </article>
  <article>
    <p data-service-review-text-typography="true" class="CDS_Typography_appearance-default__1d30bc">
      Loved the oversized shirts.
    </p>
  </article>
  <article>
    <p data-service-review-text-typography="true" class="CDS_Typography_appearance-default__1d30bc">
      Loved the oversized shirts.
    </p>
  </article>
  <article>
    <p data-service-review-text-typography="true">   </p>
  </article>
  <nav aria-label="Pagination">
    <a aria-label="Go to page 1" href="/review/www.snitch.co.in?page=1"><span>1</span></a>
    <a class="CDS_Pagination_numberButton__356e78" aria-label="Go to page 2" href="/review/www.snitch.co.in?page=2"><span>2</span></a>
    <a class="CDS_Pagination_numberButton__356e78" aria-label="Go to page 3" href="/review/www.snitch.co.in?page=3"><span>3</span></a>
  </nav>
</body>
</html>
"""

TRUSTPILOT_PAGE_2_HTML = """
<!DOCTYPE html>
<html>
<head><title>SNITCH Reviews - Page 2</title></head>
<body>
  <article>
    <p data-service-review-text-typography="true">
      Sizing was accurate, stitching is neat.
    </p>
  </article>
  <nav aria-label="Pagination">
    <a aria-label="Go to page 1" href="/review/www.snitch.co.in?page=1"><span>1</span></a>
    <a aria-label="Go to page 2" href="/review/www.snitch.co.in?page=2"><span>2</span></a>
  </nav>
</body>
</html>
"""

MOUTHSHUT_PAGE_1_HTML = """
<!DOCTYPE html>
<html>
<head><title>SNITCH MouthShut Reviews - Page 1</title></head>
<body>
  <div class="more reviewdata">
    <p>Ordered two cargos from SNITCH.</p>
    <p>Both fit well and arrived in 3 days!</p>
  </div>
  <div class="more reviewdata">
    <p>Return pickup took a bit longer,   but refund was processed.</p>
  </div>
  <div class="more reviewdata">
    <p>   </p>
  </div>
  <ul class="pagination">
    <li><a href="/product-reviews/snitch-reviews-926133110-page-1">1</a></li>
    <li><a href="/product-reviews/snitch-reviews-926133110-page-2">2</a></li>
    <li><a href="/product-reviews/snitch-reviews-926133110-page-2" rel="next">Next</a></li>
  </ul>
</body>
</html>
"""

MOUTHSHUT_PAGE_2_HTML = """
<!DOCTYPE html>
<html>
<head><title>SNITCH MouthShut Reviews - Page 2</title></head>
<body>
  <div class="more reviewdata">
    <p>Good collection for casual wear.</p>
  </div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Cleaner & Deduplication Tests
# ---------------------------------------------------------------------------


def test_clean_review_text_preserves_unicode_and_punctuation():
    raw = "  Amazing   fit!! \r\n\r\n  Worth ₹1,499 — 10/10 😍  \n  "
    cleaned = clean_review_text(raw)
    assert cleaned == "Amazing fit!!\nWorth ₹1,499 — 10/10 😍"


def test_deduplicate_reviews_preserves_order():
    items = [
        {"review_text": "First", "page_number": 1},
        {"review_text": "Second", "page_number": 1},
        {"review_text": "First", "page_number": 2},
        {"review_text": "", "page_number": 2},
        {"review_text": "Third", "page_number": 2},
    ]
    unique, dup_count = deduplicate_reviews(items)
    assert [r["review_text"] for r in unique] == ["First", "Second", "Third"]
    assert dup_count == 1


# ---------------------------------------------------------------------------
# Parser & Pagination Fixture Tests
# ---------------------------------------------------------------------------


def test_trustpilot_parser_and_pagination(tmp_path: Path):
    cfg = ScraperConfig(output_dir=tmp_path)
    scraper = TrustpilotScraper(config=cfg, profile_dir=tmp_path / "profile")

    soup1 = BeautifulSoup(TRUSTPILOT_PAGE_1_HTML, "html.parser")
    reviews1 = scraper.parse_reviews(
        soup1, 1, "https://www.trustpilot.com/review/www.snitch.co.in"
    )
    assert len(reviews1) == 3  # 4th is whitespace-only and skipped
    assert reviews1[0]["review_text"] == "Great fabric quality and fast delivery! 👍"

    visited = {"https://www.trustpilot.com/review/www.snitch.co.in"}
    next_page, next_url = discover_trustpilot_next_page(
        soup1, "https://www.trustpilot.com/review/www.snitch.co.in", 1, visited
    )
    assert next_page == 2
    assert next_url == "https://www.trustpilot.com/review/www.snitch.co.in?page=2"

    # Loop prevention: if page 2 is already visited, skip to page 3
    visited.add(next_url)
    next_page2, next_url2 = discover_trustpilot_next_page(
        soup1, "https://www.trustpilot.com/review/www.snitch.co.in", 1, visited
    )
    assert next_page2 == 3
    assert next_url2 == "https://www.trustpilot.com/review/www.snitch.co.in?page=3"


def test_mouthshut_parser_combines_paragraphs_and_discovers_pagination(tmp_path: Path):
    cfg = ScraperConfig(output_dir=tmp_path)
    scraper = MouthShutScraper(config=cfg, profile_dir=tmp_path / "profile")

    soup = BeautifulSoup(MOUTHSHUT_PAGE_1_HTML, "html.parser")
    reviews = scraper.parse_reviews(
        soup, 1, "https://www.mouthshut.com/product-reviews/snitch-reviews-926133110"
    )
    assert len(reviews) == 2
    assert (
        reviews[0]["review_text"]
        == "Ordered two cargos from SNITCH.\nBoth fit well and arrived in 3 days!"
    )
    assert (
        reviews[1]["review_text"]
        == "Return pickup took a bit longer, but refund was processed."
    )

    visited = {"https://www.mouthshut.com/product-reviews/snitch-reviews-926133110"}
    next_page, next_url = discover_mouthshut_next_page(
        soup,
        "https://www.mouthshut.com/product-reviews/snitch-reviews-926133110",
        1,
        visited,
    )
    assert next_page == 2
    assert (
        next_url
        == "https://www.mouthshut.com/product-reviews/snitch-reviews-926133110-page-2"
    )


# ---------------------------------------------------------------------------
# Cookie Validation & Export Tests
# ---------------------------------------------------------------------------


def test_cookie_loading_and_validation(tmp_path: Path):
    missing = tmp_path / "nonexistent.json"
    assert load_and_validate_cookies(missing) == []

    valid_file = tmp_path / "cookies.json"
    valid_file.write_text(
        json.dumps(
            [
                {
                    "name": "session_id",
                    "value": "abc123",
                    "domain": ".trustpilot.com",
                    "path": "/",
                    "secure": True,
                    "sameSite": "lax",
                }
            ]
        ),
        encoding="utf-8",
    )
    loaded = load_and_validate_cookies(valid_file)
    assert len(loaded) == 1
    assert loaded[0]["name"] == "session_id"
    assert loaded[0]["sameSite"] == "Lax"

    invalid_file = tmp_path / "bad_cookies.json"
    invalid_file.write_text(json.dumps([{"name": "only_name"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        load_and_validate_cookies(invalid_file)


def test_json_and_csv_export(tmp_path: Path):
    tp_path = export_source_json(
        output_path=tmp_path / "trustpilot_reviews.json",
        source="Trustpilot",
        website="https://www.trustpilot.com/review/www.snitch.co.in",
        pages_visited=2,
        reviews=[
            {
                "review_text": "Great shirts!",
                "page_number": 1,
                "source_url": "https://www.trustpilot.com/review/www.snitch.co.in",
            }
        ],
    )
    ms_path = export_source_json(
        output_path=tmp_path / "mouthshut_reviews.json",
        source="MouthShut",
        website="https://www.mouthshut.com/product-reviews/snitch-reviews-926133110",
        pages_visited=1,
        reviews=[
            {
                "review_text": "Good jeans.",
                "page_number": 1,
                "source_url": "https://www.mouthshut.com/product-reviews/snitch-reviews-926133110",
            }
        ],
    )

    tp_data = json.loads(tp_path.read_text(encoding="utf-8"))
    assert tp_data["source"] == "Trustpilot"
    assert tp_data["total_reviews"] == 1
    assert "review 1" in tp_data["reviews"]

    csv_path, combined_json_path, total = export_combined_dataset(
        tmp_path, [tp_path, ms_path]
    )
    assert total == 2
    assert csv_path.exists()
    assert combined_json_path.exists()

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2
    assert list(rows[0].keys()) == [
        "review_id",
        "source",
        "review_text",
        "page_number",
        "source_url",
        "extracted_at",
    ]


# ---------------------------------------------------------------------------
# End-to-End Playwright Browser & Local HTTP Server Tests
# ---------------------------------------------------------------------------


def _start_fixture_server():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/review/www.snitch.co.in":
                body = TRUSTPILOT_PAGE_1_HTML.encode("utf-8")
                self.send_response(200)
            elif self.path == "/review/www.snitch.co.in?page=2":
                body = TRUSTPILOT_PAGE_2_HTML.encode("utf-8")
                self.send_response(200)
            elif self.path == "/forbidden":
                body = b"<html><body><h1>403 Forbidden</h1></body></html>"
                self.send_response(403)
            else:
                body = b"<html><body>Not found</body></html>"
                self.send_response(404)

            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def test_playwright_browser_persistent_profile_cookies_and_e2e(tmp_path: Path):
    server = _start_fixture_server()
    port = server.server_address[1]
    base_url = f"http://127.0.0.1:{port}"

    cookies_file = tmp_path / "cookies.json"
    cookies_file.write_text(
        json.dumps(
            [
                {
                    "name": "test_cookie",
                    "value": "test_val",
                    "url": base_url,
                }
            ]
        ),
        encoding="utf-8",
    )

    profile_dir = tmp_path / "profile"

    try:
        # 1. Verify headful browser launches, applies cookies, creates persistent profile, and closes cleanly
        with BrowserManager(
            profile_dir=profile_dir,
            headless=False,
            cookies_file=cookies_file,
        ) as bm:
            page = bm.new_page()
            page.goto(f"{base_url}/review/www.snitch.co.in", wait_until="domcontentloaded")
            assert "SNITCH Reviews" in page.title()
        assert profile_dir.exists()

        # 2. Verify full TrustpilotScraper pagination + deduplication over local HTTP server
        cfg = ScraperConfig(
            headless=True,
            max_pages=5,
            navigation_delay_sec=0.0,
            output_dir=tmp_path / "out",
            cookies_file=cookies_file,
        )
        scraper = TrustpilotScraper(config=cfg, profile_dir=tmp_path / "tp_profile")
        scraper.start_url = f"{base_url}/review/www.snitch.co.in"
        result = scraper.run()

        assert result.pages_visited == 2
        assert result.total_reviews == 3  # 2 unique from page 1 + 1 from page 2
        assert result.duplicates_removed == 1
        assert result.output_path is not None and result.output_path.exists()

        # 3. Verify HTTP 403 handling stops cleanly without crashing and saves diagnostic HTML
        forbidden_scraper = TrustpilotScraper(
            config=cfg,
            profile_dir=tmp_path / "tp_403_profile",
        )
        forbidden_scraper.start_url = f"{base_url}/forbidden"
        res_403 = forbidden_scraper.run()

        assert res_403.stopped_reason == "access_denied_http_403"
        assert res_403.pages_visited == 0
        assert len(res_403.errors) == 1
        assert res_403.errors[0]["status_code"] == 403
        debug_files = list(cfg.debug_dir.glob("*http_403*"))
        assert len(debug_files) >= 1
    finally:
        server.shutdown()


def test_trustpilot_local_html_extraction(tmp_path: Path):
    html_dir = tmp_path / "Trust Pilot Pages"
    html_dir.mkdir(parents=True)
    (html_dir / "page-1.html").write_text(TRUSTPILOT_PAGE_1_HTML, encoding="utf-8")
    (html_dir / "page-2.html").write_text(TRUSTPILOT_PAGE_2_HTML, encoding="utf-8")

    cfg = ScraperConfig(output_dir=tmp_path / "out")
    scraper = TrustpilotScraper(config=cfg)
    result = scraper.run_from_local_html(html_dir=html_dir)

    assert result.stopped_reason == "completed"
    assert result.pages_visited == 2
    assert result.total_reviews == 3
    assert result.duplicates_removed == 1
    assert result.output_path is not None and result.output_path.exists()
    data = json.loads(result.output_path.read_text(encoding="utf-8"))
    assert data["pages_visited"] == 2
    assert data["total_reviews"] == 3
    assert data["reviews"]["review 3"]["page_number"] == 2
    assert data["reviews"]["review 3"]["source_url"].endswith("?page=2")
