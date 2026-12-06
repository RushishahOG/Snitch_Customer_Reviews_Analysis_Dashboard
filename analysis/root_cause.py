"""Module 7: Root-Cause Analysis (5 Whys & Evidence-to-Hypothesis Matrix)."""

from typing import Any
import pandas as pd


ROOT_CAUSE_SPECS: list[dict[str, Any]] = [
    {
        "problem_match": "Missing / Undelivered Orders & Delivery Mismatch",
        "problem_category": "Fulfilment & Last-Mile Integrity",
        "customer_symptom": "Orders marked delivered without receipt, missing items, or wrong product/size delivered.",
        "potential_operational_cause": "Weak delivery OTP/photo verification; warehouse pick-pack scan mismatch; courier handoff sync gaps.",
        "root_cause_hypothesis": "Lack of SKU-level barcode verification at dispatch combined with unverified last-mile delivery closure.",
        "five_whys": [
            "1. Why are customers reporting missing/wrong items? -> Incorrect or incomplete parcels are handed to customers.",
            "2. Why are incorrect parcels dispatched? -> Warehouse/dark-store picking relies on manual checks without mandatory scan-to-pack validation.",
            "3. Why are orders marked delivered without receipt? -> Courier partner status webhooks mark delivery without customer OTP/photo proof.",
            "4. Why isn't this caught before escalation? -> No real-time reconciliation between carrier POD (Proof of Delivery) and Snitch order state.",
            "5. Root Hypothesis -> Fragmented OMS-to-3PL verification & lack of closed-loop POD controls.",
        ],
        "business_impact": "Immediate trust collapse, chargebacks/refunds, high support cost, zero repeat purchase on direct channel.",
        "confidence_level": "High (Symptom Observed) / Medium (Internal Cause Hypothesis)",
        "validation_needed": "OMS pick-pack error logs, 3PL POD/OTP audit, and SKU-level mismatch rate by dark store/hub.",
    },
    {
        "problem_match": "Refund Delays & Store Credit / Wallet Friction",
        "problem_category": "Reverse Logistics & Refund Settlement",
        "customer_symptom": "Delayed refunds after return pickup or forced store-credit/wallet lock-in instead of original payment mode.",
        "potential_operational_cause": "Manual QC gate before refund trigger; asynchronous payment gateway settlement; default wallet-refund policy.",
        "root_cause_hypothesis": "Refunds are gated on slow central-warehouse QC rather than instant pickup-verified triggers, creating perceived financial lock-in.",
        "five_whys": [
            "1. Why do customers complain about refunds? -> Money is not returned promptly after returning an item.",
            "2. Why is refund issuance delayed? -> Refund is triggered only after physical item reaches central warehouse and passes manual QC.",
            "3. Why does that take days/weeks? -> Reverse logistics consolidation + manual QC backlog.",
            "4. Why are customers frustrated by wallet credits? -> Store-credit defaults trap customer cash when they already lost trust.",
            "5. Root Hypothesis -> Risk-averse, warehouse-gated refund workflow optimized for fraud prevention at the expense of customer trust.",
        ],
        "business_impact": "Acute financial dissatisfaction; customers hesitate to prepay on Snitch's own app vs trusted quick-commerce apps.",
        "confidence_level": "High (Symptom Observed) / Medium (Internal Cause Hypothesis)",
        "validation_needed": "Median refund TAT (pickup-to-credit), % refunds routed to wallet vs source, and return QC rejection logs.",
    },
    {
        "problem_match": "Unresponsive Customer Support & Unresolved Complaints",
        "problem_category": "Post-Purchase Support & Escalation",
        "customer_symptom": "No human reply, repetitive bot loops, and unresolved tickets for delivery/refund issues.",
        "potential_operational_cause": "Under-resourced Tier-1 support; rigid chatbot deflection without escalation SLA; disconnected OMS ticket context.",
        "root_cause_hypothesis": "Automated support bots deflect high-urgency order exceptions (missing items/refunds) without SLA-backed human handoff.",
        "five_whys": [
            "1. Why do customers feel ghosted? -> Queries receive generic bot replies or go unanswered.",
            "2. Why aren't tickets resolved quickly? -> Agents lack unified visibility or authority to trigger instant replacements/refunds.",
            "3. Why is ticket volume overwhelming support? -> Upstream fulfilment, sizing, and refund delays generate avoidableWISMO/WISMR tickets.",
            "4. Why does the bot fail? -> Scripted flows cannot handle multi-item exceptions or POD disputes.",
            "5. Root Hypothesis -> High upstream defect rate + bot-first deflection without exception-based escalation.",
        ],
        "business_impact": "Minor fulfilment hiccups turn into public 1-star Trustpilot/MouthShut reviews and permanent churn.",
        "confidence_level": "High (Symptom Observed) / Medium (Internal Cause Hypothesis)",
        "validation_needed": "Ticket volume by category, first-response time (FRT), bot containment vs CSAT, and repeat-contact rate.",
    },
    {
        "problem_match": "Return & Reverse-Pickup Failures",
        "problem_category": "Apparel Returns & Exchange Loop",
        "customer_symptom": "Failed/delayed reverse pickups and slow size exchanges.",
        "potential_operational_cause": "3PL reverse-pickup scheduling gaps; lack of instant-exchange dispatch on pickup.",
        "root_cause_hypothesis": "Sequential return-then-ship exchange flow creates multi-day turnaround, making apparel sizing mistakes painful.",
        "five_whys": [
            "1. Why are exchanges/returns painful? -> Pickups are delayed or rescheduled repeatedly.",
            "2. Why do pickups fail? -> Reverse logistics is deprioritized by 3PLs compared to forward deliveries.",
            "3. Why does an exchange take so long? -> New size isn't dispatched until old item is picked up and inspected.",
            "4. Why are returns so frequent? -> Size/fit inconsistency and fabric expectations.",
            "5. Root Hypothesis -> Non-integrated reverse-pickup SLA and lack of doorstep instant-swap capability.",
        ],
        "business_impact": "Directly threatens Snitch Now: if a 60-minute order has the wrong fit, a 5-day exchange destroys the fast-delivery value prop.",
        "confidence_level": "High (Symptom Observed) / Medium (Internal Cause Hypothesis)",
        "validation_needed": "Reverse-pickup first-attempt success rate, exchange TAT, and return reason codes.",
    },
    {
        "problem_match": "Size Accuracy & Fit Mismatches",
        "problem_category": "Catalog Sizing & Tiny Rack Readiness",
        "customer_symptom": "Received garment does not match expected fit/size chart; fabric differs from photos.",
        "potential_operational_cause": "Inconsistent vendor/garment-level grading; generic size charts; studio-lit product imagery.",
        "root_cause_hypothesis": "Lack of garment-specific fit telemetry and standardized QC tolerances across fast-fashion suppliers.",
        "five_whys": [
            "1. Why do customers receive ill-fitting clothes? -> Actual garment measurements vary from customer expectations.",
            "2. Why do expectations mismatch? -> A single generic size chart is used across multiple silhouettes (oversized, slim, boxy).",
            "3. Why does sizing vary across batches? -> Multi-vendor fast-fashion sourcing with loose tolerance bands.",
            "4. Why is this critical for Snitch Now? -> Micro-dark-stores hold shallow size depth ('Tiny Rack').",
            "5. Root Hypothesis -> Insufficient garment-level fit guidance + vendor sizing variance.",
        ],
        "business_impact": "Drives avoidable returns and stock-outs of popular sizes in dark stores ('Tiny Rack' problem).",
        "confidence_level": "Medium (Symptom Observed) / Medium (Internal Cause Hypothesis)",
        "validation_needed": "Return rate by SKU/vendor, size-exchange matrix (e.g., M->L), and dark-store size-level stockout logs.",
    },
]


def build_root_cause_matrix(problems_df: pd.DataFrame) -> pd.DataFrame:
    """Link observed negative problems to 5-Whys root-cause hypotheses and validation needs."""
    rows: list[dict[str, Any]] = []
    for spec in ROOT_CAUSE_SPECS:
        match_row = problems_df[problems_df["problem"] == spec["problem_match"]]
        if match_row.empty:
            continue
        r = match_row.iloc[0]
        rows.append(
            {
                "problem_category": spec["problem_category"],
                "observed_problem": spec["problem_match"],
                "complaint_count": int(r["complaint_count"]),
                "severity": r["severity"],
                "customer_symptom": spec["customer_symptom"],
                "supporting_review_ids": r["supporting_review_ids"],
                "evidence_quotations": r["representative_quotations"],
                "potential_operational_cause": spec["potential_operational_cause"],
                "root_cause_hypothesis": spec["root_cause_hypothesis"],
                "five_whys": "\n".join(spec["five_whys"]),
                "business_impact": spec["business_impact"],
                "confidence_level": spec["confidence_level"],
                "validation_needed": spec["validation_needed"],
            }
        )
    return pd.DataFrame(rows)
