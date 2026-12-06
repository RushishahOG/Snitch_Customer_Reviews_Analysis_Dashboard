"""Module 2: Contextual Clause-Aware Sentiment Analysis."""

import logging
import re
from typing import Any

import nltk
import pandas as pd
from nltk.sentiment import SentimentIntensityAnalyzer

logger = logging.getLogger(__name__)

_CLAUSE_SPLIT_RE = re.compile(
    r"(?:[.!?\n;]+|\b(?:but|however|although|though|yet|except|still)\b)",
    re.IGNORECASE,
)

# Domain-specific sentiment lexicon adjustments for Indian apparel e-commerce
_DOMAIN_LEXICON_UPDATES = {
    "worst": -3.2,
    "pathetic": -3.2,
    "scam": -3.5,
    "fraud": -3.5,
    "horrible": -3.1,
    "terrible": -3.1,
    "disappointed": -2.4,
    "disappointing": -2.4,
    "defective": -2.8,
    "damaged": -2.7,
    "delayed": -2.2,
    "delay": -2.0,
    "useless": -2.8,
    "overpriced": -2.1,
    "cheap": -1.5,
    "poor": -2.3,
    "missing": -2.3,
    "ghosted": -2.6,
    "unprofessional": -2.5,
    "trendy": 2.3,
    "stylish": 2.4,
    "comfortable": 2.4,
    "comfy": 2.2,
    "awesome": 2.9,
    "worth": 1.8,
    "superb": 2.9,
    "smooth": 2.0,
    "seamless": 2.4,
    "prompt": 2.1,
    "classy": 2.3,
}


def get_sentiment_analyzer() -> SentimentIntensityAnalyzer:
    """Initialize NLTK VADER, downloading lexicon if missing, with apparel domain tuning."""
    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        logger.info("Downloading NLTK vader_lexicon...")
        nltk.download("vader_lexicon", quiet=True)

    sia = SentimentIntensityAnalyzer()
    sia.lexicon.update(_DOMAIN_LEXICON_UPDATES)
    return sia


def classify_text_sentiment(
    text: str, sia: SentimentIntensityAnalyzer | None = None
) -> dict[str, Any]:
    """Classify a review into Positive, Negative, Neutral, or Mixed using clause-level NLP."""
    analyzer = sia or get_sentiment_analyzer()
    if not text or not text.strip():
        return {
            "sentiment": "Neutral",
            "sentiment_confidence": 0.5,
            "compound_score": 0.0,
            "pos_clause_count": 0,
            "neg_clause_count": 0,
        }

    overall_scores = analyzer.polarity_scores(text)
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(text) if len(c.strip()) >= 4]
    if not clauses:
        clauses = [text]

    pos_clauses = 0
    neg_clauses = 0
    clause_compounds: list[float] = []

    for clause in clauses:
        sc = analyzer.polarity_scores(clause)["compound"]
        clause_compounds.append(sc)
        if sc >= 0.20:
            pos_clauses += 1
        elif sc <= -0.20:
            neg_clauses += 1

    overall_compound = overall_scores["compound"]

    # Detect Mixed when a review contains meaningful positive AND negative clauses
    if pos_clauses >= 1 and neg_clauses >= 1:
        label = "Mixed"
        balance = min(pos_clauses, neg_clauses) / max(pos_clauses, neg_clauses)
        confidence = round(min(0.96, 0.60 + 0.30 * balance), 3)
    elif overall_compound >= 0.15 or (pos_clauses > 0 and neg_clauses == 0 and overall_compound > 0.05):
        label = "Positive"
        confidence = round(min(0.99, 0.52 + abs(overall_compound) * 0.46), 3)
    elif overall_compound <= -0.15 or (neg_clauses > 0 and pos_clauses == 0 and overall_compound < -0.05):
        label = "Negative"
        confidence = round(min(0.99, 0.52 + abs(overall_compound) * 0.46), 3)
    else:
        label = "Neutral"
        confidence = round(max(0.50, 0.82 - abs(overall_compound) * 1.5), 3)

    return {
        "sentiment": label,
        "sentiment_confidence": confidence,
        "compound_score": round(overall_compound, 4),
        "pos_clause_count": pos_clauses,
        "neg_clause_count": neg_clauses,
    }


def run_sentiment_analysis(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run review-level sentiment classification and compute summary metrics."""
    sia = get_sentiment_analyzer()
    out = df.copy()

    results = out["normalized_text"].apply(lambda t: classify_text_sentiment(t, sia))
    out["sentiment"] = results.apply(lambda r: r["sentiment"])
    out["sentiment_confidence"] = results.apply(lambda r: r["sentiment_confidence"])
    out["compound_score"] = results.apply(lambda r: r["compound_score"])
    out["pos_clause_count"] = results.apply(lambda r: r["pos_clause_count"])
    out["neg_clause_count"] = results.apply(lambda r: r["neg_clause_count"])

    retained = out[out["is_retained"]] if "is_retained" in out.columns else out
    total = len(retained)
    counts = retained["sentiment"].value_counts().to_dict()
    pos_count = counts.get("Positive", 0)
    neg_count = counts.get("Negative", 0)
    ratio = round(pos_count / neg_count, 2) if neg_count > 0 else float("inf")

    source_breakdown = (
        retained.groupby(["source", "sentiment"]).size().unstack(fill_value=0).to_dict(orient="index")
        if total
        else {}
    )

    summary = {
        "total_classified": total,
        "distribution": counts,
        "positive_to_negative_ratio": ratio,
        "mean_confidence": round(float(retained["sentiment_confidence"].mean()), 3) if total else 0.0,
        "source_breakdown": source_breakdown,
    }
    logger.info("Sentiment analysis complete: %s", counts)
    return out, summary
