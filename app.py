"""Main Streamlit application for SNITCH Customer Intelligence & Strategy Dashboard."""

import base64
from pathlib import Path
from typing import Any
import streamlit as st

from pipeline import run_full_pipeline
from dashboard.aspects import render_aspects_page
from dashboard.journey import render_journey_page
from dashboard.negative_insights import render_negative_page
from dashboard.overview import (
    render_data_quality,
    render_executive_overview,
    render_raw_explorer,
)
from dashboard.positive_insights import render_positive_page
from dashboard.root_causes import render_root_causes_page
from dashboard.sentiment import render_sentiment_page
from dashboard.strategy import render_roadmap_kpis_page, render_strategy_page
from dashboard.topics import render_topics_page
from ui import get_theme_tokens, inject_theme_css

FAVICON_PATH = Path(__file__).resolve().parent / "favicon.png"
LOGO_PATH = Path(__file__).resolve().parent / "snitch_logo.png"


@st.cache_data
def _get_logo_data_uri() -> str:
    if not LOGO_PATH.exists():
        return ""
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"

st.set_page_config(
    page_title="SNITCH Intelligence",
    page_icon=str(FAVICON_PATH) if FAVICON_PATH.exists() else "◆",
    layout="wide",
    initial_sidebar_state="auto",
)


@st.cache_resource(show_spinner="Running reproducible NLP & strategy pipeline...")
def get_pipeline_data() -> dict[str, Any]:
    return run_full_pipeline(export_files=True)


# Which sidebar filters each page actually supports
PAGE_FILTERS: dict[str, set[str]] = {
    "executive": {"source", "sentiment"},
    "data_quality": set(),
    "sentiment": {"source", "sentiment"},
    "positives": set(),
    "pain_points": set(),
    "aspects": {"aspect"},
    "topics": set(),
    "root_cause": set(),
    "journey": set(),
    "snitch_now": set(),
    "roadmap_kpis": set(),
    "review_explorer": {"source", "sentiment", "aspect"},
}


def _init_filter_state(data: dict[str, Any]) -> None:
    df = data["cleaned_df"]
    all_sources = sorted(df["source"].dropna().unique().tolist())
    all_sentiments = ["Positive", "Negative", "Mixed", "Neutral"]
    if "filter_sources" not in st.session_state:
        st.session_state["filter_sources"] = all_sources
    if "filter_sentiments" not in st.session_state:
        st.session_state["filter_sentiments"] = all_sentiments
    if "filter_aspect" not in st.session_state:
        st.session_state["filter_aspect"] = "All"


def _render_sidebar(data: dict[str, Any], active_key: str) -> None:
    with st.sidebar:
        logo_uri = _get_logo_data_uri()
        if logo_uri:
            st.markdown(
                f'<div style="padding:2px 0 14px 0;border-bottom:1px solid color-mix(in srgb, var(--text-color) 16%, transparent);margin-bottom:14px;">'
                f'<img src="{logo_uri}" alt="SNITCH" style="width:100%;height:56px;object-fit:cover;object-position:center;border-radius:10px;border:1px solid color-mix(in srgb, var(--text-color) 16%, transparent);display:block;" />'
                f'<div style="font-size:11px;color:color-mix(in srgb, var(--text-color) 62%, transparent);letter-spacing:0.10em;margin-top:8px;text-align:center;">CUSTOMER INTELLIGENCE</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div style="padding:4px 0 14px 0;border-bottom:1px solid color-mix(in srgb, var(--text-color) 16%, transparent);margin-bottom:14px;">'
                '<div style="font-family:\'Fraunces\',serif;font-size:17px;font-weight:600;color:var(--text-color);line-height:1.1;">SNITCH</div>'
                '<div style="font-size:11.5px;color:color-mix(in srgb, var(--text-color) 62%, transparent);letter-spacing:0.06em;">INTELLIGENCE</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        allowed = PAGE_FILTERS.get(active_key, set())
        if not allowed:
            st.caption("No sidebar filters apply on this view.")
        else:
            df = data["cleaned_df"]
            mentions_df = data["aspect_mentions_df"]

            if "source" in allowed:
                all_sources = sorted(df["source"].dropna().unique().tolist())
                st.multiselect(
                    "Source",
                    options=all_sources,
                    key="filter_sources",
                )

            if "sentiment" in allowed:
                all_sentiments = ["Positive", "Negative", "Mixed", "Neutral"]
                st.multiselect(
                    "Sentiment",
                    options=all_sentiments,
                    key="filter_sentiments",
                )

            if "aspect" in allowed:
                aspects = ["All"] + (
                    sorted(mentions_df["aspect"].unique().tolist())
                    if not mentions_df.empty
                    else []
                )
                st.selectbox(
                    "Aspect",
                    options=aspects,
                    key="filter_aspect",
                )

        # Download Final Analysis (accessible on every page)
        export_paths = data.get("export_paths", {})
        docx_p = export_paths.get("final_docx_report")
        pdf_p = export_paths.get("final_pdf_report")
        if (docx_p and docx_p.exists()) or (pdf_p and pdf_p.exists()):
            st.divider()
            st.markdown(
                '<div style="font-size:11px;font-weight:600;letter-spacing:0.08em;color:color-mix(in srgb, var(--text-color) 62%, transparent);margin-bottom:8px;">DOWNLOAD FINAL ANALYSIS</div>',
                unsafe_allow_html=True,
            )
            if pdf_p and pdf_p.exists():
                st.download_button(
                    "PDF Report (.pdf)",
                    pdf_p.read_bytes(),
                    file_name=pdf_p.name,
                    mime="application/pdf",
                    icon=":material/picture_as_pdf:",
                    type="primary",
                    width="stretch",
                    key=f"sb_dl_pdf_{active_key}",
                )
            if docx_p and docx_p.exists():
                st.download_button(
                    "Word Report (.docx)",
                    docx_p.read_bytes(),
                    file_name=docx_p.name,
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    icon=":material/description:",
                    type="primary",
                    width="stretch",
                    key=f"sb_dl_docx_{active_key}",
                )


def main() -> None:
    inject_theme_css()
    data = get_pipeline_data()
    _init_filter_state(data)

    # Define st.Page entries (callable wrappers pass pipeline data)
    def _wrap(key: str, fn):
        def _page():
            _render_sidebar(data, key)
            fn(data)
        return _page

    pg_exec = st.Page(_wrap("executive", render_executive_overview), title="Executive", icon=":material/analytics:", url_path="executive", default=True)
    pg_dq = st.Page(_wrap("data_quality", render_data_quality), title="Data Quality", icon=":material/fact_check:", url_path="data-quality")

    pg_sent = st.Page(_wrap("sentiment", render_sentiment_page), title="Sentiment", icon=":material/mood:", url_path="sentiment")
    pg_pos = st.Page(_wrap("positives", render_positive_page), title="Positives", icon=":material/thumb_up:", url_path="positives")
    pg_neg = st.Page(_wrap("pain_points", render_negative_page), title="Pain Points", icon=":material/warning:", url_path="pain-points")
    pg_asp = st.Page(_wrap("aspects", render_aspects_page), title="Aspects", icon=":material/grid_view:", url_path="aspects")
    pg_top = st.Page(_wrap("topics", render_topics_page), title="Topics", icon=":material/hub:", url_path="topics")

    pg_rc = st.Page(_wrap("root_cause", render_root_causes_page), title="Root Cause", icon=":material/account_tree:", url_path="root-cause")
    pg_jour = st.Page(_wrap("journey", render_journey_page), title="Journey", icon=":material/route:", url_path="journey")

    pg_strat = st.Page(_wrap("snitch_now", render_strategy_page), title="Snitch Now", icon=":material/bolt:", url_path="snitch-now")
    pg_road = st.Page(_wrap("roadmap_kpis", render_roadmap_kpis_page), title="Roadmap & KPIs", icon=":material/flag:", url_path="roadmap-kpis")

    pg_raw = st.Page(_wrap("review_explorer", render_raw_explorer), title="Review Explorer", icon=":material/table_view:", url_path="review-explorer")

    nav = st.navigation(
        {
            "Overview": [pg_exec, pg_dq],
            "Insights": [pg_sent, pg_pos, pg_neg, pg_asp, pg_top],
            "Diagnosis": [pg_rc, pg_jour],
            "Strategy": [pg_strat, pg_road],
            "Data": [pg_raw],
        },
        position="top",
    )
    nav.run()


if __name__ == "__main__":
    main()
