"""Pagination discovery helpers for Trustpilot and MouthShut."""

import re
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup


_TRUSTPILOT_PAGE_LABEL_RE = re.compile(r"Go to page\s+(\d+)", re.IGNORECASE)
_PAGE_NUMBER_RE = re.compile(r"(?:[?&]page=|/page[-/]|-)(\d+)(?:$|[/?&#])", re.IGNORECASE)


def discover_trustpilot_next_page(
    soup: BeautifulSoup,
    current_url: str,
    current_page: int,
    visited_urls: set[str],
    selector: str = 'a[aria-label^="Go to page "]',
) -> tuple[int | None, str | None]:
    """Find the next unvisited Trustpilot page number and absolute URL.

    Scans all matching pagination links rather than assuming all page numbers
    are visible on every page. Picks the smallest page number > current_page
    whose absolute URL has not been visited yet.
    """
    candidates: list[tuple[int, str]] = []

    for anchor in soup.select(selector):
        href = (anchor.get("href") or "").strip()
        if not href:
            continue

        page_num = _extract_trustpilot_page_number(anchor.get("aria-label", ""), href)
        if page_num is None or page_num <= current_page:
            continue

        abs_url = urljoin(current_url, href)
        if abs_url in visited_urls:
            continue

        candidates.append((page_num, abs_url))

    if not candidates:
        return None, None

    candidates.sort(key=lambda pair: pair[0])
    return candidates[0]


def _extract_trustpilot_page_number(aria_label: str, href: str) -> int | None:
    match = _TRUSTPILOT_PAGE_LABEL_RE.search(aria_label)
    if match:
        return int(match.group(1))

    parsed = urlparse(href)
    qs = parse_qs(parsed.query)
    if "page" in qs and qs["page"]:
        try:
            return int(qs["page"][0])
        except ValueError:
            return None
    return None


def discover_mouthshut_next_page(
    soup: BeautifulSoup,
    current_url: str,
    current_page: int,
    visited_urls: set[str],
) -> tuple[int | None, str | None]:
    """Flexibly discover the next pagination link from rendered MouthShut HTML.

    Inspects common pagination patterns in rendered HTML without hardcoding
    unverified class names:
    1. <link rel="next" href="...">
    2. Anchor tags with rel="next" or text/title/aria-label indicating Next
    3. Pagination containers (ul.pagination, div.pagination, nav, etc.)
       containing numbered page links > current_page.
    """
    # 1. Standard <link rel="next"> or <a rel="next">
    for tag in soup.select('link[rel="next"], a[rel="next"]'):
        href = (tag.get("href") or "").strip()
        if href and href != "#" and not href.lower().startswith("javascript:"):
            abs_url = urljoin(current_url, href)
            if abs_url not in visited_urls:
                next_num = _infer_page_number(abs_url, current_page + 1)
                return next_num, abs_url

    # 2. Anchors explicitly labeled "Next" (text, title, or aria-label)
    for anchor in soup.find_all("a", href=True):
        href = (anchor.get("href") or "").strip()
        if not href or href == "#" or href.lower().startswith("javascript:"):
            continue
        text = anchor.get_text(" ", strip=True).lower()
        aria = (anchor.get("aria-label") or "").strip().lower()
        title = (anchor.get("title") or "").strip().lower()
        if any(
            token in ("next", "next page", ">", "»", "›")
            for token in (text, aria, title)
        ):
            abs_url = urljoin(current_url, href)
            if abs_url not in visited_urls:
                next_num = _infer_page_number(abs_url, current_page + 1)
                return next_num, abs_url

    # 3. Numbered links inside any pagination-like container
    candidates: list[tuple[int, str]] = []
    pagination_containers = soup.select(
        "ul.pagination, div.pagination, nav[aria-label*='page' i], "
        "[class*='paging' i], [class*='pagination' i], [id*='paging' i]"
    )
    for container in pagination_containers:
        for anchor in container.find_all("a", href=True):
            href = (anchor.get("href") or "").strip()
            if not href or href == "#" or href.lower().startswith("javascript:"):
                continue
            text = anchor.get_text(" ", strip=True)
            if text.isdigit():
                page_num = int(text)
                if page_num > current_page:
                    abs_url = urljoin(current_url, href)
                    if abs_url not in visited_urls:
                        candidates.append((page_num, abs_url))

    if candidates:
        candidates.sort(key=lambda pair: pair[0])
        return candidates[0]

    return None, None


def _infer_page_number(url: str, default: int) -> int:
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    for key in ("page", "p", "pg"):
        if key in qs and qs[key]:
            try:
                return int(qs[key][0])
            except ValueError:
                pass

    match = _PAGE_NUMBER_RE.search(parsed.path)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            pass

    return default
