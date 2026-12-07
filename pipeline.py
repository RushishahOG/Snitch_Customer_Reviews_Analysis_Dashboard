"""End-to-end reproducible analytical pipeline & Parquet fast-load store for SnitchScope."""

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from config import (
    LOGS_DIR,
    PROCESSED_DATA_DIR,
    RAW_REVIEWS_XLS,
    RAW_REVIEWS_XLSX,
    REPORTS_DIR,
    ensure_directories,
)

logger = logging.getLogger(__name__)

STORE_DIR = PROCESSED_DATA_DIR / "store"
META_FILE = STORE_DIR / "dashboard_meta.json"

PARQUET_TABLES = (
    "cleaned_df",
    "aspect_mentions_df",
    "aspect_summary_df",
    "pos_themes_df",
    "neg_problems_df",
    "topics_df",
    "root_cause_df",
    "journey_df",
    "prio_df",
)


def setup_logging() -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(LOGS_DIR / "pipeline.log", encoding="utf-8"),
        ],
    )


def _raw_dataset_hash() -> str:
    """Compute SHA-256 of the raw workbook for cache invalidation."""
    target = RAW_REVIEWS_XLS if RAW_REVIEWS_XLS.exists() else RAW_REVIEWS_XLSX
    if not target.exists():
        return ""
    h = hashlib.sha256()
    with target.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _save_fast_store(payload: dict[str, Any], raw_hash: str) -> None:
    """Persist processed DataFrames as Parquet and metadata as JSON for instant startup."""
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    for key in PARQUET_TABLES:
        df = payload.get(key)
        if isinstance(df, pd.DataFrame):
            df.to_parquet(STORE_DIR / f"{key}.parquet", index=False, engine="pyarrow")

    meta = {
        "raw_hash": raw_hash,
        "quality_report": payload["quality_report"],
        "sentiment_summary": payload["sentiment_summary"],
        "topic_method_note": payload["topic_method_note"],
        "snitch_now_rel": payload["snitch_now_rel"],
        "diagnosis": payload["diagnosis"],
        "strategy_pack": payload["strategy_pack"],
        "kpis": payload["kpis"],
        "verdict": payload["verdict"],
        "export_paths": {k: str(v) for k, v in payload.get("export_paths", {}).items()},
    }
    META_FILE.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


def load_precomputed_bundle() -> dict[str, Any] | None:
    """Load precomputed Parquet + JSON bundle in <0.1s if valid and up-to-date.

    Avoids importing NLTK, scikit-learn, Matplotlib, ReportLab, or python-docx at startup.
    Returns None if the store is missing, incomplete, or stale.
    """
    if not META_FILE.exists():
        return None
    try:
        meta = json.loads(META_FILE.read_text(encoding="utf-8"))
        current_hash = _raw_dataset_hash()
        if current_hash and meta.get("raw_hash") != current_hash:
            logger.info("Raw dataset hash changed; invalidating precomputed store.")
            return None

        bundle: dict[str, Any] = {
            "quality_report": meta["quality_report"],
            "sentiment_summary": meta["sentiment_summary"],
            "topic_method_note": meta["topic_method_note"],
            "snitch_now_rel": meta["snitch_now_rel"],
            "diagnosis": meta["diagnosis"],
            "strategy_pack": meta["strategy_pack"],
            "kpis": meta["kpis"],
            "verdict": meta["verdict"],
            "export_paths": {k: Path(v) for k, v in meta.get("export_paths", {}).items()},
        }
        for key in PARQUET_TABLES:
            pq_path = STORE_DIR / f"{key}.parquet"
            if not pq_path.exists():
                return None
            bundle[key] = pd.read_parquet(pq_path, engine="pyarrow")
        return bundle
    except Exception as exc:
        logger.warning("Failed to load precomputed store (%s); falling back to full pipeline.", exc)
        return None


def run_full_pipeline(export_files: bool = True) -> dict[str, Any]:
    """Execute all analytical modules lazily and persist Parquet store + deliverables."""
    # Lazy imports so dashboard startup never pays NLP/PDF/DOCX import cost on cache hit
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

    _save_fast_store(payload, _raw_dataset_hash())
    return payload


if __name__ == "__main__":
    res = run_full_pipeline(export_files=True)
    print("Pipeline completed successfully.")
    print("Quality:", res["quality_report"]["exclusion_explanation"])
    print("Sentiment:", res["sentiment_summary"]["distribution"])
    print("Exports generated:", len(res["export_paths"]))
