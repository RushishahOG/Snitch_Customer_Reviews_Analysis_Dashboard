"""Automated validation tests for the SNITCH Customer Intelligence pipeline."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analysis.sentiment import classify_text_sentiment
from analysis.aspect_analysis import extract_review_aspects
from pipeline import run_full_pipeline


def test_mixed_sentiment_and_multi_aspect_extraction():
    sample = "The shirt looks great, but the fabric quality is poor and the refund process is terrible."
    s_res = classify_text_sentiment(sample)
    assert s_res["sentiment"] == "Mixed"

    aspects = extract_review_aspects(sample, overall_sentiment=s_res["sentiment"])
    asp_map = {a["aspect"]: a["aspect_sentiment"] for a in aspects}
    assert asp_map.get("Product appearance") == "Positive"
    assert asp_map.get("Fabric quality") == "Negative"
    assert asp_map.get("Refunds") == "Negative"


def test_full_pipeline_and_exports():
    res = run_full_pipeline(export_files=True)
    q = res["quality_report"]

    assert q["total_reviews_received"] == 139
    assert q["source_distribution_raw"]["Trustpilot"] == 111
    assert q["source_distribution_raw"]["MouthShut"] == 28
    assert q["reviews_retained_for_analysis"] > 0

    assert not res["aspect_summary_df"].empty
    assert not res["pos_themes_df"].empty
    assert not res["neg_problems_df"].empty
    assert not res["root_cause_df"].empty
    assert len(res["journey_df"]) == 11
    assert not res["prio_df"].empty
    assert res["diagnosis"]["supporting_count"] > 0

    budget_total = sum(b["amount_inr_crore"] for b in res["strategy_pack"]["budget"])
    assert budget_total <= 30.0

    for name, path in res["export_paths"].items():
        assert path.exists(), f"Missing export: {name} -> {path}"
        assert path.stat().st_size > 0, f"Empty export: {name} -> {path}"

    assert "final_docx_report" in res["export_paths"]
    assert "final_pdf_report" in res["export_paths"]
