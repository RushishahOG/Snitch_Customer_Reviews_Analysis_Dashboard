"""Module 10: Explainable Prioritization Matrix (Impact vs. Effort)."""

from typing import Any
import pandas as pd


_PRIORITY_METADATA: dict[str, dict[str, Any]] = {
    "Missing / Undelivered Orders & Delivery Mismatch": {
        "customer_impact": 5,
        "business_impact": 5,
        "snitch_now_relevance": 5,
        "evidence_confidence": 5,
        "feasibility": 4,
        "effort": 2,
        "horizon": "High-Impact Quick Win",
        "action": "Enforce barcode scan-to-pack + OTP-verified POD on all deliveries.",
    },
    "Refund Delays & Store Credit / Wallet Friction": {
        "customer_impact": 5,
        "business_impact": 5,
        "snitch_now_relevance": 5,
        "evidence_confidence": 5,
        "feasibility": 4,
        "effort": 2,
        "horizon": "High-Impact Quick Win",
        "action": "Trigger instant source-mode refund upon rider pickup scan (zero forced wallet lock).",
    },
    "Unresponsive Customer Support & Unresolved Complaints": {
        "customer_impact": 4,
        "business_impact": 4,
        "snitch_now_relevance": 4,
        "evidence_confidence": 5,
        "feasibility": 4,
        "effort": 2,
        "horizon": "High-Impact Quick Win",
        "action": "Add 1-click exception escalation & 15-min human SLA for Snitch Now orders.",
    },
    "Return & Reverse-Pickup Failures": {
        "customer_impact": 5,
        "business_impact": 4,
        "snitch_now_relevance": 5,
        "evidence_confidence": 4,
        "feasibility": 3,
        "effort": 4,
        "horizon": "Long-Term Structural Improvement",
        "action": "Launch 60-min doorstep Try-and-Swap size exchange from local dark stores.",
    },
    "Delivery Delays & Tracking Gaps": {
        "customer_impact": 4,
        "business_impact": 4,
        "snitch_now_relevance": 5,
        "evidence_confidence": 4,
        "feasibility": 3,
        "effort": 4,
        "horizon": "Long-Term Structural Improvement",
        "action": "Deploy live rider telemetry & dark-store micro-zone dispatch (Bengaluru/Mumbai/Delhi).",
    },
    "Size Accuracy & Fit Mismatches": {
        "customer_impact": 4,
        "business_impact": 4,
        "snitch_now_relevance": 5,
        "evidence_confidence": 4,
        "feasibility": 3,
        "effort": 3,
        "horizon": "Long-Term Structural Improvement",
        "action": "Build garment-specific fit predictor & live dark-store size-depth allocation.",
    },
    "Product Quality, Fabric & Defect Issues": {
        "customer_impact": 3,
        "business_impact": 4,
        "snitch_now_relevance": 3,
        "evidence_confidence": 4,
        "feasibility": 2,
        "effort": 4,
        "horizon": "Long-Term Structural Improvement",
        "action": "Tighten pre-dispatch AQL fabric inspection at vendor hubs.",
    },
    "Website / App / Checkout & Payment Glitches": {
        "customer_impact": 3,
        "business_impact": 3,
        "snitch_now_relevance": 4,
        "evidence_confidence": 2,
        "feasibility": 4,
        "effort": 2,
        "horizon": "Requires Additional Research",
        "action": "Audit app checkout funnel & UPI drop-offs (low review mention count; validate via analytics).",
    },
}

SCORING_METHODOLOGY = (
    "Explainable Weighted Priority Score (0–100): "
    "20% Frequency Score (normalized complaint count) + "
    "20% Severity + "
    "15% Customer Impact + "
    "15% Business Impact + "
    "15% Snitch Now Relevance + "
    "10% Evidence Confidence + "
    "5% Feasibility of Intervention. "
    "This prevents high-frequency minor issues from outranking critical trust/financial blockers."
)


def build_prioritization_matrix(problems_df: pd.DataFrame) -> pd.DataFrame:
    """Compute explainable priority scores and Impact vs. Effort classifications."""
    if problems_df.empty:
        return pd.DataFrame()

    max_count = max(int(problems_df["complaint_count"].max()), 1)
    rows: list[dict[str, Any]] = []

    for _, r in problems_df.iterrows():
        prob = r["problem"]
        meta = _PRIORITY_METADATA.get(
            prob,
            {
                "customer_impact": 3,
                "business_impact": 3,
                "snitch_now_relevance": 3,
                "evidence_confidence": 3,
                "feasibility": 3,
                "effort": 3,
                "horizon": "Requires Additional Research",
                "action": "Conduct targeted root-cause investigation.",
            },
        )
        freq_norm = (int(r["complaint_count"]) / max_count) * 5.0
        sev = int(r["severity_score"]) * 1.25  # scale 1..4 -> 1.25..5.0

        weighted_5 = (
            0.20 * freq_norm
            + 0.20 * sev
            + 0.15 * meta["customer_impact"]
            + 0.15 * meta["business_impact"]
            + 0.15 * meta["snitch_now_relevance"]
            + 0.10 * meta["evidence_confidence"]
            + 0.05 * meta["feasibility"]
        )
        priority_score = round((weighted_5 / 5.0) * 100.0, 1)
        impact_score = round(
            (meta["customer_impact"] + meta["business_impact"] + meta["snitch_now_relevance"]) / 3.0,
            2,
        )

        rows.append(
            {
                "problem": prob,
                "complaint_count": int(r["complaint_count"]),
                "severity": r["severity"],
                "impact_score": impact_score,
                "effort_score": meta["effort"],
                "feasibility": meta["feasibility"],
                "snitch_now_relevance": meta["snitch_now_relevance"],
                "evidence_confidence": meta["evidence_confidence"],
                "priority_score": priority_score,
                "category": meta["horizon"],
                "recommended_action": meta["action"],
            }
        )

    return pd.DataFrame(rows).sort_values("priority_score", ascending=False).reset_index(drop=True)
