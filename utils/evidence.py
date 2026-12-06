"""Evidence traceability helpers ensuring every insight links to real reviews."""

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class EvidencePacket:
    """Structured evidence record for any analytical claim."""

    finding: str
    supporting_count: int
    denominator: int
    percentage: float
    review_ids: list[str]
    quotations: list[dict[str, str]]
    interpretation: str
    confidence: str
    evidence_type: str  # "Observed + NLP Classification" | "Hypothesis Requiring Validation"


def extract_evidence_quotes(
    df: pd.DataFrame,
    mask: pd.Series,
    max_quotes: int = 3,
    max_chars: int = 240,
) -> tuple[list[str], list[dict[str, str]]]:
    """Return matching review_ids and truncated original quotations."""
    subset = df.loc[mask, ["review_id", "source", "review_text"]].copy()
    review_ids = subset["review_id"].astype(str).tolist()
    quotations: list[dict[str, str]] = []
    for _, row in subset.head(max_quotes).iterrows():
        raw_text = str(row["review_text"]).strip().replace("\n", " ")
        snippet = raw_text if len(raw_text) <= max_chars else raw_text[: max_chars - 3].rstrip() + "..."
        quotations.append(
            {
                "review_id": str(row["review_id"]),
                "source": str(row["source"]),
                "quote": snippet,
            }
        )
    return review_ids, quotations


def format_evidence_label(count: int, denominator: int) -> str:
    pct = (count / denominator * 100) if denominator else 0.0
    return f"{count}/{denominator} ({pct:.1f}%)"


def build_evidence_dict(
    df: pd.DataFrame,
    mask: pd.Series,
    finding: str,
    interpretation: str,
    confidence: str,
    denominator: int | None = None,
    max_quotes: int = 3,
) -> dict[str, Any]:
    """Build a serializable evidence dictionary from a boolean mask."""
    denom = denominator if denominator is not None else len(df)
    ids, quotes = extract_evidence_quotes(df, mask, max_quotes=max_quotes)
    count = len(ids)
    pct = round((count / denom * 100), 1) if denom else 0.0
    return {
        "finding": finding,
        "supporting_count": count,
        "denominator": denom,
        "percentage": pct,
        "review_ids": ids,
        "quotations": quotes,
        "interpretation": interpretation,
        "confidence": confidence,
    }
