"""Module 3: Aspect-Based Sentiment Analysis (ABSA)."""

import logging
import re
from typing import Any

import pandas as pd

from analysis.sentiment import get_sentiment_analyzer

logger = logging.getLogger(__name__)

_CLAUSE_SPLIT_RE = re.compile(
    r"(?:[.!?\n;]+|\b(?:but|however|although|though|yet|except|still)\b)",
    re.IGNORECASE,
)

# Comprehensive 5-category aspect taxonomy with regex patterns
ASPECT_TAXONOMY: dict[str, dict[str, list[str]]] = {
    "Product": {
        "Product quality": [r"\bquality\b", r"\bproduct quality\b", r"\bstitch(?:ing)?\b", r"\bfinish(?:ing)?\b", r"\bdefective\b", r"\bdamaged\b"],
        "Fabric quality": [r"\bfabric\b", r"\bmaterial\b", r"\bcloth(?:ing)?\b", r"\bcotton\b", r"\bpolyester\b", r"\bthin\b", r"\bthick\b"],
        "Durability": [r"\bdurab(?:le|ility)\b", r"\bworn\b", r"\bwash(?:ed|ing)?\b", r"\bshrink(?:ing|s)?\b", r"\bfade(?:d|s)?\b", r"\btear(?:s|ing)?\b", r"\btorn\b", r"\blast(?:s|ed)?\b"],
        "Design": [r"\bdesign(?:s|ed)?\b", r"\bstyle(?:s|ish)?\b", r"\btrendy\b", r"\bfashion\b", r"\bpattern\b", r"\bprint\b", r"\bvariety\b", r"\bcollection\b"],
        "Product appearance": [r"\blook(?:s|ed|ing)?\b", r"\bappear(?:s|ance)?\b", r"\baesthetic\b", r"\bcolour\b", r"\bcolor\b", r"\bsame as picture\b", r"\bphoto\b"],
        "Fit": [r"\bfit(?:s|ted|ting)?\b", r"\boversized\b", r"\bslim\b", r"\bloose\b", r"\btight\b"],
        "Size accuracy": [r"\bsize(?:s|ing)?\b", r"\bwrong size\b", r"\bmeasurement\b", r"\bchart\b"],
        "Comfort": [r"\bcomfort(?:able)?\b", r"\bcomfy\b", r"\bsoft\b", r"\bbreathable\b", r"\bitch(?:y)?\b"],
    },
    "Delivery": {
        "Delivery speed": [r"\bfast\b", r"\bquick(?:ly)?\b", r"\bon time\b", r"\btimely\b", r"\bprompt delivery\b", r"\b60 min\b", r"\bsame day\b", r"\bdelivery speed\b"],
        "Delivery delays": [r"\bdelay(?:ed|s)?\b", r"\blate\b", r"\bslow delivery\b", r"\bweeks?\b", r"\bdays? late\b", r"\bnever arrived\b", r"\bnot delivered\b", r"\bpending\b"],
        "Order tracking": [r"\btrack(?:ing)?\b", r"\bstatus\b", r"\bupdate(?:s)?\b", r"\bmarked delivered\b", r"\bdispatched\b"],
        "Delivery reliability": [r"\bdeliver(?:y|ed)?\b", r"\bshipp(?:ing|ed)\b", r"\bcourier\b", r"\blogistics\b"],
        "Missing orders": [r"\bmissing\b", r"\bnever received\b", r"\bnot received\b", r"\bdidn't receive\b", r"\bdid not receive\b", r"\blost\b", r"\bempty\b"],
        "Wrong deliveries": [r"\bwrong (?:item|product|order|size|colour|color)\b", r"\bdifferent (?:item|product)\b", r"\bswapped\b", r"\bmismatch\b"],
        "Delivery partner experience": [r"\bdelivery (?:boy|guy|partner|agent|executive)\b", r"\brider\b", r"\bbluedart\b", r"\bdelhivery\b", r"\bxpressbees\b"],
    },
    "Commercial": {
        "Price": [r"\bprice(?:s|d|y)?\b", r"\bexpensive\b", r"\bcostly\b", r"\baffordable\b", r"\boverpriced\b", r"\bmrp\b"],
        "Discounts": [r"\bdiscount(?:s)?\b", r"\bcoupon\b", r"\boffer(?:s)?\b", r"\bsale\b", r"\bpromo\b"],
        "Value for money": [r"\bvalue for money\b", r"\bworth\b", r"\bmoney\b", r"\bpaise\b"],
        "Payment": [r"\bpayment(?:s)?\b", r"\bpaid\b", r"\bupi\b", r"\bcard\b", r"\bcod\b", r"\bprepaid\b", r"\bdeducted\b", r"\bcharged\b"],
        "Refunds": [r"\brefund(?:s|ed|ing)?\b", r"\bmoney back\b", r"\bcredit(?:ed)?\b", r"\breimbursement\b"],
        "Wallet balance": [r"\bwallet\b", r"\bstore credit\b", r"\bsnitch cash\b"],
    },
    "Customer Experience": {
        "Customer support": [r"\bcustomer (?:support|service|care|executive|team)\b", r"\bsupport\b", r"\bhelpline\b", r"\bresponse\b", r"\breply\b", r"\bno response\b", r"\bchatbot\b", r"\bbot\b"],
        "Communication": [r"\bcommunicat(?:e|ion)\b", r"\bemail(?:s)?\b", r"\bcall(?:s|ed|ing)?\b", r"\bwhatsapp\b", r"\bmessage(?:s)?\b", r"\binform(?:ed)?\b"],
        "Complaint resolution": [r"\bresolv(?:e|ed|ing)\b", r"\bresolution\b", r"\bcomplaint(?:s)?\b", r"\bissue(?:s)?\b", r"\bticket\b", r"\bescalat(?:e|ed)\b"],
        "Returns": [r"\breturn(?:s|ed|ing)?\b"],
        "Exchanges": [r"\bexchange(?:s|d|ing)?\b", r"\breplace(?:ment|d)?\b"],
        "Pickup experience": [r"\bpickup\b", r"\bpick up\b", r"\bpicked up\b", r"\breverse pickup\b"],
        "Customer trust": [r"\btrust\b", r"\bscam\b", r"\bfraud\b", r"\bcheat(?:ed|ing)?\b", r"\bfake\b", r"\bnever buy\b", r"\bworst brand\b", r"\bloyal\b", r"\brecommend\b"],
    },
    "Technology": {
        "App usability": [r"\bapp\b", r"\bapplication\b", r"\bandroid\b", r"\bios\b"],
        "Website usability": [r"\bwebsite\b", r"\bsite\b", r"\bui\b", r"\bbrows(?:e|ing)\b"],
        "Checkout experience": [r"\bcheckout\b", r"\bcart\b", r"\bplacing order\b"],
        "Payment failures": [r"\bpayment fail(?:ed|ure)?\b", r"\btransaction fail\b", r"\bamount deducted\b"],
        "Technical issues": [r"\bbug\b", r"\bglitch\b", r"\bcrash(?:ed|es|ing)?\b", r"\berror\b", r"\bnot working\b", r"\bloading\b"],
    },
}

_COMPILED_PATTERNS: dict[str, dict[str, list[re.Pattern[str]]]] = {
    cat: {
        aspect: [re.compile(pat, re.IGNORECASE) for pat in pats]
        for aspect, pats in aspects.items()
    }
    for cat, aspects in ASPECT_TAXONOMY.items()
}


def extract_review_aspects(
    text: str,
    overall_sentiment: str,
    sia=None,
) -> list[dict[str, str]]:
    """Extract unique aspects mentioned in a review with clause-level sentiment."""
    if not text or not text.strip():
        return []

    analyzer = sia or get_sentiment_analyzer()
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(text) if c.strip()]
    if not clauses:
        clauses = [text]

    aspect_clauses: dict[tuple[str, str], list[str]] = {}
    for clause in clauses:
        for category, aspects in _COMPILED_PATTERNS.items():
            for aspect, patterns in aspects.items():
                if any(p.search(clause) for p in patterns):
                    aspect_clauses.setdefault((category, aspect), []).append(clause)

    extracted: list[dict[str, str]] = []
    for (category, aspect), matched_clauses in aspect_clauses.items():
        pos_hits = 0
        neg_hits = 0
        scores: list[float] = []
        for cl in matched_clauses:
            sc = analyzer.polarity_scores(cl)["compound"]
            scores.append(sc)
            if sc >= 0.15:
                pos_hits += 1
            elif sc <= -0.15:
                neg_hits += 1

        avg_score = sum(scores) / len(scores)
        if pos_hits > 0 and neg_hits > 0:
            asp_sent = "Mixed"
        elif avg_score >= 0.12:
            asp_sent = "Positive"
        elif avg_score <= -0.12:
            asp_sent = "Negative"
        else:
            # Fall back to overall review sentiment if clause itself is neutral-worded
            # (e.g. "refund", "delivery", "customer support" in an overall negative review)
            if overall_sentiment in ("Positive", "Negative"):
                asp_sent = overall_sentiment
            else:
                asp_sent = "Neutral"

        extracted.append(
            {
                "category": category,
                "aspect": aspect,
                "aspect_sentiment": asp_sent,
            }
        )
    return extracted


def run_aspect_analysis(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run ABSA across all retained reviews.

    Returns:
        aspect_mentions_df: One row per (review_id, aspect) mention.
        aspect_summary_df: Aggregated metrics per aspect.
    """
    sia = get_sentiment_analyzer()
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    total_reviews = len(retained)

    mention_rows: list[dict[str, Any]] = []
    for _, row in retained.iterrows():
        aspects = extract_review_aspects(
            text=str(row["normalized_text"]),
            overall_sentiment=str(row.get("sentiment", "Neutral")),
            sia=sia,
        )
        for item in aspects:
            mention_rows.append(
                {
                    "review_id": row["review_id"],
                    "source": row["source"],
                    "category": item["category"],
                    "aspect": item["aspect"],
                    "aspect_sentiment": item["aspect_sentiment"],
                    "review_text": row["review_text"],
                }
            )

    mentions_df = pd.DataFrame(mention_rows)
    if mentions_df.empty:
        return mentions_df, pd.DataFrame()

    summary_rows: list[dict[str, Any]] = []
    for (category, aspect), grp in mentions_df.groupby(["category", "aspect"]):
        unique_reviews = grp.drop_duplicates(subset=["review_id"])
        n_mentions = len(unique_reviews)
        pos_m = int((unique_reviews["aspect_sentiment"] == "Positive").sum())
        neg_m = int((unique_reviews["aspect_sentiment"] == "Negative").sum())
        mix_m = int((unique_reviews["aspect_sentiment"] == "Mixed").sum())
        neu_m = int((unique_reviews["aspect_sentiment"] == "Neutral").sum())

        # Net sentiment score in [-1, +1]
        score = round((pos_m - neg_m) / n_mentions, 3) if n_mentions else 0.0
        quotes = [
            f"[{r['review_id']}] {str(r['review_text']).strip().replace(chr(10), ' ')[:180]}"
            for _, r in unique_reviews.head(3).iterrows()
        ]
        summary_rows.append(
            {
                "category": category,
                "aspect": aspect,
                "review_count": n_mentions,
                "pct_of_total_reviews": round((n_mentions / total_reviews * 100), 1)
                if total_reviews
                else 0.0,
                "positive_mentions": pos_m,
                "negative_mentions": neg_m,
                "mixed_mentions": mix_m,
                "neutral_mentions": neu_m,
                "aspect_sentiment_score": score,
                "supporting_review_ids": ", ".join(unique_reviews["review_id"].astype(str).tolist()),
                "representative_quotations": " | ".join(quotes),
            }
        )

    summary_df = pd.DataFrame(summary_rows).sort_values(
        by=["review_count", "negative_mentions"], ascending=[False, False]
    ).reset_index(drop=True)

    logger.info("Aspect analysis complete: %d aspect rows, %d mentions", len(summary_df), len(mentions_df))
    return mentions_df, summary_df
