"""Page 9: 11-Stage Customer Journey Analysis."""

from typing import Any
import streamlit as st

from ui import (
    render_chart_card,
    render_kpi_card,
    render_page_header,
    render_takeaway_and_footnote,
)
from utils.charts import journey_bar_chart


def render_journey_page(data: dict[str, Any]) -> None:
    j_df = data["journey_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Customer journey",
        subtitle="Mapping positive moments and friction points across all 11 apparel shopping stages.",
        icon="⇢",
    )
    with right_col:
        j_csv = export_paths.get("journey_csv")
        if j_csv and j_csv.exists():
            st.download_button(
                "↓ CSV",
                j_csv.read_bytes(),
                file_name=j_csv.name,
                mime="text/csv",
                width="stretch",
                key="journey_export",
            )

    if j_df.empty:
        st.warning("No journey data available.")
        return

    strong_stages = j_df[j_df["evidence_strength"] == "Strong"]["stage"].tolist()
    worst_stage = j_df.sort_values("negative_mixed_mentions", ascending=False).iloc[0]
    best_stage = j_df.sort_values("positive_mentions", ascending=False).iloc[0]

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Strong-evidence stages", len(strong_stages), "≥ 20 supporting reviews each", icon="◈")
    with c2:
        render_kpi_card("Highest-friction stage", str(worst_stage["stage"]).split(". ", 1)[-1], f"{int(worst_stage['negative_mixed_mentions'])} neg/mix mentions", icon="⚑", pill_tone="negative")
    with c3:
        render_kpi_card("Strongest positive stage", str(best_stage["stage"]).split(". ", 1)[-1], f"{int(best_stage['positive_mentions'])} positive mentions", icon="✦", pill_tone="positive")

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    with render_chart_card("Positive moments vs. friction across stages", "Based on 137 retained reviews"):
        st.plotly_chart(journey_bar_chart(j_df), width="stretch")

    with render_chart_card("Stage-by-stage breakdown", "Evidence strength and Snitch Now improvement opportunities"):
        st.dataframe(
            j_df[["stage", "total_mentions", "pct_of_reviews", "positive_mentions", "negative_mixed_mentions", "evidence_strength", "improvement_opportunity"]],
            hide_index=True,
            width="stretch",
            height=430,
            column_config={
                "stage": st.column_config.TextColumn("Journey stage", width="medium"),
                "total_mentions": st.column_config.NumberColumn("Mentions", width="small"),
                "pct_of_reviews": st.column_config.ProgressColumn("% of retained", min_value=0.0, max_value=100.0, format="%.1f%%"),
                "positive_mentions": st.column_config.NumberColumn("Pos", width="small"),
                "negative_mixed_mentions": st.column_config.NumberColumn("Neg/Mix", width="small"),
                "evidence_strength": st.column_config.TextColumn("Evidence", width="small"),
                "improvement_opportunity": st.column_config.TextColumn("Snitch Now opportunity", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway="Pre-purchase discovery and product selection work well; the journey breaks down at Delivery, Post-Purchase Support, and Returns & Exchanges.",
        footnote="Stages with <8 mentions (e.g., Awareness, Order Confirmation) are marked Limited evidence.",
    )
