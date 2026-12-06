"""Data loading and validation utilities for SNITCH reviews."""

import logging
from pathlib import Path

import pandas as pd

from config import RAW_REVIEWS_XLS, RAW_REVIEWS_XLSX

logger = logging.getLogger(__name__)

EXPECTED_COLUMNS = [
    "review_id",
    "source",
    "review_text",
    "page_number",
    "source_url",
    "extracted_at",
]


def locate_raw_dataset() -> Path:
    """Return the path to the raw Excel review workbook."""
    if RAW_REVIEWS_XLS.exists():
        return RAW_REVIEWS_XLS
    if RAW_REVIEWS_XLSX.exists():
        return RAW_REVIEWS_XLSX
    raise FileNotFoundError(
        f"Could not find snitch_combined_reviews.xls or .xlsx in {RAW_REVIEWS_XLS.parent}"
    )


def load_raw_reviews(path: Path | None = None) -> pd.DataFrame:
    """Load the raw review workbook without modifying the original file."""
    target = path or locate_raw_dataset()
    logger.info("Loading raw reviews from %s", target)

    if target.suffix.lower() == ".xls":
        df = pd.read_excel(target, engine="xlrd")
    elif target.suffix.lower() == ".xlsx":
        df = pd.read_excel(target, engine="openpyxl")
    elif target.suffix.lower() == ".csv":
        df = pd.read_csv(target)
    else:
        raise ValueError(f"Unsupported file format: {target.suffix}")

    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing expected columns in dataset: {missing}")

    logger.info("Loaded %d raw reviews across sources: %s", len(df), df["source"].value_counts().to_dict())
    return df
