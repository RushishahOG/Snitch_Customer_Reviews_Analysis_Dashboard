"""Command-line entry point for the SNITCH Customer Review Scraper."""

import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from config import (
    DEFAULT_OUTPUT_DIR,
    LOGS_DIR,
    MOUTHSHUT_PROFILE_DIR,
    MOUTHSHUT_URL,
    TRUSTPILOT_COOKIES_FILE,
    TRUSTPILOT_PROFILE_DIR,
    TRUSTPILOT_URL,
    ScraperConfig,
    ensure_directories,
)
from scrapers import MouthShutScraper, TrustpilotScraper
from scrapers.base_scraper import ScrapeResult
from utils.browser import BrowserManager
from utils.exporter import export_combined_dataset

logger = logging.getLogger(__name__)


def setup_logging(log_file: Path) -> None:
    """Configure root logging to write detailed diagnostics to logs/scraper.log."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()
    root_logger.addHandler(file_handler)


def _prompt_yes_no(prompt: str, default: bool = False) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    raw = input(f"{prompt} {suffix}: ").strip().lower()
    if not raw:
        return default
    return raw in {"y", "yes"}


def _prompt_run_settings() -> ScraperConfig:
    """Ask the user for browser mode, max pages, and output directory."""
    headless_choice = input(
        "Browser mode - (1) Headful [default, visible] or (2) Headless: "
    ).strip()
    headless = headless_choice == "2"

    max_pages_raw = input("Maximum pages to extract per site [default 10]: ").strip()
    max_pages = 10
    if max_pages_raw:
        try:
            parsed = int(max_pages_raw)
            if parsed > 0:
                max_pages = parsed
            else:
                print("Invalid number; using default max_pages=10.")
        except ValueError:
            print("Invalid input; using default max_pages=10.")

    output_raw = input(
        f"Output directory [default: {DEFAULT_OUTPUT_DIR}]: "
    ).strip()
    output_dir = Path(output_raw) if output_raw else DEFAULT_OUTPUT_DIR
    ensure_directories(output_dir)

    return ScraperConfig(
        headless=headless,
        max_pages=max_pages,
        output_dir=output_dir,
        log_file=LOGS_DIR / "scraper.log",
        cookies_file=TRUSTPILOT_COOKIES_FILE,
    )


def _interactive_access_challenge_handler(url: str, status_code: int) -> bool:
    """Allow the user to resolve a challenge in the visible browser."""
    print(f"\n[!] HTTP {status_code} / access challenge encountered at: {url}")
    print(
        "You can interact with the visible browser window now (e.g., consent or verification)."
    )
    choice = input(
        "Press Enter after resolving to re-read the page, or type 's' to stop: "
    ).strip().lower()
    return choice != "s"


def _print_result_summary(result: ScrapeResult) -> None:
    print(f"\n--- {result.source} Summary ---")
    print(f"Website:            {result.website}")
    print(f"Pages visited:      {result.pages_visited}")
    print(f"Unique reviews:     {result.total_reviews}")
    print(f"Duplicates removed: {result.duplicates_removed}")
    print(f"Status:             {result.stopped_reason}")
    if result.output_path:
        print(f"Saved JSON:         {result.output_path}")
    if result.errors:
        print(f"Errors recorded:    {len(result.errors)} (see logs/scraper.log and output/debug/)")


def run_trustpilot(output_dir: Path | None = None) -> ScrapeResult:
    target_output = output_dir or DEFAULT_OUTPUT_DIR
    ensure_directories(target_output)
    cfg = ScraperConfig(
        output_dir=target_output,
        log_file=LOGS_DIR / "scraper.log",
    )
    scraper = TrustpilotScraper(
        config=cfg,
        progress_callback=print,
    )
    result = scraper.run_from_local_html()
    _print_result_summary(result)
    return result


def run_mouthshut(cfg: ScraperConfig) -> ScrapeResult:
    scraper = MouthShutScraper(
        config=cfg,
        progress_callback=print,
        access_challenge_handler=_interactive_access_challenge_handler,
    )
    result = scraper.run()
    _print_result_summary(result)
    return result


def run_combined_export(output_dir: Path) -> None:
    csv_path, json_path, total = export_combined_dataset(output_dir)
    print(f"\nCombined export complete ({total} total reviews):")
    print(f"  CSV:  {csv_path}")
    print(f"  JSON: {json_path}")


def open_manual_session_setup() -> None:
    """Open a visible persistent browser so the user can sign in or accept consent."""
    print("\nSelect site for manual browser session setup:")
    print("1. Trustpilot")
    print("2. MouthShut")
    site_choice = input("Choice [1/2]: ").strip()

    if site_choice == "2":
        url = MOUTHSHUT_URL
        profile_dir = MOUTHSHUT_PROFILE_DIR
        cookies_file = None
    else:
        url = TRUSTPILOT_URL
        profile_dir = TRUSTPILOT_PROFILE_DIR
        cookies_file = TRUSTPILOT_COOKIES_FILE

    print(f"\nOpening visible browser at {url}")
    print(f"Persistent profile: {profile_dir}")
    print("Complete any consent or verification in the browser window.")

    with BrowserManager(
        profile_dir=profile_dir,
        headless=False,
        cookies_file=cookies_file,
    ) as browser:
        page = browser.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded")
        except Exception as exc:
            logger.warning("Manual setup navigation warning: %s", exc)
            print(f"Navigation note: {exc}")

        input("\nPress Enter here when you are finished to save session and close browser...")


def print_menu() -> None:
    print("\n=========================================")
    print("       SNITCH REVIEW EXTRACTION")
    print("=========================================\n")
    print("1. Extract Trustpilot reviews")
    print("2. Extract MouthShut reviews")
    print("3. Extract from both websites")
    print("4. Export combined dataset")
    print("5. Open browser for manual session setup")
    print("6. Exit\n")


def main() -> int:
    ensure_directories()
    setup_logging(LOGS_DIR / "scraper.log")
    logger.info(
        "Application started at %s",
        datetime.now(timezone.utc).isoformat(),
    )

    while True:
        print_menu()
        choice = input("Select an option: ").strip()

        if choice == "1":
            run_trustpilot()
        elif choice == "2":
            cfg = _prompt_run_settings()
            run_mouthshut(cfg)
        elif choice == "3":
            cfg = _prompt_run_settings()
            r1 = run_trustpilot(cfg.output_dir)
            r2 = run_mouthshut(cfg)
            run_combined_export(cfg.output_dir)
            print(
                f"\nTotal extracted reviews across both sites: "
                f"{r1.total_reviews + r2.total_reviews}"
            )
        elif choice == "4":
            output_raw = input(
                f"Output directory containing source JSONs [default: {DEFAULT_OUTPUT_DIR}]: "
            ).strip()
            output_dir = Path(output_raw) if output_raw else DEFAULT_OUTPUT_DIR
            run_combined_export(output_dir)
        elif choice == "5":
            open_manual_session_setup()
        elif choice == "6":
            logger.info("Application exited by user.")
            print("Goodbye.")
            return 0
        else:
            print("Invalid option. Please select 1-6.")


if __name__ == "__main__":
    sys.exit(main())
