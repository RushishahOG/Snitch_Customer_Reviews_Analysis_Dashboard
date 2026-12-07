"""End-to-end reproducible analytical pipeline for SNITCH Customer Intelligence."""

import logging
from typing import Any

from config import LOGS_DIR, ensure_directories
from analysis.aspect_analysis import run_aspect_analysis
from analysis.customer_journey import build_customer_journey
from analysis.preprocessing import run_preprocessing
from analysis.prioritization import build_prioritization_matrix
from analysis.root_cause import build_root_cause_matrix
from analysis.sentiment import run_sentiment_analysis
from analysis.strategy import (
    analyze_snitch_now_relevance,
    build_final_diagnosis,
    build_final_verdict,
    build_kpis,
    build_product_strategy_and_roadmap,
)
from analysis.topic_modeling import (
    build_negative_problems,
    build_positive_themes,
    run_topic_modeling,
)
from utils.data_loader import load_raw_reviews
from utils.export import export_all_datasets
from utils.report_builder import generate_final_analysis_reports


def setup_logging() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(LOGS_DIR / "pipeline.log", encoding="utf-8"),
        ],
    )


def run_full_pipeline(export_files: bool = True) -> dict[str, Any]:
    """Execute all analytical modules and optionally export all deliverables."""
    ensure_directories()
    setup_logging()

    raw_df = load_raw_reviews()
    cleaned_df, quality_report = run_preprocessing(raw_df)
    sentiment_df, sentiment_summary = run_sentiment_analysis(cleaned_df)
    aspect_mentions_df, aspect_summary_df = run_aspect_analysis(sentiment_df)
    pos_themes_df = build_positive_themes(sentiment_df)
    neg_problems_df = build_negative_problems(sentiment_df)
    topics_df, topic_method_note = run_topic_modeling(sentiment_df)
    root_cause_df = build_root_cause_matrix(neg_problems_df)
    journey_df = build_customer_journey(sentiment_df)
    prio_df = build_prioritization_matrix(neg_problems_df)
    snitch_now_rel = analyze_snitch_now_relevance(sentiment_df, neg_problems_df, pos_themes_df)
    diagnosis = build_final_diagnosis(sentiment_df, neg_problems_df)
    strategy_pack = build_product_strategy_and_roadmap()
    kpis = build_kpis()
    verdict = build_final_verdict(diagnosis, strategy_pack)

    export_paths = {}
    if export_files:
        export_paths = export_all_datasets(
            cleaned_df=sentiment_df,
            quality_report=quality_report,
            sentiment_summary=sentiment_summary,
            aspect_mentions_df=aspect_mentions_df,
            aspect_summary_df=aspect_summary_df,
            pos_themes_df=pos_themes_df,
            neg_problems_df=neg_problems_df,
            topics_df=topics_df,
            root_cause_df=root_cause_df,
            journey_df=journey_df,
            prio_df=prio_df,
            diagnosis=diagnosis,
            strategy_pack=strategy_pack,
            kpis=kpis,
            verdict=verdict,
        )

    payload = {
        "raw_df": raw_df,
        "cleaned_df": sentiment_df,
        "quality_report": quality_report,
        "sentiment_summary": sentiment_summary,
        "aspect_mentions_df": aspect_mentions_df,
        "aspect_summary_df": aspect_summary_df,
        "pos_themes_df": pos_themes_df,
        "neg_problems_df": neg_problems_df,
        "topics_df": topics_df,
        "topic_method_note": topic_method_note,
        "root_cause_df": root_cause_df,
        "journey_df": journey_df,
        "prio_df": prio_df,
        "snitch_now_rel": snitch_now_rel,
        "diagnosis": diagnosis,
        "strategy_pack": strategy_pack,
        "kpis": kpis,
        "verdict": verdict,
        "export_paths": export_paths,
    }

    if export_files:
        final_reports = generate_final_analysis_reports(payload)
        payload["export_paths"]["final_docx_report"] = final_reports["docx"]
        payload["export_paths"]["final_pdf_report"] = final_reports["pdf"]

    return payload


if __name__ == "__main__":
    res = run_full_pipeline(export_files=True)
    print("Pipeline completed successfully.")
    print("Quality:", res["quality_report"]["exclusion_explanation"])
    print("Sentiment:", res["sentiment_summary"]["distribution"])
    print("Exports generated:", len(res["export_paths"]))
