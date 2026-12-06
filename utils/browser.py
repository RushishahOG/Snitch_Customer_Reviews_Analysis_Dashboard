"""Playwright persistent browser session and cookie management."""

import json
import logging
from pathlib import Path
from typing import Any

from playwright.sync_api import BrowserContext, Page, Playwright, sync_playwright

from config import DEFAULT_HEADERS

logger = logging.getLogger(__name__)

_VALID_SAME_SITE = {"Strict", "Lax", "None"}


def load_and_validate_cookies(cookies_path: Path) -> list[dict[str, Any]]:
    """Load cookies from a JSON file and validate their Playwright structure.

    Never logs cookie values or authentication tokens.
    Returns an empty list if the file does not exist or contains no valid cookies.
    """
    if not cookies_path.exists():
        logger.info("Optional cookie file not found at %s; skipping.", cookies_path)
        return []

    try:
        raw_text = cookies_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Failed to read or parse cookie file %s: %s", cookies_path, exc)
        raise ValueError(f"Invalid cookie JSON file: {cookies_path}") from exc

    if isinstance(data, dict) and isinstance(data.get("cookies"), list):
        raw_cookies = data["cookies"]
    elif isinstance(data, list):
        raw_cookies = data
    else:
        raise ValueError(
            f"Cookie file {cookies_path} must contain a JSON array of cookie objects."
        )

    validated: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_cookies):
        if not isinstance(entry, dict):
            raise ValueError(f"Cookie entry at index {idx} is not a JSON object.")

        name = entry.get("name")
        value = entry.get("value")
        domain = entry.get("domain")
        url = entry.get("url")

        if not isinstance(name, str) or not name:
            raise ValueError(f"Cookie entry at index {idx} is missing a valid 'name'.")
        if not isinstance(value, str):
            raise ValueError(f"Cookie entry at index {idx} is missing a string 'value'.")
        if not (isinstance(domain, str) and domain) and not (isinstance(url, str) and url):
            raise ValueError(
                f"Cookie entry at index {idx} must include a non-empty 'domain' or 'url'."
            )

        cookie: dict[str, Any] = {
            "name": name,
            "value": value,
        }
        if domain:
            cookie["domain"] = domain
            cookie["path"] = entry.get("path") or "/"
        if url:
            cookie["url"] = url
        if "httpOnly" in entry and isinstance(entry["httpOnly"], bool):
            cookie["httpOnly"] = entry["httpOnly"]
        if "secure" in entry and isinstance(entry["secure"], bool):
            cookie["secure"] = entry["secure"]

        # Support both Playwright 'expires' and browser-extension 'expirationDate'
        expires = entry.get("expires", entry.get("expirationDate"))
        if isinstance(expires, (int, float)) and expires > 0:
            cookie["expires"] = float(expires)

        same_site = entry.get("sameSite")
        if isinstance(same_site, str):
            normalized_ss = same_site.capitalize()
            if normalized_ss in _VALID_SAME_SITE:
                cookie["sameSite"] = normalized_ss

        validated.append(cookie)

    logger.info(
        "Validated %d cookie(s) from %s (values redacted).",
        len(validated),
        cookies_path,
    )
    return validated


class BrowserManager:
    """Manages a Playwright persistent Chromium context with clean shutdown."""

    def __init__(
        self,
        profile_dir: Path,
        headless: bool = False,
        page_timeout_ms: int = 30000,
        cookies_file: Path | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.profile_dir = profile_dir
        self.headless = headless
        self.page_timeout_ms = page_timeout_ms
        self.cookies_file = cookies_file
        self.headers = dict(headers or DEFAULT_HEADERS)

        self._playwright: Playwright | None = None
        self._context: BrowserContext | None = None

    def __enter__(self) -> "BrowserManager":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def start(self) -> BrowserContext:
        """Launch the persistent Chromium browser context."""
        if self._context is not None:
            return self._context

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        logger.info(
            "Launching Chromium (headless=%s) with persistent profile: %s",
            self.headless,
            self.profile_dir,
        )

        self._playwright = sync_playwright().start()

        user_agent = self.headers.get("User-Agent")
        extra_headers = {
            k: v for k, v in self.headers.items() if k.lower() != "user-agent"
        }

        launch_kwargs: dict[str, Any] = {
            "user_data_dir": str(self.profile_dir),
            "headless": self.headless,
            "viewport": {"width": 1366, "height": 900},
            "extra_http_headers": extra_headers,
        }
        if user_agent:
            launch_kwargs["user_agent"] = user_agent

        self._context = self._playwright.chromium.launch_persistent_context(
            **launch_kwargs
        )
        self._context.set_default_timeout(self.page_timeout_ms)

        if self.cookies_file is not None:
            cookies = load_and_validate_cookies(self.cookies_file)
            if cookies:
                self._context.add_cookies(cookies)
                logger.info("Applied %d cookie(s) to browser context.", len(cookies))

        return self._context

    def new_page(self) -> Page:
        """Return a ready page from the persistent context."""
        context = self.start()
        if context.pages:
            page = context.pages[0]
        else:
            page = context.new_page()
        page.set_default_timeout(self.page_timeout_ms)
        return page

    def close(self) -> None:
        """Gracefully close the browser context and Playwright instance."""
        if self._context is not None:
            try:
                self._context.close()
                logger.info("Browser context closed.")
            except Exception as exc:
                logger.warning("Error while closing browser context: %s", exc)
            finally:
                self._context = None

        if self._playwright is not None:
            try:
                self._playwright.stop()
                logger.info("Playwright stopped.")
            except Exception as exc:
                logger.warning("Error while stopping Playwright: %s", exc)
            finally:
                self._playwright = None
