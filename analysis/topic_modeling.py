"""Modules 4, 5 & 6: Positive Experience, Negative Problem Ranking & Topic Modeling."""

import logging
import re
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer

from config import RANDOM_SEED

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module 4: Positive Customer Experience Themes
# ---------------------------------------------------------------------------

POSITIVE_THEME_RULES: list[dict[str, Any]] = [
    {
        "theme": "Trendy Designs & Fashion Variety",
        "pattern": r"\b(design|style|stylish|trendy|fashion|collection|variety|print|pattern|aesthetic|classy|look)\b",
        "advantage_note": "Strong brand differentiation in Gen Z men's fast fashion; preserve rapid design drops.",
    },
    {
        "theme": "Fabric & Overall Product Quality",
        "pattern": r"\b(quality|fabric|material|cotton|stitching|finish|soft|breathable|comfortable|comfy)\b",
        "advantage_note": "When QC succeeds, customers praise fabric feel—critical to protect during fast-delivery scaling.",
    },
    {
        "theme": "Fit, Sizing & Silhouette",
        "pattern": r"\b(fit|fits|fitted|fitting|oversized|size|slim|comfort)\b",
        "advantage_note": "Accurate fit drives confidence; key lever to reduce returns in Snitch Now.",
    },
    {
        "theme": "Value for Money & Pricing",
        "pattern": r"\b(price|affordable|worth|value|money|reasonable|budget|discount|offer)\b",
        "advantage_note": "Perceived style-to-price value without relying on deep discounting.",
    },
    {
        "theme": "Smooth Delivery & Shopping Experience",
        "pattern": r"\b(fast|quick|timely|on time|delivery|app|website|smooth|seamless|experience|service)\b",
        "advantage_note": "Baseline operational trust that encourages repeat direct orders.",
    },
]


def build_positive_themes(df: pd.DataFrame) -> pd.DataFrame:
    """Cluster positive/mixed-positive customer feedback into evidence-backed themes."""
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    pos_df = retained[retained["sentiment"].isin(["Positive", "Mixed"])].copy()
    total_retained = len(retained)
    total_pos = len(pos_df)

    rows: list[dict[str, Any]] = []
    for rule in POSITIVE_THEME_RULES:
        rx = re.compile(rule["pattern"], re.IGNORECASE)
        matched = pos_df[pos_df["normalized_text"].str.contains(rx, regex=True, na=False)]
        # Exclude purely negative reviews; keep Positive (and Mixed where pattern appears)
        strict_pos = matched[matched["sentiment"] == "Positive"]
        target = strict_pos if len(strict_pos) > 0 else matched

        count = len(target)
        quotes = [
            f"[{r['review_id']} | {r['source']}] {str(r['review_text']).strip().replace(chr(10), ' ')[:200]}"
            for _, r in target.head(3).iterrows()
        ]
        rows.append(
            {
                "theme": rule["theme"],
                "positive_review_count": count,
                "pct_of_positive_reviews": round(count / total_pos * 100, 1) if total_pos else 0.0,
                "pct_of_total_reviews": round(count / total_retained * 100, 1) if total_retained else 0.0,
                "trustpilot_count": int((target["source"] == "Trustpilot").sum()),
                "mouthshut_count": int((target["source"] == "MouthShut").sum()),
                "strategic_note": rule["advantage_note"],
                "supporting_review_ids": ", ".join(target["review_id"].astype(str).tolist()),
                "representative_quotations": " | ".join(quotes),
            }
        )

    return pd.DataFrame(rows).sort_values("positive_review_count", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Module 5: Negative Customer Experience & Severity-Ranked Problems
# ---------------------------------------------------------------------------

NEGATIVE_PROBLEM_RULES: list[dict[str, Any]] = [
    {
        "problem": "Missing / Undelivered Orders & Delivery Mismatch",
        "pattern": r"\b(missing|never received|not received|didn't receive|did not receive|marked delivered|empty|lost|wrong item|wrong product)\b",
        "severity": "Critical",
        "customer_impact": "Direct financial loss, severe trust breakdown, zero order fulfillment.",
    },
    {
        "problem": "Refund Delays & Store Credit / Wallet Friction",
        "pattern": r"\b(refund|money back|wallet|store credit|credit|reimbursement|deducted|paid)\b",
        "severity": "Critical",
        "customer_impact": "Blocked customer funds, perceived unfairness, high churn and public escalation.",
    },
    {
        "problem": "Unresponsive Customer Support & Unresolved Complaints",
        "pattern": r"\b(customer support|customer service|customer care|support|no response|reply|helpline|chatbot|bot|resolv|resolution|complaint|ticket)\b",
        "severity": "High",
        "customer_impact": "Customers feel stranded post-purchase; minor issues escalate into brand distrust.",
    },
    {
        "problem": "Return & Reverse-Pickup Failures",
        "pattern": r"\b(return|exchange|pickup|pick up|picked up|replace|replacement)\b",
        "severity": "High",
        "customer_impact": "Inability to swap wrong sizes/defects; high friction in apparel post-purchase loop.",
    },
    {
        "problem": "Delivery Delays & Tracking Gaps",
        "pattern": r"\b(delay|delayed|late|slow|weeks|pending|tracking|dispatch|courier|shipping)\b",
        "severity": "High",
        "customer_impact": "Missed occasion wear; undermines Snitch Now's 60-minute reliability promise.",
    },
    {
        "problem": "Product Quality, Fabric & Defect Issues",
        "pattern": r"\b(quality|fabric|material|stitch|defective|damaged|torn|shrink|fade|cheap|poor)\b",
        "severity": "Medium",
        "customer_impact": "Product mismatch vs expectations; drives returns and lowers repeat purchase intent.",
    },
    {
        "problem": "Size Accuracy & Fit Mismatches",
        "pattern": r"\b(size|sizing|fit|fitting|tight|loose|wrong size|measurement)\b",
        "severity": "Medium",
        "customer_impact": "High return/exchange propensity; acute risk for Tiny Rack fast-delivery inventory.",
    },
    {
        "problem": "Website / App / Checkout & Payment Glitches",
        "pattern": r"\b(app|website|site|checkout|payment fail|glitch|bug|crash|error|not working)\b",
        "severity": "Medium",
        "customer_impact": "Direct funnel drop-off before order placement; hurts direct-channel conversion.",
    },
]


def build_negative_problems(df: pd.DataFrame) -> pd.DataFrame:
    """Cluster negative & mixed-negative reviews into severity-ranked problem categories."""
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    neg_df = retained[retained["sentiment"].isin(["Negative", "Mixed"])].copy()
    total_retained = len(retained)
    total_neg = len(neg_df)

    severity_rank = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
    rows: list[dict[str, Any]] = []

    for rule in NEGATIVE_PROBLEM_RULES:
        rx = re.compile(rule["pattern"], re.IGNORECASE)
        matched = neg_df[neg_df["normalized_text"].str.contains(rx, regex=True, na=False)]
        count = len(matched)
        quotes = [
            f"[{r['review_id']} | {r['source']}] {str(r['review_text']).strip().replace(chr(10), ' ')[:200]}"
            for _, r in matched.head(3).iterrows()
        ]
        rows.append(
            {
                "problem": rule["problem"],
                "complaint_count": count,
                "pct_of_total_reviews": round(count / total_retained * 100, 1) if total_retained else 0.0,
                "pct_of_negative_mixed_reviews": round(count / total_neg * 100, 1) if total_neg else 0.0,
                "trustpilot_count": int((matched["source"] == "Trustpilot").sum()),
                "mouthshut_count": int((matched["source"] == "MouthShut").sum()),
                "severity": rule["severity"],
                "severity_score": severity_rank[rule["severity"]],
                "customer_impact": rule["customer_impact"],
                "supporting_review_ids": ", ".join(matched["review_id"].astype(str).tolist()),
                "representative_quotations": " | ".join(quotes),
            }
        )

    return (
        pd.DataFrame(rows)
        .sort_values(by=["severity_score", "complaint_count"], ascending=[False, False])
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------------------
# Module 6: Deterministic Topic Modelling (TF-IDF + KMeans + Qualitative Note)
# ---------------------------------------------------------------------------


def _cluster_subset(
    subset: pd.DataFrame,
    polarity_group: str,
    n_clusters: int,
) -> list[dict[str, Any]]:
    """Run deterministic TF-IDF + KMeans clustering on a review subset."""
    if len(subset) < n_clusters or len(subset) < 6:
        return []

    vec = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        max_df=0.85,
        min_df=2,
        max_features=400,
    )
    tfidf = vec.fit_transform(subset["normalized_text"])
    if tfidf.shape[1] < n_clusters:
        return []

    km = KMeans(n_clusters=n_clusters, random_state=RANDOM_SEED, n_init=10)
    labels = km.fit_predict(tfidf)
    terms = np.array(vec.get_feature_names_out())

    clusters: list[dict[str, Any]] = []
    for cid in range(n_clusters):
        mask = labels == cid
        c_df = subset.iloc[mask]
        if c_df.empty:
            continue

        center = km.cluster_centers_[cid]
        top_idx = center.argsort()[::-1][:6]
        top_terms = [str(terms[i]) for i in top_idx if center[i] > 0]
        label_str = _derive_business_label(top_terms, polarity_group, cid + 1)

        quotes = [
            f"[{r['review_id']} | {r['source']}] {str(r['review_text']).strip().replace(chr(10), ' ')[:200]}"
            for _, r in c_df.head(3).iterrows()
        ]
        clusters.append(
            {
                "polarity_group": polarity_group,
                "cluster_id": f"{polarity_group[:3].upper()}-{cid + 1}",
                "business_label": label_str,
                "top_keywords": ", ".join(top_terms),
                "review_count": len(c_df),
                "meaning": _describe_cluster(top_terms, polarity_group),
                "supporting_review_ids": ", ".join(c_df["review_id"].astype(str).tolist()),
                "representative_quotations": " | ".join(quotes),
            }
        )
    return clusters


def _derive_business_label(terms: list[str], polarity: str, idx: int) -> str:
    joined = " ".join(terms).lower()
    if any(k in joined for k in ("refund", "money", "wallet", "return")):
        return "Returns, Refunds & Wallet Friction"
    if any(k in joined for k in ("support", "customer", "service", "response", "call")):
        return "Customer Support & Resolution Gaps"
    if any(k in joined for k in ("deliver", "order", "missing", "late", "delay", "ship")):
        return "Delivery Reliability & Order Fulfilment"
    if any(k in joined for k in ("size", "fit", "fabric", "quality", "shirt")):
        return (
            "Product Quality, Fit & Style Appreciation"
            if polarity == "Positive"
            else "Product Quality, Fabric & Sizing Issues"
        )
    if any(k in joined for k in ("design", "style", "trendy", "collection", "price", "worth")):
        return "Trendy Designs & Value Perception"
    return f"{polarity} Theme Cluster {idx}"


def _describe_cluster(terms: list[str], polarity: str) -> str:
    kw = ", ".join(terms[:4]) if terms else "general feedback"
    if polarity == "Positive":
        return f"Reviews praising SNITCH around {kw}."
    return f"Recurring customer complaints centered on {kw}."


def run_topic_modeling(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Run transparent topic clustering with explicit small-sample methodological note."""
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    neg_sub = retained[retained["sentiment"].isin(["Negative", "Mixed"])]
    pos_sub = retained[retained["sentiment"] == "Positive"]

    neg_clusters = _cluster_subset(neg_sub, "Negative/Mixed", n_clusters=min(4, max(2, len(neg_sub) // 15)))
    pos_clusters = _cluster_subset(pos_sub, "Positive", n_clusters=min(3, max(2, len(pos_sub) // 12)))

    topics_df = pd.DataFrame(neg_clusters + pos_clusters)
    method_note = (
        f"Dataset contains {len(retained)} retained reviews ({len(neg_sub)} Negative/Mixed, {len(pos_sub)} Positive). "
        "Because density-based neural topic models (e.g., BERTopic/HDBSCAN) typically require 300+ documents for stable "
        "non-outlier clusters, we use deterministic TF-IDF + K-Means clustering (seed=42) paired with transparent "
        "qualitative theme coding (Modules 4 & 5) so no artificial clusters are fabricated."
    )
    logger.info("Topic modeling complete: %d clusters generated.", len(topics_df))
    return topics_df, method_note
