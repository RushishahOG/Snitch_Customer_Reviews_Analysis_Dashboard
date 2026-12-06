"""Text cleaning and deduplication utilities for extracted reviews."""

import re
from typing import Iterable


_HORIZONTAL_WHITESPACE_RE = re.compile(r"[^\S\n]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{2,}")


def clean_review_text(text: str | None) -> str:
    """Normalize whitespace and newlines while preserving punctuation and Unicode."""
    if not text:
        return ""

    # Normalize CRLF / CR / Unicode line/paragraph separators to \n
    normalized = (
        text.replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u2028", "\n")
        .replace("\u2029", "\n")
    )

    # Collapse horizontal whitespace on each line and strip line ends
    lines = [
        _HORIZONTAL_WHITESPACE_RE.sub(" ", line).strip()
        for line in normalized.split("\n")
    ]

    # Drop leading/trailing empty lines and collapse consecutive blank lines
    joined = "\n".join(line for line in lines if line)
    joined = _MULTI_NEWLINE_RE.sub("\n", joined)
    return joined.strip()


def deduplicate_reviews(
    reviews: Iterable[dict],
    key: str = "review_text",
) -> tuple[list[dict], int]:
    """Remove exact duplicate reviews while preserving original order.

    Returns a tuple of (unique_reviews, duplicates_removed_count).
    """
    seen: set[str] = set()
    unique: list[dict] = []
    duplicates_removed = 0

    for item in reviews:
        value = item.get(key, "")
        if not value:
            continue
        if value in seen:
            duplicates_removed += 1
            continue
        seen.add(value)
        unique.append(item)

    return unique, duplicates_removed
