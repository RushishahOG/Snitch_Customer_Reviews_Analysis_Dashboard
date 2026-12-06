"""Module 8: 11-Stage Customer Journey Mapping."""

import re
from typing import Any
import pandas as pd

JOURNEY_STAGES: list[dict[str, Any]] = [
    {
        "stage_num": 1,
        "stage": "1. Awareness & Discovery",
        "pattern": r"\b(instagram|ad|ads|advertis|influencer|discover|saw|brand|famous|hype)\b",
        "opportunity": "Convert social discovery directly into Snitch Now app-deep-links for instant gratification.",
    },
    {
        "stage_num": 2,
        "stage": "2. App Opening & Browsing",
        "pattern": r"\b(app|website|site|brows|interface|ui|loading|crash|glitch|search)\b",
        "opportunity": "Fast, reliable browsing with real-time 60-min local inventory filtering.",
    },
    {
        "stage_num": 3,
        "stage": "3. Product Selection",
        "pattern": r"\b(collection|variety|design|style|trendy|shirt|t-shirt|jeans|cargo|jacket|look|photo|picture)\b",
        "opportunity": "Curate high-velocity occasion bundles (date night, party, travel) for Snitch Now.",
    },
    {
        "stage_num": 4,
        "stage": "4. Size & Colour Selection",
        "pattern": r"\b(size|sizing|fit|colour|color|chart|measurement|oversized|slim|stock|out of stock)\b",
        "opportunity": "Smart fit predictor + live dark-store size availability badge to solve Tiny Rack.",
    },
    {
        "stage_num": 5,
        "stage": "5. Checkout & Payment",
        "pattern": r"\b(checkout|cart|payment|upi|card|cod|prepaid|deducted|charged|discount|coupon|price)\b",
        "opportunity": "One-tap UPI checkout + transparent pricing without hidden friction.",
    },
    {
        "stage_num": 6,
        "stage": "6. Order Confirmation",
        "pattern": r"\b(confirm|confirmation|order placed|cancelled|cancel|acknowledge)\b",
        "opportunity": "Instant order lock with guaranteed 60-min ETA countdown.",
    },
    {
        "stage_num": 7,
        "stage": "7. Fulfilment",
        "pattern": r"\b(dispatch|pack|packed|warehouse|inventory|wrong item|missing|swapped)\b",
        "opportunity": "Mandatory barcode scan-to-pack at dark store to eliminate wrong/missing items.",
    },
    {
        "stage_num": 8,
        "stage": "8. Delivery",
        "pattern": r"\b(deliver|delivery|late|delay|fast|quick|on time|courier|rider|tracking|marked delivered)\b",
        "opportunity": "OTP-verified 60-min doorstep delivery with live rider map.",
    },
    {
        "stage_num": 9,
        "stage": "9. Post-Purchase Support",
        "pattern": r"\b(support|customer care|customer service|reply|response|chatbot|bot|complaint|ticket|helpline)\b",
        "opportunity": "1-click self-serve exception resolution for Snitch Now orders (no bot dead-ends).",
    },
    {
        "stage_num": 10,
        "stage": "10. Returns & Exchanges",
        "pattern": r"\b(return|exchange|refund|pickup|pick up|wallet|store credit|replace|money back)\b",
        "opportunity": "60-min Try-and-Swap / instant doorstep size exchange as Snitch Now's killer moat.",
    },
    {
        "stage_num": 11,
        "stage": "11. Repeat Purchase",
        "pattern": r"\b(again|repeat|second time|multiple times|never buy|never order|loyal|recommend|always)\b",
        "opportunity": "Win repeat habit through reliable fulfilment + effortless exchanges.",
    },
]


def build_customer_journey(df: pd.DataFrame) -> pd.DataFrame:
    """Map positive experiences and pain points across the 11-stage customer journey."""
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    total = len(retained)
    rows: list[dict[str, Any]] = []

    for st in JOURNEY_STAGES:
        rx = re.compile(st["pattern"], re.IGNORECASE)
        matched = retained[retained["normalized_text"].str.contains(rx, regex=True, na=False)]
        pos = matched[matched["sentiment"] == "Positive"]
        neg = matched[matched["sentiment"].isin(["Negative", "Mixed"])]

        count = len(matched)
        evidence_strength = (
            "Strong" if count >= 20 else ("Moderate" if count >= 8 else "Limited")
        )
        sample_neg = (
            str(neg.iloc[0]["review_text"]).strip().replace("\n", " ")[:150]
            if not neg.empty
            else "No negative evidence in dataset"
        )
        sample_pos = (
            str(pos.iloc[0]["review_text"]).strip().replace("\n", " ")[:150]
            if not pos.empty
            else "No positive evidence in dataset"
        )

        rows.append(
            {
                "stage_num": st["stage_num"],
                "stage": st["stage"],
                "total_mentions": count,
                "pct_of_reviews": round(count / total * 100, 1) if total else 0.0,
                "positive_mentions": len(pos),
                "negative_mixed_mentions": len(neg),
                "net_sentiment_balance": len(pos) - len(neg),
                "evidence_strength": evidence_strength,
                "key_positive_signal": sample_pos,
                "key_friction_signal": sample_neg,
                "improvement_opportunity": st["opportunity"],
                "supporting_review_ids": ", ".join(matched["review_id"].astype(str).tolist()[:15]),
            }
        )

    return pd.DataFrame(rows).sort_values("stage_num").reset_index(drop=True)
