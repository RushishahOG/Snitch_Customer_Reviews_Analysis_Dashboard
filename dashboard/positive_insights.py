"""Page 4: Positive Customer Experience Analysis."""

from html import escape
from typing import Any
import plotly.graph_objects as go
import streamlit as st

from ui import (
    SENTIMENT_COLORS,
    apply_snitch_plotly_template,
    render_chart_card,
    render_kpi_card,
    render_page_header,
    render_takeaway_and_footnote,
)


def render_positive_page(data: dict[str, Any]) -> None:
    pos_df = data["pos_themes_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="What customers love",
        subtitle="Positive themes, appreciated product attributes, and brand strengths SNITCH must preserve.",
        icon="✦",
    )
    with right_col:
        pos_csv = export_paths.get("positive_themes_csv")
        if pos_csv and pos_csv.exists():
            st.download_button(
                "↓ CSV",
                pos_csv.read_bytes(),
                file_name=pos_csv.name,
                mime="text/csv",
                width="stretch",
                key="pos_export",
            )

    if pos_df.empty:
        st.warning("No positive themes extracted.")
        return

    top_theme = pos_df.iloc[0]
    total_pos_reviews = int((data["cleaned_df"]["is_retained"] & (data["cleaned_df"]["sentiment"] == "Positive")).sum())

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Top positive theme", str(top_theme["theme"]).split("&")[0].strip(), f"{int(top_theme['positive_review_count'])} reviews ({top_theme['pct_of_total_reviews']}%)", icon="✦", pill_tone="positive")
    with c2:
        render_kpi_card("Purely positive reviews", total_pos_reviews, "23.4% of 137 retained reviews", icon="✓", pill_tone="positive")
    with c3:
        render_kpi_card("Themes identified", len(pos_df), "Overlapping qualitative coding", icon="▤")

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    col1, col2 = st.columns([1.2, 1.0])
    with col1:
        with render_chart_card("Top positive themes", "Reviews mentioning each strength (overlapping counts)"):
            ordered = pos_df.sort_values("positive_review_count", ascending=True)
            fig = go.Figure(
                go.Bar(
                    x=ordered["positive_review_count"],
                    y=ordered["theme"],
                    orientation="h",
                    marker_color=SENTIMENT_COLORS["Positive"],
                    text=ordered["positive_review_count"],
                    textposition="outside",
                )
            )
            apply_snitch_plotly_template(fig, height=310, margin=dict(t=16, b=24, l=12, r=32))
            fig.update_layout(showlegend=False, xaxis=dict(range=[0, max(int(ordered["positive_review_count"].max()) + 4, 10)]))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    with col2:
        with render_chart_card("Supporting customer quotes", "Pick a theme to inspect evidence"):
            selected_theme = st.selectbox("Theme", pos_df["theme"].tolist(), label_visibility="collapsed", key="pos_theme_pick")
            row = pos_df[pos_df["theme"] == selected_theme].iloc[0]
            st.caption(f"**Strategic note:** {row['strategic_note']}")
            for q in str(row["representative_quotations"]).split(" | "):
                if q.strip():
                    st.markdown(f'<div class="snitch-quote">{escape(q)}</div>', unsafe_allow_html=True)

    with render_chart_card("Theme breakdown & advantages to preserve", "Percentages use 137 retained reviews as denominator"):
        st.dataframe(
            pos_df[["theme", "positive_review_count", "pct_of_total_reviews", "trustpilot_count", "mouthshut_count", "strategic_note"]],
            hide_index=True,
            width="stretch",
            column_config={
                "theme": st.column_config.TextColumn("Theme", width="medium"),
                "positive_review_count": st.column_config.NumberColumn("Reviews", width="small"),
                "pct_of_total_reviews": st.column_config.ProgressColumn("% of retained", min_value=0.0, max_value=100.0, format="%.1f%%"),
                "trustpilot_count": st.column_config.NumberColumn("Trustpilot", width="small"),
                "mouthshut_count": st.column_config.NumberColumn("MouthShut", width="small"),
                "strategic_note": st.column_config.TextColumn("Strategic note", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway="Fabric feel, trendy Gen Z designs, and fit drive organic advocacy—SNITCH's product appeal is already validated.",
        footnote="Counts overlap when a single positive review praises multiple attributes (e.g., design + fabric).",
    )
