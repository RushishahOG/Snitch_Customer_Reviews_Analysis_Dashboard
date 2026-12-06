"""Export utilities for CSV, Excel, Markdown, and Executive PDF reports."""

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import EXPORTS_DIR, PROCESSED_DATA_DIR, REPORTS_DIR

logger = logging.getLogger(__name__)


def export_all_datasets(
    cleaned_df: pd.DataFrame,
    quality_report: dict[str, Any],
    sentiment_summary: dict[str, Any],
    aspect_mentions_df: pd.DataFrame,
    aspect_summary_df: pd.DataFrame,
    pos_themes_df: pd.DataFrame,
    neg_problems_df: pd.DataFrame,
    topics_df: pd.DataFrame,
    root_cause_df: pd.DataFrame,
    journey_df: pd.DataFrame,
    prio_df: pd.DataFrame,
    diagnosis: dict[str, Any],
    strategy_pack: dict[str, Any],
    kpis: list[dict[str, Any]],
    verdict: dict[str, Any],
) -> dict[str, Path]:
    """Generate all required CSV, Excel, JSON, Markdown, and PDF deliverables."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    paths: dict[str, Path] = {}

    # 1. Cleaned review dataset (CSV + Excel)
    cleaned_csv = PROCESSED_DATA_DIR / "snitch_cleaned_reviews.csv"
    cleaned_xlsx = EXPORTS_DIR / "snitch_cleaned_reviews.xlsx"
    cleaned_df.to_csv(cleaned_csv, index=False, encoding="utf-8-sig")
    cleaned_df.to_excel(cleaned_xlsx, index=False, engine="openpyxl")
    paths["cleaned_csv"] = cleaned_csv
    paths["cleaned_xlsx"] = cleaned_xlsx

    # 2. Review-level sentiment classification
    sent_csv = EXPORTS_DIR / "review_sentiment_classification.csv"
    sent_cols = [
        "review_id", "source", "review_text", "normalized_text", "detected_language",
        "preprocessing_status", "sentiment", "sentiment_confidence", "compound_score",
    ]
    cleaned_df[sent_cols].to_csv(sent_csv, index=False, encoding="utf-8-sig")
    paths["sentiment_csv"] = sent_csv

    # 3. Aspect-based sentiment datasets
    asp_mentions_csv = EXPORTS_DIR / "aspect_sentiment_mentions.csv"
    asp_summary_csv = EXPORTS_DIR / "aspect_sentiment_summary.csv"
    aspect_mentions_df.to_csv(asp_mentions_csv, index=False, encoding="utf-8-sig")
    aspect_summary_df.to_csv(asp_summary_csv, index=False, encoding="utf-8-sig")
    paths["aspect_mentions_csv"] = asp_mentions_csv
    paths["aspect_summary_csv"] = asp_summary_csv

    # 4 & 5 & 6. Positive, Negative/Complaint, and Topic datasets
    pos_csv = EXPORTS_DIR / "positive_themes.csv"
    neg_csv = EXPORTS_DIR / "negative_complaints_ranked.csv"
    topics_csv = EXPORTS_DIR / "topic_clusters.csv"
    pos_themes_df.to_csv(pos_csv, index=False, encoding="utf-8-sig")
    neg_problems_df.to_csv(neg_csv, index=False, encoding="utf-8-sig")
    topics_df.to_csv(topics_csv, index=False, encoding="utf-8-sig")
    paths["positive_themes_csv"] = pos_csv
    paths["negative_complaints_csv"] = neg_csv
    paths["topics_csv"] = topics_csv

    # 7. Root-cause analysis matrix
    rc_csv = EXPORTS_DIR / "root_cause_analysis_matrix.csv"
    root_cause_df.to_csv(rc_csv, index=False, encoding="utf-8-sig")
    paths["root_cause_csv"] = rc_csv

    # 8. Customer journey analysis
    journey_csv = EXPORTS_DIR / "customer_journey_analysis.csv"
    journey_df.to_csv(journey_csv, index=False, encoding="utf-8-sig")
    paths["journey_csv"] = journey_csv

    # 9. Prioritization + Strategy JSON
    prio_csv = EXPORTS_DIR / "prioritization_matrix.csv"
    prio_df.to_csv(prio_csv, index=False, encoding="utf-8-sig")
    paths["prioritization_csv"] = prio_csv

    strategy_json = EXPORTS_DIR / "snitch_now_strategy_package.json"
    strategy_json.write_text(
        json.dumps(
            {
                "quality_report": quality_report,
                "sentiment_summary": sentiment_summary,
                "diagnosis": diagnosis,
                "strategy_pack": strategy_pack,
                "kpis": kpis,
                "final_verdict": verdict,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    paths["strategy_json"] = strategy_json

    # 10. Complete Markdown analysis report
    md_path = REPORTS_DIR / "snitch_complete_analysis_report.md"
    _write_markdown_report(
        md_path, quality_report, sentiment_summary, pos_themes_df,
        neg_problems_df, root_cause_df, journey_df, diagnosis, strategy_pack, kpis, verdict,
    )
    paths["markdown_report"] = md_path

    # 11. Executive PDF report with Matplotlib charts
    pdf_path = REPORTS_DIR / "snitch_executive_insights_report.pdf"
    _write_executive_pdf(
        pdf_path, cleaned_df, quality_report, sentiment_summary,
        pos_themes_df, neg_problems_df, diagnosis, strategy_pack, verdict,
    )
    paths["pdf_report"] = pdf_path

    logger.info("Exported %d deliverables.", len(paths))
    return paths


def _write_markdown_report(
    md_path: Path,
    quality: dict[str, Any],
    sentiment: dict[str, Any],
    pos_df: pd.DataFrame,
    neg_df: pd.DataFrame,
    rc_df: pd.DataFrame,
    journey_df: pd.DataFrame,
    diagnosis: dict[str, Any],
    strategy_pack: dict[str, Any],
    kpis: list[dict[str, Any]],
    verdict: dict[str, Any],
) -> None:
    lines = [
        "# SNITCH Customer Intelligence, Root-Cause Analysis & Snitch Now Strategy Report",
        "",
        "## 1. Data Quality Summary",
        f"- **Total reviews received:** {quality['total_reviews_received']}",
        f"- **Reviews retained for analysis:** {quality['reviews_retained_for_analysis']}",
        f"- **Duplicates excluded:** {quality['duplicate_reviews']} (Exact: {quality['exact_duplicates']}, Near: {quality['near_duplicates']})",
        f"- **Empty/Missing:** {quality['empty_or_missing_reviews']} | **Suspected Spam:** {quality['suspected_spam']}",
        f"- **Source distribution (retained):** {quality['source_distribution_retained']}",
        "",
        "## 2. Sentiment Distribution",
        f"- **Breakdown:** {sentiment['distribution']}",
        f"- **Positive-to-Negative Ratio:** {sentiment['positive_to_negative_ratio']}",
        f"- **Mean Confidence:** {sentiment['mean_confidence']}",
        "",
        "## 3. What Customers Love About SNITCH",
    ]
    for _, r in pos_df.iterrows():
        lines.append(f"- **{r['theme']}**: {r['positive_review_count']} reviews ({r['pct_of_total_reviews']}% of retained) — {r['strategic_note']}")

    lines.extend(["", "## 4. What Customers Are Unhappy About (Ranked by Severity)"])
    for _, r in neg_df.iterrows():
        lines.append(f"- **[{r['severity']}] {r['problem']}**: {r['complaint_count']} complaints ({r['pct_of_total_reviews']}% of retained) — {r['customer_impact']}")

    lines.extend(["", "## 5. Root-Cause Hypotheses"])
    for _, r in rc_df.iterrows():
        lines.append(f"- **{r['problem_category']}** ({r['complaint_count']} reviews): {r['root_cause_hypothesis']} *(Validation needed: {r['validation_needed']})*")

    lines.extend([
        "",
        f"## 6. {diagnosis.get('title', 'Core Gap')}",
        f"- **Primary Problem:** {diagnosis.get('primary_problem')}",
        f"- **Supporting Evidence:** {diagnosis.get('supporting_count')}/{diagnosis.get('total_retained')} ({diagnosis.get('pct_of_retained')}%)",
        f"- **Root-Cause Hypothesis:** {diagnosis.get('root_cause_hypothesis')}",
        "",
        "## 7. Recommended Snitch Now Strategy",
        f"- **Strategy:** {strategy_pack['strategy']['name']}",
        f"- **Value Proposition:** {strategy_pack['strategy']['core_value_prop']}",
        "",
        f"## 8. {verdict['title']}",
        f"- **Core Problem:** {verdict['core_problem']}",
        f"- **Strongest Evidence:** {verdict['strongest_evidence']}",
        f"- **Recommended Solution:** {verdict['recommended_solution']}",
        f"- **Primary Metric:** {verdict['primary_metric']}",
        f"- **Guardrail Metric:** {verdict['guardrail_metric']}",
    ])
    md_path.write_text("\n".join(lines), encoding="utf-8")


def _write_executive_pdf(
    pdf_path: Path,
    cleaned_df: pd.DataFrame,
    quality: dict[str, Any],
    sentiment: dict[str, Any],
    pos_df: pd.DataFrame,
    neg_df: pd.DataFrame,
    diagnosis: dict[str, Any],
    strategy_pack: dict[str, Any],
    verdict: dict[str, Any],
) -> None:
    retained = cleaned_df[cleaned_df["is_retained"]]

    # Generate 2 clean charts as temporary PNGs in REPORTS_DIR
    sent_png = REPORTS_DIR / "_tmp_sentiment.png"
    prob_png = REPORTS_DIR / "_tmp_problems.png"

    fig, ax = plt.subplots(figsize=(5.5, 3.0))
    s_counts = retained["sentiment"].value_counts()
    colors_map = {"Positive": "#10B981", "Negative": "#EF4444", "Mixed": "#F59E0B", "Neutral": "#64748B"}
    bar_colors = [colors_map.get(k, "#64748B") for k in s_counts.index]
    ax.bar(s_counts.index, s_counts.values, color=bar_colors)
    ax.set_title("SNITCH Review Sentiment Distribution")
    ax.set_ylabel("Reviews")
    for idx, val in enumerate(s_counts.values):
        ax.text(idx, val + 0.5, str(val), ha="center", fontsize=9)
    plt.tight_layout()
    fig.savefig(sent_png, dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    top_neg = neg_df.sort_values("complaint_count", ascending=True).tail(6)
    ax.barh(top_neg["problem"], top_neg["complaint_count"], color="#DC2626")
    ax.set_title("Top Customer Pain Points (Complaint Count)")
    ax.set_xlabel("Reviews")
    plt.tight_layout()
    fig.savefig(prob_png, dpi=150)
    plt.close(fig)

    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Heading1"], fontSize=16, spaceAfter=10, textColor=colors.HexColor("#0F172A"))
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=6, textColor=colors.HexColor("#1E293B"))
    body_style = ParagraphStyle("BodyCustom", parent=styles["Normal"], fontSize=9.5, leading=13, spaceAfter=6)

    story = [
        Paragraph("SNITCH Customer Intelligence & Snitch Now Strategy Report", title_style),
        Paragraph(
            f"<b>Dataset:</b> {quality['total_reviews_received']} total reviews "
            f"({quality['reviews_retained_for_analysis']} retained; {quality['duplicate_reviews']} duplicates excluded). "
            f"Sources: Trustpilot ({quality['source_distribution_retained'].get('Trustpilot', 0)}), "
            f"MouthShut ({quality['source_distribution_retained'].get('MouthShut', 0)}).",
            body_style,
        ),
        Spacer(1, 6),
        Image(str(sent_png), width=5.2 * inch, height=2.8 * inch),
        Spacer(1, 6),
        Image(str(prob_png), width=6.0 * inch, height=3.0 * inch),
        Paragraph("The One Core Gap SNITCH Must Solve", h2_style),
        Paragraph(f"<b>{diagnosis.get('primary_problem', '')}</b>", body_style),
        Paragraph(
            f"<b>Evidence:</b> {diagnosis.get('supporting_count', 0)}/{diagnosis.get('total_retained', 0)} "
            f"({diagnosis.get('pct_of_retained', 0)}%) retained reviews. {diagnosis.get('why_it_matters', '')}",
            body_style,
        ),
        Paragraph("Supporting Customer Quotations", h2_style),
    ]

    for q in diagnosis.get("quotations", [])[:3]:
        safe_q = q["quote"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        story.append(Paragraph(f"• <b>[{q['review_id']} | {q['source']}]</b> \"{safe_q}\"", body_style))

    story.extend([
        Paragraph("Recommended Snitch Now Product Strategy", h2_style),
        Paragraph(f"<b>{strategy_pack['strategy']['name']}</b>", body_style),
        Paragraph(strategy_pack["strategy"]["core_value_prop"], body_style),
        Paragraph("Indicative 12-Month Budget Allocation (Proposed Estimate: ₹30 Cr)", h2_style),
    ])

    budget_data = [["Allocation Category", "₹ Cr", "Share"]] + [
        [b["category"], f"₹{b['amount_inr_crore']:.1f} Cr", f"{b['share_pct']:.1f}%"]
        for b in strategy_pack["budget"]
    ]
    tbl = Table(budget_data, colWidths=[4.2 * inch, 0.9 * inch, 0.9 * inch])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(tbl)
    story.extend([
        Spacer(1, 8),
        Paragraph(verdict["title"], h2_style),
        Paragraph(f"<b>Primary Metric:</b> {verdict['primary_metric']}<br/><b>Guardrail:</b> {verdict['guardrail_metric']}", body_style),
    ])

    doc.build(story)
    for tmp in (sent_png, prob_png):
        if tmp.exists():
            tmp.unlink()
