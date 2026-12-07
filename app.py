"""Main Streamlit application for SNITCH Customer Intelligence & Strategy Dashboard."""

import base64
from pathlib import Path
from typing import Any
import streamlit as st

from ui import get_cached_file_bytes, inject_theme_css
from utils.perf import measure_stage

FAVICON_PATH = Path(__file__).resolve().parent / "favicon.png"
LOGO_PATH = Path(__file__).resolve().parent / "snitch_logo.png"

st.set_page_config(
    page_title="SNITCH Intelligence",
    page_icon=str(FAVICON_PATH) if FAVICON_PATH.exists() else "◆",
    layout="wide",
    initial_sidebar_state="auto",
)


@st.cache_data(show_spinner=False)
def _get_logo_data_uri() -> str:
    if not LOGO_PATH.exists():
        return ""
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@st.cache_resource(show_spinner="Loading SnitchScope intelligence...")
def get_pipeline_data() -> dict[str, Any]:
    """Load precomputed Parquet/JSON store in <0.1s; run full NLP pipeline only on cache miss/invalidation."""
    from pipeline import load_precomputed_bundle, run_full_pipeline

    with measure_stage("data_load"):
        bundle = load_precomputed_bundle()
        if bundle is not None:
            return bundle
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
    if "filter_sources" in st.session_state and "filter_sentiments" in st.session_state and "filter_aspect" in st.session_state:
        return
    df = data["cleaned_df"]
    all_sources = sorted(df["source"].dropna().unique().tolist())
    st.session_state.setdefault("filter_sources", all_sources)
    st.session_state.setdefault("filter_sentiments", ["Positive", "Negative", "Mixed", "Neutral"])
    st.session_state.setdefault("filter_aspect", "All")


def _render_sidebar(data: dict[str, Any], active_key: str) -> None:
    with st.sidebar:
        logo_uri = _get_logo_data_uri()
        if logo_uri:
            st.markdown(
                f'<div style="padding:2px 0 14px 0;border-bottom:1px solid color-mix(in srgb, var(--text-color) 16%, transparent);margin-bottom:14px;">'
                f'<img src="{logo_uri}" alt="SNITCH" style="width:100%;height:56px;object-fit:cover;object-position:center;border-radius:10px;border:1px solid color-mix(in srgb, var(--text-color) 16%, transparent);display:block;" />'
                f'<div style="font-size:11px;color:color-mix(in srgb, var(--text-color) 62%, transparent);letter-spacing:0.10em;margin-top:8px;text-align:center;">CUSTOMER INTELLIGENCE</div>'
                f"</div>",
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
                st.multiselect("Source", options=all_sources, key="filter_sources")

            if "sentiment" in allowed:
                st.multiselect(
                    "Sentiment",
                    options=["Positive", "Negative", "Mixed", "Neutral"],
                    key="filter_sentiments",
                )

            if "aspect" in allowed:
                aspects = ["All"] + (
                    sorted(mentions_df["aspect"].unique().tolist())
                    if not mentions_df.empty
                    else []
                )
                st.selectbox("Aspect", options=aspects, key="filter_aspect")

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
                    get_cached_file_bytes(str(pdf_p), pdf_p.stat().st_mtime),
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
                    get_cached_file_bytes(str(docx_p), docx_p.stat().st_mtime),
                    file_name=docx_p.name,
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    icon=":material/description:",
                    type="primary",
                    width="stretch",
                    key=f"sb_dl_docx_{active_key}",
                )


def _lazy_page(key: str, module_name: str, func_name: str, data: dict[str, Any]):
    """Lazy-import only the active page module so unused pages add zero startup overhead."""
    def _page():
        import importlib

        _render_sidebar(data, key)
        with measure_stage(f"render_{key}"):
            mod = importlib.import_module(module_name)
            getattr(mod, func_name)(data)
    return _page


def main() -> None:
    try:
        inject_theme_css()
        data = get_pipeline_data()
        _init_filter_state(data)
    except Exception as exc:
        st.error(f"SnitchScope failed to initialize: {exc}")
        st.stop()

    pg_exec = st.Page(_lazy_page("executive", "dashboard.overview", "render_executive_overview", data), title="Executive", icon=":material/analytics:", url_path="executive", default=True)
    pg_dq = st.Page(_lazy_page("data_quality", "dashboard.overview", "render_data_quality", data), title="Data Quality", icon=":material/fact_check:", url_path="data-quality")

    pg_sent = st.Page(_lazy_page("sentiment", "dashboard.sentiment", "render_sentiment_page", data), title="Sentiment", icon=":material/mood:", url_path="sentiment")
    pg_pos = st.Page(_lazy_page("positives", "dashboard.positive_insights", "render_positive_page", data), title="Positives", icon=":material/thumb_up:", url_path="positives")
    pg_neg = st.Page(_lazy_page("pain_points", "dashboard.negative_insights", "render_negative_page", data), title="Pain Points", icon=":material/warning:", url_path="pain-points")
    pg_asp = st.Page(_lazy_page("aspects", "dashboard.aspects", "render_aspects_page", data), title="Aspects", icon=":material/grid_view:", url_path="aspects")
    pg_top = st.Page(_lazy_page("topics", "dashboard.topics", "render_topics_page", data), title="Topics", icon=":material/hub:", url_path="topics")

    pg_rc = st.Page(_lazy_page("root_cause", "dashboard.root_causes", "render_root_causes_page", data), title="Root Cause", icon=":material/account_tree:", url_path="root-cause")
    pg_jour = st.Page(_lazy_page("journey", "dashboard.journey", "render_journey_page", data), title="Journey", icon=":material/route:", url_path="journey")

    pg_strat = st.Page(_lazy_page("snitch_now", "dashboard.strategy", "render_strategy_page", data), title="Snitch Now", icon=":material/bolt:", url_path="snitch-now")
    pg_road = st.Page(_lazy_page("roadmap_kpis", "dashboard.strategy", "render_roadmap_kpis_page", data), title="Roadmap & KPIs", icon=":material/flag:", url_path="roadmap-kpis")

    pg_raw = st.Page(_lazy_page("review_explorer", "dashboard.overview", "render_raw_explorer", data), title="Review Explorer", icon=":material/table_view:", url_path="review-explorer")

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
