"""Consulting-grade Word (.docx) and PDF report generator for SnitchScope.

Produces matching McKinsey/BCG/Bain-style reports containing the complete
customer intelligence, root-cause diagnosis, charts, tables, quotations, and
Snitch Now product strategy—without internal technical logs, schemas, or
preprocessing documentation.
"""

from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table as RLTable,
    TableStyle,
)

from analysis.prioritization import SCORING_METHODOLOGY
from config import REPORTS_DIR

# Consulting palette: SNITCH black, crisp white, subtle burnt orange
HEX_ACCENT = "#D95D24"
HEX_DARK = "#141210"
HEX_MUTED = "#5C564E"
HEX_BORDER = "#DFD9D0"
HEX_TINT = "#F8F6F2"
HEX_POS = "#2A9D74"
HEX_NEG = "#D64545"
HEX_MIX = "#D99126"
HEX_NEU = "#7D766D"
HEX_TEAL = "#1F8A81"
HEX_PURPLE = "#6A63D8"

SECTION_TITLES = [
    "1. Executive Summary & Key Findings",
    "2. Sentiment Analysis & Platform Comparison",
    "3. What Customers Love About SNITCH (Positive Insights)",
    "4. Customer Pain Points & Negative Insights",
    "5. Aspect-Based Sentiment Analysis",
    "6. Topic Analysis & Recurring Clusters",
    "7. Root-Cause Analysis & 5 Whys",
    "8. Customer Journey Analysis (11 Stages)",
    "9. Strategic Diagnosis: Snitch Now Challenges",
    "10. Prioritized Opportunities & Recommendations",
    "11. Final Product Strategy, 12-Month Roadmap & Budget",
    "12. KPI Framework & Executive Final Verdict",
]


def _register_pdf_fonts() -> tuple[str, str, str, str]:
    """Register Unicode-compatible TTF fonts (supporting ₹, →, ≥, ≤, •) for ReportLab."""
    win_dir = Path("C:/Windows/Fonts")
    mpl_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"

    if (win_dir / "segoeui.ttf").exists() and (win_dir / "segoeuib.ttf").exists():
        reg = str(win_dir / "segoeui.ttf")
        bold = str(win_dir / "segoeuib.ttf")
        ital = str(win_dir / "segoeuii.ttf") if (win_dir / "segoeuii.ttf").exists() else reg
        bital = str(win_dir / "segoeuibi.ttf") if (win_dir / "segoeuibi.ttf").exists() else bold
        family = "SnitchSans"
    else:
        reg = str(mpl_dir / "DejaVuSans.ttf")
        bold = str(mpl_dir / "DejaVuSans-Bold.ttf")
        ital = str(mpl_dir / "DejaVuSans-Oblique.ttf")
        bital = str(mpl_dir / "DejaVuSans-BoldOblique.ttf")
        family = "SnitchSans"

    if family not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(family, reg))
        pdfmetrics.registerFont(TTFont(f"{family}-Bold", bold))
        pdfmetrics.registerFont(TTFont(f"{family}-Italic", ital))
        pdfmetrics.registerFont(TTFont(f"{family}-BoldItalic", bital))
        pdfmetrics.registerFontFamily(
            family,
            normal=family,
            bold=f"{family}-Bold",
            italic=f"{family}-Italic",
            boldItalic=f"{family}-BoldItalic",
        )
    return family, f"{family}-Bold", f"{family}-Italic", f"{family}-BoldItalic"


def _clean_snippet(text: Any, max_chars: int = 240) -> str:
    """Trim quotation cleanly on a word boundary without cutting mid-word."""
    s = " ".join(str(text).strip().split())
    if len(s) <= max_chars:
        return s
    cut = s[: max_chars - 3].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return f"{cut}..."


def _get_representative_quotes(retained_df: pd.DataFrame) -> dict[str, list[dict[str, str]]]:
    """Select verified, sentiment-accurate representative quotes without misclassifying complaints."""
    out: dict[str, list[dict[str, str]]] = {"Positive": [], "Mixed": [], "Negative": []}

    # Positive: require 0 negative clauses so no complaint appears as positive evidence
    pos_df = retained_df[retained_df["sentiment"] == "Positive"].copy()
    if "neg_clause_count" in pos_df.columns:
        strict_pos = pos_df[pos_df["neg_clause_count"] == 0]
        if not strict_pos.empty:
            pos_df = strict_pos
    pos_df = pos_df.sort_values("compound_score", ascending=False)
    for _, row in pos_df.head(2).iterrows():
        out["Positive"].append(
            {
                "review_id": str(row["review_id"]),
                "source": str(row["source"]),
                "quote": _clean_snippet(row["review_text"], 250),
            }
        )

    # Mixed: both positive and negative clauses present
    mix_df = retained_df[retained_df["sentiment"] == "Mixed"].copy()
    if {"pos_clause_count", "neg_clause_count"}.issubset(mix_df.columns):
        mix_df["balance"] = mix_df[["pos_clause_count", "neg_clause_count"]].min(axis=1)
        mix_df = mix_df.sort_values(["balance", "sentiment_confidence"], ascending=[False, False])
    for _, row in mix_df.head(2).iterrows():
        out["Mixed"].append(
            {
                "review_id": str(row["review_id"]),
                "source": str(row["source"]),
                "quote": _clean_snippet(row["review_text"], 250),
            }
        )

    # Negative: lowest compound score
    neg_df = retained_df[retained_df["sentiment"] == "Negative"].sort_values("compound_score", ascending=True)
    for _, row in neg_df.head(2).iterrows():
        out["Negative"].append(
            {
                "review_id": str(row["review_id"]),
                "source": str(row["source"]),
                "quote": _clean_snippet(row["review_text"], 250),
            }
        )

    return out


def _generate_report_charts(
    retained_df: pd.DataFrame,
    pos_themes_df: pd.DataFrame,
    neg_problems_df: pd.DataFrame,
    aspect_summary_df: pd.DataFrame,
    journey_df: pd.DataFrame,
    prio_df: pd.DataFrame,
    budget: list[dict[str, Any]],
    out_dir: Path,
) -> dict[str, Path]:
    """Render 7 crisp 240-DPI consulting charts with clean typography and zero overlapping labels."""
    out_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.edgecolor": HEX_BORDER,
            "axes.linewidth": 0.8,
            "text.color": HEX_DARK,
        }
    )
    charts: dict[str, Path] = {}

    # 1. Sentiment Donut + 100% Stacked Platform Comparison
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.6, 3.8))
    s_counts = retained_df["sentiment"].value_counts()
    order = [s for s in ("Positive", "Mixed", "Negative", "Neutral") if s in s_counts.index]
    s_colors = {"Positive": HEX_POS, "Mixed": HEX_MIX, "Negative": HEX_NEG, "Neutral": HEX_NEU}
    vals = [int(s_counts[s]) for s in order]
    _, _, autotexts = ax1.pie(
        vals,
        labels=None,
        autopct=lambda p: f"{p:.1f}%" if p >= 4 else "",
        pctdistance=0.81,
        colors=[s_colors[s] for s in order],
        wedgeprops=dict(width=0.35, edgecolor="white", linewidth=2),
    )
    for at in autotexts:
        at.set_fontsize(8.5)
        at.set_color("white")
        at.set_fontweight("bold")
    ax1.text(0, 0.06, str(len(retained_df)), ha="center", va="center", fontsize=18, fontweight="bold", color=HEX_DARK)
    ax1.text(0, -0.18, "reviews", ha="center", va="center", fontsize=9, color=HEX_MUTED)
    ax1.legend(order, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=4, frameon=False, fontsize=8.5)
    ax1.set_title("Overall Sentiment Distribution", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)

    sources = sorted(retained_df["source"].unique().tolist())
    totals = retained_df.groupby("source").size().to_dict()
    x_labels = [f"{s} (n={totals[s]})" for s in sources]
    bottom = np.zeros(len(sources))
    for sent in ("Positive", "Mixed", "Negative", "Neutral"):
        pcts, raw_ns = [], []
        for s in sources:
            c = int(((retained_df["source"] == s) & (retained_df["sentiment"] == sent)).sum())
            pcts.append(c / max(totals[s], 1) * 100.0)
            raw_ns.append(c)
        bars = ax2.bar(x_labels, pcts, bottom=bottom, label=sent, color=s_colors[sent], width=0.46)
        for idx, b in enumerate(bars):
            if pcts[idx] >= 10:
                ax2.text(
                    b.get_x() + b.get_width() / 2,
                    bottom[idx] + pcts[idx] / 2,
                    f"{pcts[idx]:.0f}% ({raw_ns[idx]})",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=8.5,
                    fontweight="bold",
                )
        bottom += np.array(pcts)
    ax2.set_ylim(0, 108)
    ax2.set_ylabel("Share of Reviews (%)", fontsize=9, color=HEX_MUTED)
    ax2.set_title("Platform Comparison (100% Stacked)", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax2.grid(axis="y", color="#ECE7DF", linewidth=0.7)
    ax2.set_axisbelow(True)
    ax2.spines[["top", "right"]].set_visible(False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=4, frameon=False, fontsize=8.5)
    plt.tight_layout()
    p1 = out_dir / "_rep_sentiment.png"
    fig.savefig(p1, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["sentiment"] = p1

    # 2. Positive Themes
    fig, ax = plt.subplots(figsize=(8.8, 3.3))
    pos_ord = pos_themes_df.sort_values("positive_review_count", ascending=True)
    ax.barh(pos_ord["theme"], pos_ord["positive_review_count"], color=HEX_POS, height=0.56)
    for idx, (val, pct) in enumerate(zip(pos_ord["positive_review_count"], pos_ord["pct_of_total_reviews"])):
        ax.text(val + 0.3, idx, f"{int(val)} ({pct:.1f}%)", va="center", fontsize=8.8, fontweight="bold", color=HEX_DARK)
    ax.set_xlim(0, max(int(pos_ord["positive_review_count"].max()), 5) + 4)
    ax.set_xlabel("Supporting Positive Reviews (% of 137 Retained)", fontsize=9, color=HEX_MUTED)
    ax.set_title("What Customers Love: Top Positive Themes", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax.grid(axis="x", color="#ECE7DF", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    p2 = out_dir / "_rep_positives.png"
    fig.savefig(p2, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["positives"] = p2

    # 3. Negative Pain Points
    fig, ax = plt.subplots(figsize=(9.0, 4.0))
    neg_ord = neg_problems_df.sort_values("complaint_count", ascending=True)
    sev_map = {"Critical": HEX_NEG, "High": HEX_ACCENT, "Medium": HEX_MIX, "Low": HEX_POS}
    ax.barh(neg_ord["problem"], neg_ord["complaint_count"], color=[sev_map.get(s, HEX_ACCENT) for s in neg_ord["severity"]], height=0.60)
    for idx, (val, sev) in enumerate(zip(neg_ord["complaint_count"], neg_ord["severity"])):
        ax.text(val + 0.9, idx, f"{int(val)} ({sev})", va="center", fontsize=8.5, fontweight="bold", color=HEX_DARK)
    ax.set_xlim(0, max(int(neg_ord["complaint_count"].max()), 10) + 15)
    ax.set_xlabel("Complaint Count (Overlapping Categories)", fontsize=9, color=HEX_MUTED)
    ax.set_title("Customer Pain Points Ranked by Severity & Volume", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax.grid(axis="x", color="#ECE7DF", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    p3 = out_dir / "_rep_negatives.png"
    fig.savefig(p3, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["negatives"] = p3

    # 4. Top 12 Aspects Stacked Bar
    top_asp = aspect_summary_df.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.0, 4.3))
    y_pos = np.arange(len(top_asp))
    p_vals = top_asp["positive_mentions"].values
    m_vals = top_asp["mixed_mentions"].values
    n_vals = top_asp["negative_mentions"].values
    ax.barh(y_pos, p_vals, label="Positive", color=HEX_POS, height=0.60)
    ax.barh(y_pos, m_vals, left=p_vals, label="Mixed", color=HEX_MIX, height=0.60)
    ax.barh(y_pos, n_vals, left=p_vals + m_vals, label="Negative", color=HEX_NEG, height=0.60)
    for idx, tot in enumerate(p_vals + m_vals + n_vals):
        ax.text(tot + 0.6, idx, str(int(tot)), va="center", fontsize=8.5, color=HEX_MUTED, fontweight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(top_asp["aspect"], fontsize=9)
    ax.set_xlim(0, max(int((p_vals + m_vals + n_vals).max()), 10) + 6)
    ax.set_xlabel("Mentioning Reviews (Each Review Counted Once Per Aspect)", fontsize=9, color=HEX_MUTED)
    ax.set_title("Top 12 Aspects: Positive, Mixed & Negative Mentions", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, frameon=False, fontsize=9)
    ax.grid(axis="x", color="#ECE7DF", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    p4 = out_dir / "_rep_aspects.png"
    fig.savefig(p4, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["aspects"] = p4

    # 5. Customer Journey 11-Stage Horizontal Grouped Bar (avoids diagonal x-axis text!)
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    j_ord = journey_df.iloc[::-1]
    y = np.arange(len(j_ord))
    h = 0.36
    ax.barh(y + h / 2, j_ord["positive_mentions"], height=h, label="Positive", color=HEX_POS)
    ax.barh(y - h / 2, j_ord["negative_mixed_mentions"], height=h, label="Negative / Mixed", color=HEX_NEG)
    ax.set_yticks(y)
    ax.set_yticklabels(j_ord["stage"], fontsize=8.8)
    ax.set_xlabel("Supporting Reviews", fontsize=9, color=HEX_MUTED)
    ax.set_title("11-Stage Customer Journey: Positive Moments vs. Friction", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, frameon=False, fontsize=9)
    ax.grid(axis="x", color="#ECE7DF", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    p5 = out_dir / "_rep_journey.png"
    fig.savefig(p5, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["journey"] = p5

    # 6. Impact vs Effort Scatter with clean non-overlapping labels
    fig, ax = plt.subplots(figsize=(9.0, 4.3))
    cat_cols = {
        "High-Impact Quick Win": HEX_ACCENT,
        "Long-Term Structural Improvement": HEX_TEAL,
        "Requires Additional Research": HEX_PURPLE,
    }
    for cat, grp in prio_df.groupby("category"):
        ax.scatter(
            grp["effort_score"],
            grp["impact_score"],
            s=grp["priority_score"] * 4.5,
            color=cat_cols.get(cat, HEX_NEU),
            alpha=0.88,
            edgecolors="white",
            linewidth=1.3,
            label=cat,
        )
    # Explicit non-overlapping label positions for the 8 problem clusters
    custom_offsets = [
        (10, 8), (10, -14), (10, 4), (10, 6),
        (-12, -16), (10, -4), (-12, 10), (10, 4),
    ]
    for i, (_, r) in enumerate(prio_df.iterrows()):
        dx, dy = custom_offsets[i % len(custom_offsets)]
        lbl = str(r["problem"])[:30] + ("…" if len(str(r["problem"])) > 30 else "")
        ax.annotate(lbl, (r["effort_score"], r["impact_score"]), xytext=(dx, dy), textcoords="offset points", fontsize=8, color=HEX_DARK)
    ax.axvline(3.0, linestyle="--", color="#B8B0A6", linewidth=0.9)
    ax.axhline(4.0, linestyle="--", color="#B8B0A6", linewidth=0.9)
    ax.set_xlim(1.3, 4.8)
    ax.set_ylim(2.5, 5.5)
    ax.set_xlabel("Implementation Effort (1 = Low, 5 = High)", fontsize=9, color=HEX_MUTED)
    ax.set_ylabel("Customer & Snitch Now Impact (1–5)", fontsize=9, color=HEX_MUTED)
    ax.set_title("Prioritization Matrix: Impact vs. Effort", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3, frameon=False, fontsize=8.5)
    ax.grid(True, color="#ECE7DF", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    p6 = out_dir / "_rep_priority.png"
    fig.savefig(p6, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["priority"] = p6

    # 7. Indicative Budget Split
    fig, ax = plt.subplots(figsize=(8.6, 3.2))
    b_labels = [b["category"].split("(")[0].strip() for b in budget]
    b_vals = [b["amount_inr_crore"] for b in budget]
    b_cols = [HEX_ACCENT, HEX_TEAL, HEX_PURPLE, HEX_MIX, HEX_NEU]
    ax.barh(b_labels[::-1], b_vals[::-1], color=b_cols[: len(b_vals)][::-1], height=0.55)
    for idx, v in enumerate(b_vals[::-1]):
        ax.text(v + 0.25, idx, f"Rs. {v:.1f} Cr ({v/30*100:.0f}%)", va="center", fontsize=8.8, fontweight="bold", color=HEX_DARK)
    ax.set_xlim(0, max(b_vals) + 4.0)
    ax.set_xlabel("Proposed Allocation (INR Crore) — Total INR 30.0 Cr", fontsize=9, color=HEX_MUTED)
    ax.set_title("Indicative 12-Month Budget Allocation (Proposed Estimate)", fontsize=11, fontweight="bold", color=HEX_DARK, pad=10)
    ax.grid(axis="x", color="#ECE7DF", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    p7 = out_dir / "_rep_budget.png"
    fig.savefig(p7, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    charts["budget"] = p7

    return charts


# ---------------------------------------------------------------------------
# Word (.docx) Consulting Report Builder
# ---------------------------------------------------------------------------


def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=100, bottom=100, left=130, right=130) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="141210"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="141210"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="DFD9D0"/>'
        '<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _add_docx_header_footer(section) -> None:
    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    hr = hp.add_run("SNITCHSCOPE  |  CUSTOMER INTELLIGENCE & SNITCH NOW STRATEGY")
    hr.font.name = "Segoe UI"
    hr.font.size = Pt(8)
    hr.font.color.rgb = RGBColor(0x5C, 0x56, 0x4E)

    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r1 = p.add_run("SnitchScope Strategy Report   |   Page ")
    r1.font.name = "Segoe UI"
    r1.font.size = Pt(8.5)
    r1.font.color.rgb = RGBColor(0x5C, 0x56, 0x4E)

    fld1 = OxmlElement("w:fldSimple")
    fld1.set(qn("w:instr"), "PAGE")
    p._p.append(fld1)

    r2 = p.add_run(" of ")
    r2.font.name = "Segoe UI"
    r2.font.size = Pt(8.5)
    r2.font.color.rgb = RGBColor(0x5C, 0x56, 0x4E)

    fld2 = OxmlElement("w:fldSimple")
    fld2.set(qn("w:instr"), "NUMPAGES")
    p._p.append(fld2)


def _docx_add_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths_in: list[float] | None = None,
    right_align_cols: set[int] | None = None,
) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    # Repeat header row on page breaks
    trPr = table.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))

    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        cell = hdr_cells[i]
        if col_widths_in:
            cell.width = Inches(col_widths_in[i])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        _set_cell_shading(cell, "141210")
        _set_cell_margins(cell, top=110, bottom=110, left=120, right=120)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        if right_align_cols and i in right_align_cols:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p.add_run(h)
        r.bold = True
        r.font.name = "Segoe UI"
        r.font.size = Pt(8.8)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row_vals in enumerate(rows):
        row_obj = table.rows[r_idx + 1]
        r_trPr = row_obj._tr.get_or_add_trPr()
        r_trPr.append(OxmlElement("w:cantSplit"))
        bg = "F8F6F2" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row_obj.cells[c_idx]
            if col_widths_in:
                cell.width = Inches(col_widths_in[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=90, bottom=90, left=120, right=120)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            if right_align_cols and c_idx in right_align_cols:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            r = p.add_run(str(val))
            r.font.name = "Segoe UI"
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(0x14, 0x12, 0x10)
    doc.add_paragraph()


def _docx_add_quote(doc: Document, meta: str, text: str) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    cell.width = Inches(6.9)
    _set_cell_shading(cell, "F8F6F2")
    _set_cell_margins(cell, top=90, bottom=90, left=160, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        '<w:left w:val="single" w:sz="18" w:space="0" w:color="D95D24"/>'
        '<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
        "</w:tcBorders>"
    )
    tcPr.append(tcBorders)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    rm = p.add_run(meta + "\n")
    rm.bold = True
    rm.font.name = "Segoe UI"
    rm.font.size = Pt(8.5)
    rm.font.color.rgb = RGBColor(0xD9, 0x5D, 0x24)
    rq = p.add_run(f'"{text}"')
    rq.italic = True
    rq.font.name = "Segoe UI"
    rq.font.size = Pt(9.2)
    rq.font.color.rgb = RGBColor(0x2B, 0x27, 0x23)
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(0)
    p_sp.paragraph_format.space_after = Pt(4)


def _docx_h1(doc: Document, title: str) -> None:
    h = doc.add_heading(title, level=1)
    h.paragraph_format.keep_with_next = True
    h.paragraph_format.space_before = Pt(14)
    h.paragraph_format.space_after = Pt(6)
    for r in h.runs:
        r.font.name = "Segoe UI"
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0x14, 0x12, 0x10)


def build_final_docx_report(
    output_path: Path,
    payload: dict[str, Any],
    charts: dict[str, Path],
    toc_pages: dict[str, int] | None = None,
) -> Path:
    """Generate the complete management-consulting-style Word (.docx) report."""
    doc = Document()
    section = doc.sections[0]
    section.different_first_page_header_footer = True
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    _add_docx_header_footer(section)

    normal = doc.styles["Normal"]
    normal.font.name = "Segoe UI"
    normal.font.size = Pt(10)
    normal.font.color.rgb = RGBColor(0x14, 0x12, 0x10)
    normal.paragraph_format.line_spacing = 1.2
    normal.paragraph_format.space_after = Pt(6)

    retained_df = payload["cleaned_df"][payload["cleaned_df"]["is_retained"]]
    quality = payload["quality_report"]
    sent = payload["sentiment_summary"]
    pos_df = payload["pos_themes_df"]
    neg_df = payload["neg_problems_df"]
    asp_df = payload["aspect_summary_df"]
    topics_df = payload["topics_df"]
    rc_df = payload["root_cause_df"]
    journey_df = payload["journey_df"]
    prio_df = payload["prio_df"]
    rel = payload["snitch_now_rel"]
    diag = payload["diagnosis"]
    pack = payload["strategy_pack"]
    kpis = payload["kpis"]
    verdict = payload["verdict"]
    rep_quotes = _get_representative_quotes(retained_df)

    # --- COVER PAGE ---
    p_brand = doc.add_paragraph()
    p_brand.paragraph_format.space_before = Inches(0.9)
    rb = p_brand.add_run("SNITCHSCOPE  |  MANAGEMENT CONSULTING REPORT")
    rb.bold = True
    rb.font.size = Pt(10.5)
    rb.font.color.rgb = RGBColor(0xD9, 0x5D, 0x24)

    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(12)
    p_title.paragraph_format.space_after = Pt(8)
    rt = p_title.add_run("SNITCH Customer Intelligence,\nRoot-Cause Diagnosis & Snitch Now Strategy")
    rt.bold = True
    rt.font.size = Pt(25)
    rt.font.color.rgb = RGBColor(0x14, 0x12, 0x10)

    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_after = Inches(0.3)
    rs = p_sub.add_run(
        "Evidence-backed analysis of Trustpilot and MouthShut customer reviews mapped to "
        "SNITCH's 60-minute fast-delivery growth mandate (15% → 40% direct order share)."
    )
    rs.font.size = Pt(11.5)
    rs.font.color.rgb = RGBColor(0x5C, 0x56, 0x4E)

    _docx_add_table(
        doc,
        ["Engagement Dimension", "Scope & Validated Parameters"],
        [
            ["Brand & Business Unit", "SNITCH — Snitch Now (60-Minute Apparel Delivery)"],
            ["Validated Review Sample", f"{quality['reviews_retained_for_analysis']} customer reviews (Trustpilot n={quality['source_distribution_retained'].get('Trustpilot', 0)}, MouthShut n={quality['source_distribution_retained'].get('MouthShut', 0)})"],
            ["Case-Study Objective (Assumption)", "Increase Snitch-owned fast-delivery order share from 15% to 40% within 12 months"],
            ["Operating Constraints", "₹30 Cr budget cap  |  Maximum 3 cities  |  60-min delivery  |  No deep-discount war  |  Q-commerce partners retained"],
            ["Report Date", datetime.now().strftime("%B %d, %Y")],
        ],
        col_widths_in=[2.2, 4.7],
    )
    p_note = doc.add_paragraph(
        "Analytical Integrity Notice: Every count, table, and quotation in this report traces directly to the validated customer review dataset. "
        "Operational root causes are explicitly distinguished as hypotheses requiring internal audit."
    )
    p_note.runs[0].italic = True
    p_note.runs[0].font.size = Pt(9)
    p_note.runs[0].font.color.rgb = RGBColor(0x5C, 0x56, 0x4E)
    doc.add_page_break()

    # --- TABLE OF CONTENTS ---
    _docx_h1(doc, "Table of Contents")
    toc_rows = [
        [sec, str(toc_pages.get(sec, "—")) if toc_pages else "—"]
        for sec in SECTION_TITLES
    ]
    _docx_add_table(
        doc,
        ["Section", "Page"],
        toc_rows,
        col_widths_in=[6.1, 0.8],
        right_align_cols={1},
    )
    doc.add_page_break()

    # --- SECTION 1 ---
    _docx_h1(doc, SECTION_TITLES[0])
    dist = sent["distribution"]
    doc.add_paragraph(
        f"Analysis of {quality['reviews_retained_for_analysis']} validated SNITCH customer reviews reveals a stark operational divide: "
        "customers genuinely appreciate SNITCH's trendy designs and fabric feel, yet post-purchase execution failures—specifically "
        "unresponsive support, slow reverse pickups, delayed/wallet-locked refunds, and missing deliveries—undermine direct-channel repeat trust."
    )
    _docx_add_table(
        doc,
        ["Executive Metric", "Result", "Analytical Context"],
        [
            ["Validated Reviews", str(quality["reviews_retained_for_analysis"]), f"Trustpilot n={quality['source_distribution_retained'].get('Trustpilot', 0)} | MouthShut n={quality['source_distribution_retained'].get('MouthShut', 0)}"],
            ["Sentiment Distribution", f"Mix {dist.get('Mixed',0)} | Neg {dist.get('Negative',0)} | Pos {dist.get('Positive',0)} | Neu {dist.get('Neutral',0)}", f"Pos:Neg ratio {sent['positive_to_negative_ratio']} | Mean confidence {sent['mean_confidence']}"],
            ["Top Positive Strength", str(pos_df.iloc[0]["theme"]), f"{int(pos_df.iloc[0]['positive_review_count'])} positive reviews ({pos_df.iloc[0]['pct_of_total_reviews']}%)"],
            ["Top Critical Pain Point", str(neg_df.iloc[0]["problem"]), f"{int(neg_df.iloc[0]['complaint_count'])} complaints ({neg_df.iloc[0]['severity']} severity)"],
            ["Core Gap Identified", str(diag["primary_problem"]), f"{diag['supporting_count']}/{diag['total_retained']} reviews ({diag['pct_of_retained']}%)"],
            ["Recommended Strategy", pack["strategy"]["name"], "₹30.0 Cr proposed cap | ≤3 cities | 60-min promise"],
        ],
        col_widths_in=[1.8, 2.5, 2.6],
    )

    # --- SECTION 2 ---
    _docx_h1(doc, SECTION_TITLES[1])
    doc.add_paragraph(
        f"Mixed sentiment ({dist.get('Mixed', 0)} reviews, {round(dist.get('Mixed', 0)/max(quality['reviews_retained_for_analysis'], 1)*100, 1)}%) "
        "is the largest single category, confirming that product appeal and operational friction frequently coexist within the same customer order."
    )
    doc.add_picture(str(charts["sentiment"]), width=Inches(6.8))
    for s_lbl in ("Positive", "Mixed", "Negative"):
        for q in rep_quotes[s_lbl]:
            _docx_add_quote(doc, f"{s_lbl.upper()} EVIDENCE  ·  {q['review_id']}  ·  {q['source']}", q["quote"])
    doc.add_page_break()

    # --- SECTION 3 ---
    _docx_h1(doc, SECTION_TITLES[2])
    doc.add_picture(str(charts["positives"]), width=Inches(6.6))
    _docx_add_table(
        doc,
        ["Positive Theme", "Reviews", "% Total", "Strategic Advantage to Preserve"],
        [
            [r["theme"], str(int(r["positive_review_count"])), f"{r['pct_of_total_reviews']}%", r["strategic_note"]]
            for _, r in pos_df.iterrows()
        ],
        col_widths_in=[1.9, 0.7, 0.7, 3.6],
        right_align_cols={1, 2},
    )

    # --- SECTION 4 ---
    _docx_h1(doc, SECTION_TITLES[3])
    doc.add_paragraph(
        "Problems are ranked by potential customer and financial severity (Critical, High, Medium), not raw frequency alone. "
        "Because one review can cite multiple issues, percentages may sum above 100%."
    )
    doc.add_picture(str(charts["negatives"]), width=Inches(6.7))
    _docx_add_table(
        doc,
        ["Pain Point", "Severity", "Count", "% Total", "Customer Impact"],
        [
            [r["problem"], r["severity"], str(int(r["complaint_count"])), f"{r['pct_of_total_reviews']}%", r["customer_impact"]]
            for _, r in neg_df.iterrows()
        ],
        col_widths_in=[2.1, 0.75, 0.65, 0.7, 2.7],
        right_align_cols={2, 3},
    )
    doc.add_page_break()

    # --- SECTION 5 ---
    _docx_h1(doc, SECTION_TITLES[4])
    doc.add_picture(str(charts["aspects"]), width=Inches(6.7))
    _docx_add_table(
        doc,
        ["Category", "Aspect", "Reviews", "Pos", "Neg", "Mix", "Net Score"],
        [
            [r["category"], r["aspect"], str(int(r["review_count"])), str(int(r["positive_mentions"])), str(int(r["negative_mentions"])), str(int(r["mixed_mentions"])), f"{r['aspect_sentiment_score']:+.2f}"]
            for _, r in asp_df.head(15).iterrows()
        ],
        col_widths_in=[1.4, 1.9, 0.7, 0.6, 0.6, 0.6, 1.1],
        right_align_cols={2, 3, 4, 5, 6},
    )

    # --- SECTION 6 ---
    _docx_h1(doc, SECTION_TITLES[5])
    doc.add_paragraph(
        "Unsupervised clustering independently confirms the split between style/fabric appreciation and post-purchase service/refund failures."
    )
    _docx_add_table(
        doc,
        ["Cluster Label", "Polarity", "Reviews", "Top Keywords", "Business Meaning"],
        [
            [r["business_label"], r["polarity_group"], str(int(r["review_count"])), r["top_keywords"], r["meaning"]]
            for _, r in topics_df.iterrows()
        ],
        col_widths_in=[1.55, 1.15, 0.72, 1.68, 1.80],
        right_align_cols={2},
    )
    doc.add_page_break()

    # --- SECTION 7 ---
    _docx_h1(doc, SECTION_TITLES[6])
    doc.add_paragraph(
        "External customer reviews reveal symptoms rather than internal processes. Below, observed symptoms are paired with "
        "operational root-cause hypotheses and the internal data required for validation."
    )
    _docx_add_table(
        doc,
        ["Problem Category", "Count", "Observed Symptom", "Root-Cause Hypothesis", "Validation Needed"],
        [
            [r["problem_category"], str(int(r["complaint_count"])), r["customer_symptom"], r["root_cause_hypothesis"], r["validation_needed"]]
            for _, r in rc_df.iterrows()
        ],
        col_widths_in=[1.3, 0.55, 1.65, 1.8, 1.6],
        right_align_cols={1},
    )
    for _, r in rc_df.head(3).iterrows():
        p = doc.add_paragraph()
        p.paragraph_format.keep_with_next = True
        p.add_run(f"5 Whys — {r['problem_category']}:").bold = True
        for line in str(r["five_whys"]).split("\n"):
            if line.strip():
                doc.add_paragraph(line.strip(), style="List Bullet")

    # --- SECTION 8 ---
    _docx_h1(doc, SECTION_TITLES[7])
    doc.add_picture(str(charts["journey"]), width=Inches(6.7))
    _docx_add_table(
        doc,
        ["Journey Stage", "Mentions", "Pos", "Neg/Mix", "Evidence", "Snitch Now Opportunity"],
        [
            [r["stage"], str(int(r["total_mentions"])), str(int(r["positive_mentions"])), str(int(r["negative_mixed_mentions"])), r["evidence_strength"], r["improvement_opportunity"]]
            for _, r in journey_df.iterrows()
        ],
        col_widths_in=[1.55, 0.8, 0.5, 0.8, 0.75, 2.5],
        right_align_cols={1, 2, 3},
    )
    doc.add_page_break()

    # --- SECTION 9 ---
    _docx_h1(doc, SECTION_TITLES[8])
    _docx_add_table(
        doc,
        ["Snitch Now Challenge", "Review Evidence & Strategic Assessment"],
        [
            ["A. Rented Customer", f"{rel['rented_customer']['trust_repeat_friction']['total_mentions']} trust/repeat mentions ({rel['rented_customer']['trust_repeat_friction']['pct_of_reviews']}%). {rel['rented_customer']['assessment']}"],
            ["B. Tiny Rack", f"{rel['tiny_rack']['sizing_stock_fit']['total_mentions']} sizing/fit/return mentions ({rel['tiny_rack']['sizing_stock_fit']['pct_of_reviews']}%). {rel['tiny_rack']['assessment']}"],
            ["C. Why Open Snitch?", " | ".join(rel["why_open_snitch"]["hypotheses_to_test"])],
            ["Channel Preference Gap", rel["channel_preference_gap"]["evidence_gap_statement"]],
        ],
        col_widths_in=[1.7, 5.2],
    )
    p_core = doc.add_paragraph()
    p_core.paragraph_format.keep_with_next = True
    p_core.add_run(f"THE ONE CORE GAP SNITCH MUST SOLVE: {diag['primary_problem']}").bold = True
    doc.add_paragraph(diag["why_it_matters"])
    for q in diag.get("quotations", [])[:2]:
        _docx_add_quote(doc, f"CORE GAP EVIDENCE  ·  {q['review_id']}  ·  {q['source']}", q["quote"])

    # --- SECTION 10 ---
    _docx_h1(doc, SECTION_TITLES[9])
    doc.add_paragraph(SCORING_METHODOLOGY)
    doc.add_picture(str(charts["priority"]), width=Inches(6.7))
    _docx_add_table(
        doc,
        ["Pain Point", "Priority", "Severity", "Horizon", "Recommended Action"],
        [
            [r["problem"], f"{r['priority_score']:.1f}", r["severity"], r["category"], r["recommended_action"]]
            for _, r in prio_df.iterrows()
        ],
        col_widths_in=[1.8, 0.65, 0.7, 1.45, 2.3],
        right_align_cols={1},
    )
    doc.add_page_break()

    # --- SECTION 11 ---
    _docx_h1(doc, SECTION_TITLES[10])
    strat = pack["strategy"]
    p_st = doc.add_paragraph()
    p_st.paragraph_format.keep_with_next = True
    p_st.add_run(f"Recommended Strategy: {strat['name']}").bold = True
    doc.add_paragraph(strat["core_value_prop"])
    doc.add_paragraph(f"City Footprint: {strat['city_footprint']}  |  Partner Coexistence: {strat['partner_coexistence']}")

    _docx_add_table(
        doc,
        ["Phase", "Timeline", "Key Initiatives", "Success Criteria"],
        [
            [r["phase"], r["timeline"], r["initiatives"], r["success_criteria"]]
            for r in pack["roadmap"]
        ],
        col_widths_in=[1.5, 0.85, 2.55, 2.0],
    )
    doc.add_picture(str(charts["budget"]), width=Inches(6.5))
    _docx_add_table(
        doc,
        ["Workstream (Proposed Estimate)", "INR Cr", "Share", "Notes"],
        [
            [b["category"], f"₹{b['amount_inr_crore']:.1f} Cr", f"{b['share_pct']:.1f}%", b["notes"]]
            for b in pack["budget"]
        ],
        col_widths_in=[2.3, 0.8, 0.7, 3.1],
        right_align_cols={1, 2},
    )

    # --- SECTION 12 ---
    _docx_h1(doc, SECTION_TITLES[11])
    _docx_add_table(
        doc,
        ["Type", "Metric", "Formula", "Target", "Data Source"],
        [
            [k["type"], k["metric"], str(k["formula"]).replace("_", " "), k["target"], k["data_source"]]
            for k in kpis
        ],
        col_widths_in=[0.95, 1.45, 1.7, 1.2, 1.6],
    )
    p_v = doc.add_paragraph()
    p_v.paragraph_format.keep_with_next = True
    p_v.add_run(verdict["title"]).bold = True
    _docx_add_table(
        doc,
        ["Verdict Dimension", "Executive Summary"],
        [
            ["Core Problem", verdict["core_problem"]],
            ["Strongest Evidence", verdict["strongest_evidence"]],
            ["Root-Cause Hypothesis", verdict["root_cause_hypothesis"]],
            ["Recommended Solution", verdict["recommended_solution"]],
            ["Expected Business Impact", verdict["expected_business_impact"]],
            ["Primary Metric (Assumption)", verdict["primary_metric"]],
            ["Guardrail Metric", verdict["guardrail_metric"]],
        ],
        col_widths_in=[2.0, 4.9],
    )
    p_aq = doc.add_paragraph()
    p_aq.paragraph_format.keep_with_next = True
    p_aq.add_run("Key Assumptions & Unanswered Questions:").bold = True
    for item in verdict["assumptions_and_questions"]:
        doc.add_paragraph(item, style="List Bullet")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


# ---------------------------------------------------------------------------
# PDF Consulting Report Builder (ReportLab with Two-Pass Page X of Y + Dynamic TOC)
# ---------------------------------------------------------------------------


class _NumberedCanvas(rl_canvas.Canvas):
    """Two-pass canvas that renders exact 'Page X of Y' and running headers."""

    def __init__(self, *args, font_name: str = "Helvetica", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []
        self._font_name = font_name

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        page_num = self._pageNumber
        if page_num == 1:
            return
        w, h = A4
        self.saveState()
        # Running header
        self.setFont(self._font_name, 7.8)
        self.setFillColor(colors.HexColor(HEX_MUTED))
        self.drawString(48, h - 34, "SNITCHSCOPE  |  CUSTOMER INTELLIGENCE & SNITCH NOW STRATEGY")
        self.drawRightString(w - 48, h - 34, "CONFIDENTIAL CASE STUDY")
        self.setStrokeColor(colors.HexColor(HEX_BORDER))
        self.setLineWidth(0.5)
        self.line(48, h - 40, w - 48, h - 40)

        # Running footer
        self.line(48, 38, w - 48, 38)
        self.setFont(self._font_name, 8)
        self.drawString(48, 25, "SnitchScope Customer Intelligence & Product Strategy Report")
        self.drawRightString(w - 48, 25, f"Page {page_num} of {total_pages}")
        self.restoreState()


class _ConsultingDocTemplate(SimpleDocTemplate):
    """Tracks section heading page numbers for accurate TOC generation."""

    def __init__(self, *args, toc_tracker: dict[str, int] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.toc_tracker = toc_tracker if toc_tracker is not None else {}

    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and getattr(flowable, "_toc_title", None):
            self.toc_tracker[flowable._toc_title] = self.page


def _rl_table(
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    font_reg: str,
    font_bold: str,
    right_align_cols: set[int] | None = None,
) -> RLTable:
    hdr_style = ParagraphStyle("TblHdr", fontName=font_bold, fontSize=8.5, textColor=colors.white, leading=11)
    hdr_right = ParagraphStyle("TblHdrR", parent=hdr_style, alignment=TA_RIGHT)
    cell_style = ParagraphStyle("TblCell", fontName=font_reg, fontSize=8.3, textColor=colors.HexColor(HEX_DARK), leading=11)
    cell_right = ParagraphStyle("TblCellR", parent=cell_style, alignment=TA_RIGHT)

    data = [
        [Paragraph(xml_escape(str(h)), hdr_right if (right_align_cols and i in right_align_cols) else hdr_style) for i, h in enumerate(headers)]
    ]
    for r in rows:
        data.append(
            [Paragraph(xml_escape(str(v)), cell_right if (right_align_cols and i in right_align_cols) else cell_style) for i, v in enumerate(r)]
        )

    tbl = RLTable(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(HEX_DARK)),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(HEX_TINT)]),
            ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.HexColor(HEX_DARK)),
            ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.HexColor(HEX_DARK)),
            ("LINEBELOW", (0, 1), (-1, -2), 0.35, colors.HexColor(HEX_BORDER)),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ])
    )
    return tbl


def _rl_quote_block(meta: str, quote: str, W: float, font_reg: str, font_bold: str, font_ital: str) -> RLTable:
    meta_st = ParagraphStyle("QMeta", fontName=font_bold, fontSize=8.0, textColor=colors.HexColor(HEX_ACCENT), leading=11, spaceAfter=2)
    q_st = ParagraphStyle("QBody", fontName=font_ital, fontSize=8.8, textColor=colors.HexColor("#2B2723"), leading=12.2)
    content = [[Paragraph(xml_escape(meta), meta_st),], [Paragraph(f'"{xml_escape(quote)}"', q_st)]]
    # Single-cell wrapper for left accent rule + background tint
    inner = [
        Paragraph(xml_escape(meta), meta_st),
        Paragraph(f'"{xml_escape(quote)}"', q_st),
    ]
    tbl = RLTable([[inner]], colWidths=[W])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(HEX_TINT)),
            ("LINEBEFORE", (0, 0), (0, -1), 2.5, colors.HexColor(HEX_ACCENT)),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 11),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ])
    )
    return tbl


def _build_pdf_story(
    payload: dict[str, Any],
    charts: dict[str, Path],
    toc_pages: dict[str, int],
    fonts: tuple[str, str, str, str],
) -> list[Any]:
    font_reg, font_bold, font_ital, _ = fonts
    eyebrow = ParagraphStyle("Eyebrow", fontName=font_bold, fontSize=9.5, textColor=colors.HexColor(HEX_ACCENT), spaceAfter=10)
    title_st = ParagraphStyle("CoverTitle", fontName=font_bold, fontSize=23, leading=28, textColor=colors.HexColor(HEX_DARK), spaceAfter=10)
    sub_st = ParagraphStyle("CoverSub", fontName=font_reg, fontSize=11, leading=15.5, textColor=colors.HexColor(HEX_MUTED), spaceAfter=18)
    h1 = ParagraphStyle("SecH1", fontName=font_bold, fontSize=13.5, leading=17, textColor=colors.HexColor(HEX_DARK), spaceBefore=10, spaceAfter=6, keepWithNext=True)
    h2 = ParagraphStyle("SecH2", fontName=font_bold, fontSize=10.5, leading=14, textColor=colors.HexColor(HEX_DARK), spaceBefore=8, spaceAfter=4, keepWithNext=True)
    body = ParagraphStyle("Body", fontName=font_reg, fontSize=9.2, leading=13.2, textColor=colors.HexColor(HEX_DARK), spaceAfter=6)
    note_st = ParagraphStyle("Note", fontName=font_ital, fontSize=8.5, leading=12, textColor=colors.HexColor(HEX_MUTED), spaceAfter=6)

    retained_df = payload["cleaned_df"][payload["cleaned_df"]["is_retained"]]
    quality = payload["quality_report"]
    sent = payload["sentiment_summary"]
    pos_df = payload["pos_themes_df"]
    neg_df = payload["neg_problems_df"]
    asp_df = payload["aspect_summary_df"]
    topics_df = payload["topics_df"]
    rc_df = payload["root_cause_df"]
    journey_df = payload["journey_df"]
    prio_df = payload["prio_df"]
    rel = payload["snitch_now_rel"]
    diag = payload["diagnosis"]
    pack = payload["strategy_pack"]
    kpis = payload["kpis"]
    verdict = payload["verdict"]
    dist = sent["distribution"]
    rep_quotes = _get_representative_quotes(retained_df)

    W = A4[0] - 96  # 0.67 in left/right margins

    def sec_heading(text: str) -> Paragraph:
        p = Paragraph(xml_escape(text), h1)
        p._toc_title = text
        return p

    story: list[Any] = [
        Spacer(1, 0.7 * inch),
        HRFlowable(width=64, thickness=3, color=colors.HexColor(HEX_ACCENT), spaceAfter=14, hAlign="LEFT"),
        Paragraph("SNITCHSCOPE  |  MANAGEMENT CONSULTING REPORT", eyebrow),
        Paragraph("SNITCH Customer Intelligence,\nRoot-Cause Diagnosis & Snitch Now Strategy", title_st),
        Paragraph(
            "Evidence-backed analysis of Trustpilot and MouthShut customer reviews mapped to SNITCH's "
            "60-minute fast-delivery growth mandate (15% → 40% direct order share).",
            sub_st,
        ),
        _rl_table(
            ["Engagement Dimension", "Scope & Validated Parameters"],
            [
                ["Brand & Initiative", "SNITCH — Snitch Now (60-Minute Apparel Delivery)"],
                ["Validated Sample", f"{quality['reviews_retained_for_analysis']} customer reviews (Trustpilot n={quality['source_distribution_retained'].get('Trustpilot', 0)}, MouthShut n={quality['source_distribution_retained'].get('MouthShut', 0)})"],
                ["Case-Study Objective", "Raise Snitch-owned fast-delivery share from 15% to 40% in 12 months (assumption)"],
                ["Operating Constraints", "₹30 Cr budget cap | Max 3 cities | 60-min promise | No deep-discount war | Partners retained"],
                ["Report Date", datetime.now().strftime("%B %d, %Y")],
            ],
            [W * 0.30, W * 0.70],
            font_reg,
            font_bold,
        ),
        Spacer(1, 16),
        Paragraph(
            "Analytical Integrity Notice: Every count, table, and quotation traces directly to the validated customer review dataset. "
            "Operational root causes are explicitly framed as hypotheses requiring internal audit.",
            note_st,
        ),
        PageBreak(),
    ]

    # Page 2: TOC
    story.append(Paragraph("Table of Contents", h1))
    story.append(HRFlowable(width=W, thickness=0.6, color=colors.HexColor(HEX_BORDER), spaceAfter=10))
    toc_rows = [[sec, str(toc_pages.get(sec, "—"))] for sec in SECTION_TITLES]
    story.append(_rl_table(["Section", "Page"], toc_rows, [W * 0.88, W * 0.12], font_reg, font_bold, right_align_cols={1}))
    story.append(PageBreak())

    # 1. Executive Summary
    story.append(sec_heading(SECTION_TITLES[0]))
    story.append(
        Paragraph(
            f"Analysis of {quality['reviews_retained_for_analysis']} validated SNITCH reviews highlights a clear operational divide: "
            "customers praise SNITCH's trendy designs and fabric feel, while post-purchase execution failures—unresponsive support, "
            "slow reverse pickups, delayed/wallet-locked refunds, and missing deliveries—erode direct-channel repeat trust.",
            body,
        )
    )
    story.append(
        _rl_table(
            ["Executive Metric", "Validated Result", "Analytical Context"],
            [
                ["Validated Reviews", str(quality["reviews_retained_for_analysis"]), f"Trustpilot n={quality['source_distribution_retained'].get('Trustpilot', 0)} | MouthShut n={quality['source_distribution_retained'].get('MouthShut', 0)}"],
                ["Sentiment Split", f"Mix {dist.get('Mixed',0)} | Neg {dist.get('Negative',0)} | Pos {dist.get('Positive',0)} | Neu {dist.get('Neutral',0)}", f"Pos:Neg ratio {sent['positive_to_negative_ratio']} | Mean conf {sent['mean_confidence']}"],
                ["Top Positive Strength", str(pos_df.iloc[0]["theme"]), f"{int(pos_df.iloc[0]['positive_review_count'])} positive reviews ({pos_df.iloc[0]['pct_of_total_reviews']}%)"],
                ["Top Critical Pain Point", str(neg_df.iloc[0]["problem"]), f"{int(neg_df.iloc[0]['complaint_count'])} complaints ({neg_df.iloc[0]['severity']} severity)"],
                ["Core Gap", str(diag["primary_problem"]), f"{diag['supporting_count']}/{diag['total_retained']} ({diag['pct_of_retained']}%)"],
                ["Recommended Strategy", pack["strategy"]["name"], "₹30.0 Cr proposed cap | ≤3 cities | 60-min promise"],
            ],
            [W * 0.24, W * 0.38, W * 0.38],
            font_reg,
            font_bold,
        )
    )
    story.append(Spacer(1, 8))

    # 2. Sentiment Analysis
    story.append(sec_heading(SECTION_TITLES[1]))
    story.append(
        KeepTogether([
            Paragraph(
                f"Mixed sentiment ({dist.get('Mixed', 0)} reviews, {round(dist.get('Mixed', 0)/max(quality['reviews_retained_for_analysis'], 1)*100, 1)}%) "
                "is the largest class, confirming that product appreciation and post-purchase friction frequently occur in the same order.",
                body,
            ),
            RLImage(str(charts["sentiment"]), width=W, height=W * 0.39),
        ])
    )
    story.append(Spacer(1, 6))
    for s_lbl in ("Positive", "Mixed", "Negative"):
        for q in rep_quotes[s_lbl]:
            story.append(
                KeepTogether([
                    _rl_quote_block(f"{s_lbl.upper()} EVIDENCE  ·  {q['review_id']}  ·  {q['source']}", q["quote"], W, font_reg, font_bold, font_ital),
                    Spacer(1, 5),
                ])
            )
    story.append(PageBreak())

    # 3. Positive Insights
    story.append(sec_heading(SECTION_TITLES[2]))
    story.append(KeepTogether([RLImage(str(charts["positives"]), width=W * 0.96, height=W * 0.36), Spacer(1, 6)]))
    story.append(
        _rl_table(
            ["Positive Theme", "Reviews", "% Total", "Strategic Advantage to Preserve"],
            [[r["theme"], str(int(r["positive_review_count"])), f"{r['pct_of_total_reviews']}%", r["strategic_note"]] for _, r in pos_df.iterrows()],
            [W * 0.27, W * 0.10, W * 0.10, W * 0.53],
            font_reg,
            font_bold,
            right_align_cols={1, 2},
        )
    )
    story.append(Spacer(1, 10))

    # 4. Negative Insights
    story.append(sec_heading(SECTION_TITLES[3]))
    story.append(
        KeepTogether([
            Paragraph(
                "Problems are ranked by customer and financial severity (Critical, High, Medium), not raw frequency alone. "
                "Because one review may cite multiple issues, percentages can sum above 100%.",
                body,
            ),
            RLImage(str(charts["negatives"]), width=W * 0.98, height=W * 0.43),
            Spacer(1, 6),
        ])
    )
    story.append(
        _rl_table(
            ["Pain Point", "Severity", "Count", "% Total", "Customer Impact"],
            [[r["problem"], r["severity"], str(int(r["complaint_count"])), f"{r['pct_of_total_reviews']}%", r["customer_impact"]] for _, r in neg_df.iterrows()],
            [W * 0.28, W * 0.11, W * 0.09, W * 0.10, W * 0.42],
            font_reg,
            font_bold,
            right_align_cols={2, 3},
        )
    )
    story.append(PageBreak())

    # 5. Aspects
    story.append(sec_heading(SECTION_TITLES[4]))
    story.append(KeepTogether([RLImage(str(charts["aspects"]), width=W * 0.98, height=W * 0.47), Spacer(1, 6)]))
    story.append(
        _rl_table(
            ["Category", "Aspect", "Reviews", "Pos", "Neg", "Mix", "Net Score"],
            [[r["category"], r["aspect"], str(int(r["review_count"])), str(int(r["positive_mentions"])), str(int(r["negative_mentions"])), str(int(r["mixed_mentions"])), f"{r['aspect_sentiment_score']:+.2f}"] for _, r in asp_df.head(15).iterrows()],
            [W * 0.21, W * 0.26, W * 0.10, W * 0.09, W * 0.09, W * 0.09, W * 0.16],
            font_reg,
            font_bold,
            right_align_cols={2, 3, 4, 5, 6},
        )
    )
    story.append(PageBreak())

    # 6. Topics
    story.append(sec_heading(SECTION_TITLES[5]))
    story.append(
        Paragraph(
            "Unsupervised TF-IDF + K-Means clustering independently confirms the split between style/fabric appreciation and post-purchase service/refund failures.",
            body,
        )
    )
    story.append(
        _rl_table(
            ["Cluster Label", "Polarity", "Reviews", "Top Keywords", "Business Meaning"],
            [[r["business_label"], r["polarity_group"], str(int(r["review_count"])), r["top_keywords"], r["meaning"]] for _, r in topics_df.iterrows()],
            [W * 0.22, W * 0.16, W * 0.105, W * 0.235, W * 0.28],
            font_reg,
            font_bold,
            right_align_cols={2},
        )
    )
    story.append(PageBreak())

    # 7. Root Cause
    story.append(sec_heading(SECTION_TITLES[6]))
    story.append(
        Paragraph(
            "External customer reviews reveal symptoms rather than internal processes. Below, observed symptoms are paired with "
            "operational root-cause hypotheses and the internal data required for validation.",
            body,
        )
    )
    story.append(
        _rl_table(
            ["Problem Category", "Count", "Observed Symptom", "Root-Cause Hypothesis", "Validation Needed"],
            [[r["problem_category"], str(int(r["complaint_count"])), r["customer_symptom"], r["root_cause_hypothesis"], r["validation_needed"]] for _, r in rc_df.iterrows()],
            [W * 0.18, W * 0.08, W * 0.24, W * 0.26, W * 0.24],
            font_reg,
            font_bold,
            right_align_cols={1},
        )
    )
    story.append(PageBreak())

    # 8. Journey
    story.append(sec_heading(SECTION_TITLES[7]))
    story.append(KeepTogether([RLImage(str(charts["journey"]), width=W * 0.98, height=W * 0.44), Spacer(1, 6)]))
    story.append(
        _rl_table(
            ["Journey Stage", "Mentions", "Pos", "Neg/Mix", "Evidence", "Snitch Now Opportunity"],
            [[r["stage"], str(int(r["total_mentions"])), str(int(r["positive_mentions"])), str(int(r["negative_mixed_mentions"])), r["evidence_strength"], r["improvement_opportunity"]] for _, r in journey_df.iterrows()],
            [W * 0.22, W * 0.11, W * 0.07, W * 0.11, W * 0.11, W * 0.38],
            font_reg,
            font_bold,
            right_align_cols={1, 2, 3},
        )
    )
    story.append(PageBreak())

    # 9. Strategic Diagnosis
    story.append(sec_heading(SECTION_TITLES[8]))
    story.append(
        _rl_table(
            ["Snitch Now Challenge", "Review Evidence & Strategic Assessment"],
            [
                ["A. Rented Customer", f"{rel['rented_customer']['trust_repeat_friction']['total_mentions']} trust/repeat mentions ({rel['rented_customer']['trust_repeat_friction']['pct_of_reviews']}%). {rel['rented_customer']['assessment']}"],
                ["B. Tiny Rack", f"{rel['tiny_rack']['sizing_stock_fit']['total_mentions']} sizing/fit/return mentions ({rel['tiny_rack']['sizing_stock_fit']['pct_of_reviews']}%). {rel['tiny_rack']['assessment']}"],
                ["C. Why Open Snitch?", " | ".join(rel["why_open_snitch"]["hypotheses_to_test"])],
                ["Channel Preference Gap", rel["channel_preference_gap"]["evidence_gap_statement"]],
            ],
            [W * 0.25, W * 0.75],
            font_reg,
            font_bold,
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"THE ONE CORE GAP SNITCH MUST SOLVE: {xml_escape(diag['primary_problem'])}", h2))
    story.append(Paragraph(xml_escape(diag["why_it_matters"]), body))
    for q in diag.get("quotations", [])[:2]:
        story.append(KeepTogether([_rl_quote_block(f"CORE GAP EVIDENCE  ·  {q['review_id']}  ·  {q['source']}", _clean_snippet(q["quote"], 230), W, font_reg, font_bold, font_ital), Spacer(1, 5)]))
    story.append(PageBreak())

    # 10. Prioritization
    story.append(sec_heading(SECTION_TITLES[9]))
    story.append(KeepTogether([Paragraph(xml_escape(SCORING_METHODOLOGY), body), RLImage(str(charts["priority"]), width=W * 0.98, height=W * 0.45), Spacer(1, 6)]))
    story.append(
        _rl_table(
            ["Pain Point", "Priority", "Severity", "Horizon", "Recommended Action"],
            [[r["problem"], f"{r['priority_score']:.1f}", r["severity"], r["category"], r["recommended_action"]] for _, r in prio_df.iterrows()],
            [W * 0.25, W * 0.09, W * 0.10, W * 0.21, W * 0.35],
            font_reg,
            font_bold,
            right_align_cols={1},
        )
    )
    story.append(PageBreak())

    # 11. Strategy, Roadmap & Budget
    story.append(sec_heading(SECTION_TITLES[10]))
    strat = pack["strategy"]
    story.append(Paragraph(f"Recommended Strategy: {xml_escape(strat['name'])}", h2))
    story.append(Paragraph(xml_escape(strat["core_value_prop"]), body))
    story.append(Paragraph(f"City Footprint: {xml_escape(strat['city_footprint'])}  |  Partner Coexistence: {xml_escape(strat['partner_coexistence'])}", body))
    story.append(
        _rl_table(
            ["Phase", "Timeline", "Key Initiatives", "Success Criteria"],
            [[r["phase"], r["timeline"], r["initiatives"], r["success_criteria"]] for r in pack["roadmap"]],
            [W * 0.22, W * 0.12, W * 0.36, W * 0.30],
            font_reg,
            font_bold,
        )
    )
    story.append(PageBreak())
    story.append(
        KeepTogether([
            Paragraph("Indicative 12-Month Budget Allocation (Proposed Estimate — ₹30.0 Cr)", h2),
            RLImage(str(charts["budget"]), width=W * 0.94, height=W * 0.35),
            Spacer(1, 6),
            _rl_table(
                ["Workstream (Proposed Estimate)", "INR Cr", "Share", "Notes"],
                [[b["category"], f"₹{b['amount_inr_crore']:.1f} Cr", f"{b['share_pct']:.1f}%", b["notes"]] for b in pack["budget"]],
                [W * 0.33, W * 0.11, W * 0.09, W * 0.47],
                font_reg,
                font_bold,
                right_align_cols={1, 2},
            ),
        ])
    )
    story.append(PageBreak())

    # 12. KPIs & Final Verdict
    story.append(sec_heading(SECTION_TITLES[11]))
    story.append(
        _rl_table(
            ["Type", "Metric", "Formula", "Target", "Data Source"],
            [[k["type"], k["metric"], str(k["formula"]).replace("_", " "), k["target"], k["data_source"]] for k in kpis],
            [W * 0.14, W * 0.21, W * 0.25, W * 0.17, W * 0.23],
            font_reg,
            font_bold,
        )
    )
    story.append(Spacer(1, 8))
    story.append(Paragraph(xml_escape(verdict["title"]), h2))
    story.append(
        _rl_table(
            ["Verdict Dimension", "Executive Summary"],
            [
                ["Core Problem", verdict["core_problem"]],
                ["Strongest Evidence", verdict["strongest_evidence"]],
                ["Root-Cause Hypothesis", verdict["root_cause_hypothesis"]],
                ["Recommended Solution", verdict["recommended_solution"]],
                ["Expected Business Impact", verdict["expected_business_impact"]],
                ["Primary Metric (Assumption)", verdict["primary_metric"]],
                ["Guardrail Metric", verdict["guardrail_metric"]],
            ],
            [W * 0.28, W * 0.72],
            font_reg,
            font_bold,
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph("Key Assumptions & Unanswered Questions", h2))
    for item in verdict["assumptions_and_questions"]:
        story.append(Paragraph(f"•  {xml_escape(item)}", body))

    return story


def build_final_pdf_report(
    output_path: Path,
    payload: dict[str, Any],
    charts: dict[str, Path],
) -> tuple[Path, dict[str, int]]:
    """Two-pass PDF build so TOC page numbers and 'Page X of Y' footers are exact."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fonts = _register_pdf_fonts()
    font_reg = fonts[0]

    # Pass 1: discover exact page numbers for every section
    toc_pages: dict[str, int] = {}
    doc1 = _ConsultingDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=48,
        leftMargin=48,
        topMargin=54,
        bottomMargin=52,
        toc_tracker=toc_pages,
    )
    doc1.build(
        _build_pdf_story(payload, charts, toc_pages, fonts),
        canvasmaker=lambda *a, **kw: _NumberedCanvas(*a, font_name=font_reg, **kw),
    )

    # Pass 2: rebuild with populated TOC page numbers
    final_toc: dict[str, int] = {}
    doc2 = _ConsultingDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=48,
        leftMargin=48,
        topMargin=54,
        bottomMargin=52,
        toc_tracker=final_toc,
    )
    doc2.build(
        _build_pdf_story(payload, charts, toc_pages, fonts),
        canvasmaker=lambda *a, **kw: _NumberedCanvas(*a, font_name=font_reg, **kw),
    )
    return output_path, final_toc


def generate_final_analysis_reports(payload: dict[str, Any]) -> dict[str, Path]:
    """Generate both Word (.docx) and PDF (.pdf) final analysis reports from the latest pipeline data."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    retained_df = payload["cleaned_df"][payload["cleaned_df"]["is_retained"]]

    charts = _generate_report_charts(
        retained_df=retained_df,
        pos_themes_df=payload["pos_themes_df"],
        neg_problems_df=payload["neg_problems_df"],
        aspect_summary_df=payload["aspect_summary_df"],
        journey_df=payload["journey_df"],
        prio_df=payload["prio_df"],
        budget=payload["strategy_pack"]["budget"],
        out_dir=REPORTS_DIR,
    )

    docx_path = REPORTS_DIR / "snitch_final_analysis_report.docx"
    pdf_path = REPORTS_DIR / "snitch_final_analysis_report.pdf"

    try:
        _, toc_pages = build_final_pdf_report(pdf_path, payload, charts)
        build_final_docx_report(docx_path, payload, charts, toc_pages=toc_pages)
    finally:
        for tmp_chart in charts.values():
            if tmp_chart.exists():
                tmp_chart.unlink()

    return {"docx": docx_path, "pdf": pdf_path}
