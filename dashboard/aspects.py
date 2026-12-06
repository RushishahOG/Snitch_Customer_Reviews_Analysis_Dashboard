"""Page 6: Aspect-Based Sentiment Analysis."""

from typing import Any
import streamlit as st

from ui import (
    render_chart_card,
    render_kpi_card,
    render_page_header,
    render_takeaway_and_footnote,
)
from utils.charts import aspect_heatmap


def render_aspects_page(data: dict[str, Any]) -> None:
    summary_df = data["aspect_summary_df"]
    mentions_df = data["aspect_mentions_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Aspect-based sentiment",
        subtitle="Clause-level aspect extraction across Product, Delivery, Commercial, Customer Experience, and Technology.",
        icon="▦",
    )
    with right_col:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("↻ Reset", width="stretch", key="asp_reset"):
                st.session_state["filter_aspect"] = "All"
                st.rerun()
        with b2:
            asp_csv = export_paths.get("aspect_summary_csv")
            if asp_csv and asp_csv.exists():
                st.download_button(
                    "↓ CSV",
                    asp_csv.read_bytes(),
                    file_name=asp_csv.name,
                    mime="text/csv",
                    width="stretch",
                    key="asp_export",
                )

    if summary_df.empty:
        st.warning("No aspect mentions extracted.")
        return

    categories = ["All"] + sorted(summary_df["category"].unique().tolist())
    sel_cat = st.segmented_control("Aspect category", categories, default="All", key="asp_cat_filter") or "All"
    view_summary = summary_df if sel_cat == "All" else summary_df[summary_df["category"] == sel_cat]

    top_asp = view_summary.iloc[0]
    worst_asp = view_summary.sort_values("aspect_sentiment_score").iloc[0]

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Aspects tracked", len(view_summary), f"Category: {sel_cat}", icon="▦")
    with c2:
        render_kpi_card("Most mentioned aspect", str(top_asp["aspect"]), f"{int(top_asp['review_count'])} reviews ({top_asp['pct_of_total_reviews']}%)", icon="◈")
    with c3:
        render_kpi_card("Lowest net sentiment", str(worst_asp["aspect"]), f"Score {worst_asp['aspect_sentiment_score']:+.2f}", icon="⚑", pill_tone="negative")

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    with render_chart_card("Aspect sentiment heatmap", "Each review is counted at most once per aspect"):
        st.plotly_chart(aspect_heatmap(view_summary), width="stretch")

    with render_chart_card("Aspect-level metrics", "Net score ranges from -1.0 (all negative) to +1.0 (all positive)"):
        st.dataframe(
            view_summary[
                [
                    "category", "aspect", "review_count", "pct_of_total_reviews",
                    "positive_mentions", "negative_mentions", "mixed_mentions",
                    "aspect_sentiment_score",
                ]
            ],
            hide_index=True,
            width="stretch",
            height=340,
            column_config={
                "category": st.column_config.TextColumn("Category", width="small"),
                "aspect": st.column_config.TextColumn("Aspect", width="medium"),
                "review_count": st.column_config.NumberColumn("Reviews", width="small"),
                "pct_of_total_reviews": st.column_config.ProgressColumn("% of retained", min_value=0.0, max_value=100.0, format="%.1f%%"),
                "positive_mentions": st.column_config.NumberColumn("Pos", width="small"),
                "negative_mentions": st.column_config.NumberColumn("Neg", width="small"),
                "mixed_mentions": st.column_config.NumberColumn("Mix", width="small"),
                "aspect_sentiment_score": st.column_config.NumberColumn("Net score", format="%+.2f"),
            },
        )

    sidebar_aspect = st.session_state.get("filter_aspect", "All")
    drill_aspect = sidebar_aspect if sidebar_aspect != "All" else str(top_asp["aspect"])
    with render_chart_card(
        title=f"Supporting reviews for: {drill_aspect}",
        subtitle="Change the Aspect filter in the sidebar to drill into any specific aspect",
    ):
        sub = mentions_df[mentions_df["aspect"] == drill_aspect].drop_duplicates(subset=["review_id"])
        st.dataframe(
            sub[["review_id", "source", "aspect_sentiment", "review_text"]],
            hide_index=True,
            width="stretch",
            height=280,
            column_config={
                "review_id": st.column_config.TextColumn("ID", width="small"),
                "source": st.column_config.TextColumn("Source", width="small"),
                "aspect_sentiment": st.column_config.TextColumn("Aspect sentiment", width="small"),
                "review_text": st.column_config.TextColumn("Review text", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway="Product-level aspects (Design, Fit) score much higher than post-purchase aspects (Support, Refunds, Returns).",
        footnote="Clause-level ABSA across 137 retained reviews.",
    )
