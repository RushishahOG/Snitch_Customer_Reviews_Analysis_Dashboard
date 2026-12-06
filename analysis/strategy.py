"""Modules 9, 11, 12, 13 & 21: Snitch Now Strategy, Core Diagnosis, Roadmap & KPIs."""

import re
from typing import Any
import pandas as pd

from config import CASE_STUDY_CONSTRAINTS


def analyze_snitch_now_relevance(
    df: pd.DataFrame,
    problems_df: pd.DataFrame,
    pos_themes_df: pd.DataFrame,
) -> dict[str, Any]:
    """Module 9: Connect review evidence to Rented Customer, Tiny Rack, Why Open Snitch & Channel Gap."""
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    total = len(retained)

    def _match_stats(pattern: str) -> dict[str, Any]:
        rx = re.compile(pattern, re.IGNORECASE)
        sub = retained[retained["normalized_text"].str.contains(rx, regex=True, na=False)]
        neg_sub = sub[sub["sentiment"].isin(["Negative", "Mixed"])]
        return {
            "total_mentions": len(sub),
            "neg_mixed_mentions": len(neg_sub),
            "pct_of_reviews": round(len(sub) / total * 100, 1) if total else 0.0,
            "review_ids": sub["review_id"].astype(str).tolist()[:10],
        }

    rented_customer = {
        "trust_repeat_friction": _match_stats(r"\b(never buy|never order|scam|fraud|trust|worst|again|repeat)\b"),
        "assessment": (
            "Reviews show strong negative sentiment around post-purchase trust (refunds, support, missing items). "
            "While reviews do not explicitly state whether customers bought via Blinkit/Zepto vs Snitch's own app, "
            "unresolved post-purchase friction on Snitch's own channel directly weakens repeat-purchase intent and pushes "
            "customers back to trusted quick-commerce marketplaces."
        ),
    }

    tiny_rack = {
        "sizing_stock_fit": _match_stats(r"\b(size|sizing|fit|wrong size|out of stock|stock|colour|color|exchange|return)\b"),
        "assessment": (
            "Size accuracy, fit mismatches, and return/exchange friction are recurring themes. In a 60-minute dark-store "
            "model ('Tiny Rack'), limited shelf depth amplifies stock-outs and wrong-size returns unless Snitch pairs "
            "curated high-velocity SKUs with instant doorstep size-swap capability."
        ),
    }

    why_open_snitch = {
        "positive_hooks": pos_themes_df[["theme", "positive_review_count", "pct_of_total_reviews"]].to_dict(orient="records")
        if not pos_themes_df.empty
        else [],
        "hypotheses_to_test": [
            "60-Minute 'Try & Swap' Doorstep Exchange (solves fashion sizing anxiety—quick-commerce apps cannot easily match this).",
            "Full Size-Run & Exclusive Drops visibility (overcomes Tiny Rack via store-to-door hub routing).",
            "Zero-friction instant source-mode refunds & verified OTP delivery (rebuilds direct-channel trust).",
        ],
    }

    channel_preference_gap = {
        "evidence_gap_statement": (
            "EXPLICIT EVIDENCE GAP: The 139 Trustpilot and MouthShut reviews discuss SNITCH brand, product, delivery, "
            "and post-purchase experiences—they do NOT contain direct head-to-head comparisons between Blinkit/Zepto/Swiggy "
            "Instamart and the Snitch app. We must NOT fabricate quick-commerce preference reasons from these reviews."
        ),
        "recommended_research": [
            "15–20 semi-structured customer interviews with Bengaluru/Mumbai/Delhi Gen Z shoppers who bought Snitch on Blinkit/Zepto.",
            "In-app exit survey & funnel drop-off analysis on Snitch's own app vs quick-commerce conversion.",
            "Mystery-shopping benchmark comparing delivery SLA, return ease, and size availability across Blinkit, Zepto, and Snitch Now.",
        ],
    }

    return {
        "rented_customer": rented_customer,
        "tiny_rack": tiny_rack,
        "why_open_snitch": why_open_snitch,
        "channel_preference_gap": channel_preference_gap,
    }


def build_final_diagnosis(
    df: pd.DataFrame,
    problems_df: pd.DataFrame,
) -> dict[str, Any]:
    """Module 11: Identify THE ONE CORE GAP SNITCH MUST SOLVE + 3 alternative hypotheses."""
    if problems_df.empty:
        return {}

    # Combine post-purchase trust/fulfilment cluster evidence
    retained = df[df["is_retained"]] if "is_retained" in df.columns else df
    total = len(retained)
    neg_total = int(retained["sentiment"].isin(["Negative", "Mixed"]).sum())

    core_rx = re.compile(
        r"\b(refund|return|exchange|pickup|support|no response|missing|never received|marked delivered|wallet|store credit)\b",
        re.IGNORECASE,
    )
    core_matched = retained[
        retained["sentiment"].isin(["Negative", "Mixed"])
        & retained["normalized_text"].str.contains(core_rx, regex=True, na=False)
    ]
    quotes = [
        {
            "review_id": str(r["review_id"]),
            "source": str(r["source"]),
            "quote": str(r["review_text"]).strip().replace("\n", " ")[:220],
        }
        for _, r in core_matched.head(4).iterrows()
    ]

    return {
        "title": "THE ONE CORE GAP SNITCH MUST SOLVE",
        "primary_problem": "Post-Purchase Trust & Fulfilment Breakdown (Missing/Delayed Deliveries + Painful Returns/Refunds + Unresponsive Support)",
        "why_it_matters": (
            "Apparel inherently requires fit/size confidence. Customers already love SNITCH's designs and style, "
            "but when a delivery goes wrong or a size doesn't fit, slow reverse pickups, delayed/wallet-locked refunds, "
            "and unresponsive support destroy direct-channel trust. Customers default to Blinkit/Zepto because quick-commerce "
            "guarantees reliable delivery and painless, instant resolution."
        ),
        "supporting_count": len(core_matched),
        "total_retained": total,
        "negative_mixed_total": neg_total,
        "pct_of_retained": round(len(core_matched) / total * 100, 1) if total else 0.0,
        "pct_of_negative_mixed": round(len(core_matched) / neg_total * 100, 1) if neg_total else 0.0,
        "supporting_review_ids": core_matched["review_id"].astype(str).tolist(),
        "quotations": quotes,
        "root_cause_hypothesis": (
            "Disconnected OMS-to-3PL verification (no mandatory scan-to-pack or OTP POD) combined with warehouse-gated "
            "refunds and bot-deflected support creates severe post-purchase friction."
        ),
        "snitch_now_relevance": (
            "Snitch Now cannot win 40% direct share on speed alone—60-minute delivery without reliable fulfilment and "
            "effortless size exchanges will accelerate dissatisfaction rather than repeat orders."
        ),
        "cost_of_inaction": (
            "Customers will treat Snitch as a discovery brand on Instagram and buy via Blinkit/Zepto for safety—locking "
            "Snitch into permanent 'Rented Customer' commissions and ad spend."
        ),
        "additional_evidence_required": [
            "Snitch direct-app vs quick-commerce repeat purchase rate & return/refund TAT.",
            "Channel-preference survey explaining why Blinkit/Zepto users don't open the Snitch app.",
        ],
        "confidence": "High on post-purchase pain presence in external reviews; Moderate on channel-switching causality (requires funnel & survey validation).",
        "alternative_hypotheses": [
            {
                "hypothesis": "1. Price / Discount Gap",
                "why_less_compelling": "Reviews rarely demand deep discounting as the primary blocker; customers appreciate value-for-money designs, and case constraints forbid a discount war.",
            },
            {
                "hypothesis": "2. Design / Brand Appeal Deficit",
                "why_less_compelling": "Contradicted by positive review themes—trendy designs, style, and variety are SNITCH's most praised strengths.",
            },
            {
                "hypothesis": "3. Pure App UI / Checkout Failure",
                "why_less_compelling": "Fewer reviews cite UI/checkout bugs compared to fulfilment, refund, and support failures.",
            },
        ],
    }


def build_product_strategy_and_roadmap() -> dict[str, Any]:
    """Module 12: ONE high-impact product strategy, 12-month roadmap & ₹30 Cr indicative budget."""
    strategy = {
        "name": "Snitch Now 'Fit-Guaranteed 60-Min Try & Swap' (Dense 3-City Hub Model)",
        "core_value_prop": (
            "Order your top-velocity SNITCH styles in 60 minutes from Snitch's own app with "
            "OTP-verified delivery, instant doorstep size-swap (rider brings backup size or swaps in 60 mins), "
            "and instant source-mode refund on pickup—something horizontal grocery/q-commerce apps cannot easily replicate for fashion."
        ),
        "why_open_snitch": [
            "Confidence to buy fashion fast: live dark-store size availability + 60-min Try & Swap eliminates Tiny Rack anxiety.",
            "Exclusive Snitch Now 'Drop Access' & complete outfit pairing (shirts + cargos/jeans) not listed on Blinkit/Zepto.",
            "Zero-risk direct trust: OTP delivery + instant UPI refund on return pickup.",
        ],
        "partner_coexistence": (
            "Quick-commerce partners (Blinkit, Zepto, Swiggy Instamart) remain top-of-funnel impulse channels for "
            "core basics (plain tees, boxers, essentials), while Snitch Now owns full-fit occasionwear, drops, and repeat loyalty—preserving total fast-delivery volume."
        ),
        "city_footprint": "Maximum 3 cities: Bengaluru (pilot expansion), Mumbai, and Delhi NCR (high Gen Z density + existing store/dark-store hubs).",
        "constraints_check": CASE_STUDY_CONSTRAINTS,
    }

    roadmap = [
        {
            "phase": "Phase 1: Research & Trust Foundation",
            "timeline": "Months 1–2",
            "initiatives": (
                "Fix core post-purchase leaks before scaling: OTP-verified POD, barcode scan-to-pack, "
                "instant pickup-triggered UPI refunds, 15-min human escalation SLA, and 20-customer channel-gap interviews."
            ),
            "dependencies": "OMS/3PL webhook integration; PG instant-refund API; support tooling.",
            "success_criteria": "Refund TAT < 24h; wrong/missing order rate < 0.5%; channel-gap survey completed.",
            "major_risks": "3PL resistance to OTP POD; return abuse without basic fraud rules.",
        },
        {
            "phase": "Phase 2: Bengaluru Dense Pilot ('Try & Swap')",
            "timeline": "Months 3–5",
            "initiatives": (
                "Launch Snitch Now 60-min delivery + instant doorstep size-swap across 6–8 dense Bengaluru dark stores/stores; "
                "curate top 250 high-velocity SKUs with live size-depth visibility."
            ),
            "dependencies": "Store-as-dark-store inventory sync; dedicated 60-min rider fleet; fit-predictor widget.",
            "success_criteria": ">= 90% orders within 60 mins; Bengaluru direct fast-delivery share >= 28%; Try & Swap NPS > 50.",
            "major_risks": "Tiny Rack size stock-outs during weekend peaks; rider utilization imbalance.",
        },
        {
            "phase": "Phase 3: 3-City Expansion (Mumbai & Delhi NCR)",
            "timeline": "Months 6–9",
            "initiatives": (
                "Replicate dense hub model in Mumbai & Delhi NCR (staying within 3-city cap); launch Snitch Now exclusive "
                "weekly drops & occasion bundles; QR/loyalty hook inside Blinkit/Zepto packaging (compliant brand insert)."
            ),
            "dependencies": "Bengaluru unit economics validation; regional dark-store leases/store retrofits.",
            "success_criteria": "Combined 3-city direct share >= 34%; total fast-delivery orders >= baseline (guardrail held).",
            "major_risks": "Cross-city inventory allocation errors; traffic SLA breaches in Mumbai/Delhi.",
        },
        {
            "phase": "Phase 4: Optimization & Scale to 40% Share",
            "timeline": "Months 10–12",
            "initiatives": (
                "AI size-demand forecasting per micro-zone; personalized repeat-reorder nudges; automated store-to-dark-store "
                "replenishment to hit 40% direct share without deep discounting."
            ),
            "dependencies": "6 months of SKU-size-pincode demand telemetry.",
            "success_criteria": "Snitch-owned fast-delivery order share >= 40%; total fast-delivery volume maintained or grown.",
            "major_risks": "Over-investing in slow-moving sizes; margin compression if exchange rate spikes.",
        },
    ]

    budget = [
        {"category": "Dark-Store / Store-Hub Retrofits & Inventory Buffering (3 Cities)", "amount_inr_crore": 10.5, "share_pct": 35.0, "notes": "Proposed estimate: micro-hub racking, barcode/POS tech, safety stock for top sizes."},
        {"category": "60-Min Last-Mile Fleet & Try-and-Swap Logistics Subsidy", "amount_inr_crore": 7.5, "share_pct": 25.0, "notes": "Proposed estimate: dedicated hyperlocal rider SLAs across Bengaluru, Mumbai, Delhi."},
        {"category": "Product, Tech & OMS/Inventory Real-Time Sync", "amount_inr_crore": 4.5, "share_pct": 15.0, "notes": "Proposed estimate: live size-availability engine, fit predictor, OTP POD, instant refund API."},
        {"category": "Direct-Channel Brand & Hook Marketing (Non-Discount)", "amount_inr_crore": 5.0, "share_pct": 16.7, "notes": "Proposed estimate: exclusive drop campaigns, packaging inserts, influencer occasion hooks."},
        {"category": "Contingency & Research / QC Reserve", "amount_inr_crore": 2.5, "share_pct": 8.3, "notes": "Proposed estimate: customer research, AQL quality audits, SLA buffer."},
    ]

    return {"strategy": strategy, "roadmap": roadmap, "budget": budget}


def build_kpis() -> list[dict[str, Any]]:
    """Module 13: Primary, Guardrail, and Supporting KPIs (explicitly marking unavailable internal metrics)."""
    return [
        {
            "type": "Primary Metric",
            "metric": "Snitch-Owned Fast-Delivery Order Share (%)",
            "definition": "Share of total 60-min/fast-delivery orders placed directly on Snitch app/web vs quick-commerce partners.",
            "formula": "(Snitch Now Direct Orders / Total Fast-Delivery Orders) × 100",
            "frequency": "Weekly & Monthly",
            "target": "15% → 40% within 12 months",
            "data_source": "Internal OMS + Partner Sales Reports (Not calculable from public reviews)",
        },
        {
            "type": "Guardrail Metric",
            "metric": "Total Fast-Delivery Order Volume",
            "definition": "Combined fast-delivery orders across Snitch Now + Blinkit + Zepto + Swiggy Instamart.",
            "formula": "SUM(Snitch Now Orders + Q-Commerce Partner Orders)",
            "frequency": "Weekly",
            "target": "Must not decline vs pre-launch baseline (>= 100% of baseline)",
            "data_source": "Internal OMS + Partner Portals (Not calculable from public reviews)",
        },
        {
            "type": "Supporting KPI",
            "metric": "60-Minute On-Time Delivery Rate (%)",
            "definition": "Percentage of Snitch Now orders delivered within 60 minutes of order confirmation.",
            "formula": "(Orders Delivered <= 60 min / Total Snitch Now Delivered Orders) × 100",
            "frequency": "Daily",
            "target": ">= 92%",
            "data_source": "Last-Mile Rider Telemetry (Not calculable from public reviews)",
        },
        {
            "type": "Supporting KPI",
            "metric": "Dark-Store Size Stock-Out Rate (%)",
            "definition": "Percentage of product views where customer's size is unavailable in local 60-min hub.",
            "formula": "(Size-Unavailable PDP Views / Total Snitch Now PDP Views) × 100",
            "frequency": "Daily",
            "target": "< 8%",
            "data_source": "App Analytics + Dark-Store WMS (Not calculable from public reviews)",
        },
        {
            "type": "Supporting KPI",
            "metric": "Order Fulfilment Accuracy Rate (%)",
            "definition": "Orders delivered complete, undamaged, and matching ordered SKU/size.",
            "formula": "(Orders Without Missing/Wrong Item Claims / Total Delivered Orders) × 100",
            "frequency": "Weekly",
            "target": ">= 99.5%",
            "data_source": "OMS + Support Ticket Tags (Not calculable from public reviews)",
        },
        {
            "type": "Supporting KPI",
            "metric": "Direct-Channel Repeat Purchase Rate (60-Day)",
            "definition": "Percentage of Snitch Now first-time buyers placing a second direct order within 60 days.",
            "formula": "(Repeat Direct Buyers within 60d / Cohort First-Time Direct Buyers) × 100",
            "frequency": "Monthly",
            "target": ">= 30%",
            "data_source": "CRM / Cohort Analytics (Not calculable from public reviews)",
        },
        {
            "type": "Supporting KPI",
            "metric": "Refund Turnaround Time (TAT)",
            "definition": "Median hours from reverse-pickup scan to refund credit in customer's original payment source.",
            "formula": "MEDIAN(Refund_Timestamp - Pickup_Scan_Timestamp)",
            "frequency": "Weekly",
            "target": "< 24 hours",
            "data_source": "Reverse Logistics + Payment Gateway Logs (Not calculable from public reviews)",
        },
        {
            "type": "Supporting KPI",
            "metric": "Customer Support First-Response Time (FRT) & CSAT",
            "definition": "Median time to first human resolution for Snitch Now exceptions and post-resolution CSAT.",
            "formula": "MEDIAN(First_Agent_Reply - Ticket_Created); % Positive CSAT",
            "frequency": "Daily / Weekly",
            "target": "FRT < 15 mins; CSAT >= 85%",
            "data_source": "Helpdesk / CRM (Not calculable from public reviews)",
        },
    ]


def build_final_verdict(diagnosis: dict[str, Any], strategy_pack: dict[str, Any]) -> dict[str, Any]:
    """Section 21: THE FINAL VERDICT executive synthesis."""
    return {
        "title": "THE FINAL VERDICT: WHAT SNITCH MUST FIX, WHY IT MATTERS, AND WHAT IT SHOULD DO NEXT.",
        "core_problem": diagnosis.get("primary_problem", ""),
        "strongest_evidence": (
            f"{diagnosis.get('supporting_count', 0)} of {diagnosis.get('total_retained', 0)} retained reviews "
            f"({diagnosis.get('pct_of_retained', 0)}% overall; {diagnosis.get('pct_of_negative_mixed', 0)}% of Negative/Mixed reviews) "
            "cite post-purchase fulfilment, refund, return/pickup, or support breakdowns."
        ),
        "root_cause_hypothesis": diagnosis.get("root_cause_hypothesis", ""),
        "recommended_solution": strategy_pack["strategy"]["name"],
        "expected_business_impact": (
            "Fixing post-purchase trust and launching 60-minute 'Try & Swap' in 3 dense cities gives Gen Z shoppers "
            "a compelling apparel-native reason to open Snitch directly, lifting direct fast-delivery share from 15% to 40% "
            "within ₹30 Cr without a discount war."
        ),
        "primary_metric": "Snitch-owned fast-delivery order share: 15% → 40% in 12 months.",
        "guardrail_metric": "Total fast-delivery orders (Snitch Now + Blinkit/Zepto/Instamart) must not decline.",
        "assumptions_and_questions": [
            "Assumption: Fixing post-purchase trust removes the primary barrier to direct repeat orders.",
            "Unanswered Question 1: What % of Blinkit/Zepto Snitch buyers are already Snitch app users?",
            "Unanswered Question 2: What is the exact unit-economics cost of a 60-min Try & Swap rider loop per order?",
            "Unanswered Question 3: Which 250 SKUs drive 80% of fast-delivery demand in Bengaluru, Mumbai, and Delhi?",
        ],
    }
