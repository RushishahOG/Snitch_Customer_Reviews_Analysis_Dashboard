"""JSON and CSV export utilities for extracted reviews."""

import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CSV_COLUMNS = [
    "review_id",
    "source",
    "review_text",
    "page_number",
    "source_url",
    "extracted_at",
]


def build_source_payload(
    source: str,
    website: str,
    pages_visited: int,
    reviews: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build the per-source JSON structure specified by the project requirements."""
    reviews_map: dict[str, dict[str, Any]] = {}
    for index, item in enumerate(reviews, start=1):
        reviews_map[f"review {index}"] = {
            "review_text": item["review_text"],
            "page_number": item["page_number"],
            "source_url": item["source_url"],
        }

    return {
        "source": source,
        "website": website,
        "pages_visited": pages_visited,
        "total_reviews": len(reviews),
        "reviews": reviews_map,
    }


def export_source_json(
    output_path: Path,
    source: str,
    website: str,
    pages_visited: int,
    reviews: list[dict[str, Any]],
) -> Path:
    """Write a single source's extracted reviews to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = build_source_payload(source, website, pages_visited, reviews)
    output_path.write_text(
        json.dumps(payload, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Saved %s JSON (%d reviews) to %s", source, len(reviews), output_path)
    return output_path


def export_combined_dataset(
    output_dir: Path,
    source_files: list[Path] | None = None,
) -> tuple[Path, Path, int]:
    """Combine per-source JSON files into combined CSV and JSON datasets.

    Returns (csv_path, json_path, total_rows).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    if source_files is None:
        source_files = [
            output_dir / "trustpilot_reviews.json",
            output_dir / "mouthshut_reviews.json",
        ]

    extracted_at = datetime.now(timezone.utc).isoformat()
    combined_rows: list[dict[str, Any]] = []
    review_counter = 1

    for file_path in source_files:
        if not file_path.exists():
            logger.warning("Source JSON not found for combined export: %s", file_path)
            continue

        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Failed to read source JSON %s: %s", file_path, exc)
            continue

        source_name = data.get("source", "Unknown")
        reviews_dict = data.get("reviews", {})
        if not isinstance(reviews_dict, dict):
            continue

        for _, entry in reviews_dict.items():
            if not isinstance(entry, dict):
                continue
            text = (entry.get("review_text") or "").strip()
            if not text:
                continue
            combined_rows.append(
                {
                    "review_id": f"SNITCH_{review_counter:05d}",
                    "source": source_name,
                    "review_text": text,
                    "page_number": entry.get("page_number", 1),
                    "source_url": entry.get("source_url", data.get("website", "")),
                    "extracted_at": extracted_at,
                }
            )
            review_counter += 1

    csv_path = output_dir / "snitch_combined_reviews.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(combined_rows)

    json_path = output_dir / "snitch_combined_reviews.json"
    combined_payload = {
        "brand": "SNITCH",
        "extracted_at": extracted_at,
        "total_reviews": len(combined_rows),
        "reviews": combined_rows,
    }
    json_path.write_text(
        json.dumps(combined_payload, indent=4, ensure_ascii=False),
        encoding="utf-8",
    )

    logger.info(
        "Exported combined dataset (%d reviews) to %s and %s",
        len(combined_rows),
        csv_path,
        json_path,
    )
    return csv_path, json_path, len(combined_rows)
