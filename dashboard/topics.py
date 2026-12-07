"""Page 7: Topic Explorer."""

from html import escape
from typing import Any
import plotly.graph_objects as go
import streamlit as st

from ui import (
    CHART_PALETTE,
    SENTIMENT_COLORS,
    apply_snitch_plotly_template,
    render_chart_card,
    render_insight_brief,
    render_page_header,
    render_takeaway_and_footnote,
)


def render_topics_page(data: dict[str, Any]) -> None:
    topics_df = data["topics_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Topic explorer",
        subtitle="Deterministic TF-IDF + K-Means clusters paired with qualitative theme coding.",
        icon="◎",
    )
    with right_col:
        top_csv = export_paths.get("topics_csv")
        if top_csv and top_csv.exists():
            st.download_button(
                "↓ CSV",
                top_csv.read_bytes(),
                file_name=top_csv.name,
                mime="text/csv",
                width="stretch",
                key="topics_export",
            )

    render_insight_brief(
        title="Methodology note",
        subtitle="Why TF-IDF + K-Means is used instead of density-based BERTopic",
        items=[("◈", escape(data["topic_method_note"]))],
    )

    if topics_df.empty:
        st.warning("Not enough reviews to form clusters.")
        return

    group_filter = st.segmented_control(
        "Polarity group",
        ["All", "Negative/Mixed", "Positive"],
        default="All",
        key="topics_group_filter",
    ) or "All"
    view_df = topics_df if group_filter == "All" else topics_df[topics_df["polarity_group"] == group_filter]

    col1, col2 = st.columns([1.2, 1.0])
    with col1:
        with render_chart_card("Discovered topic clusters", "Number of reviews assigned to each cluster"):
            ordered = view_df.sort_values("review_count", ascending=True)
            colors = [
                SENTIMENT_COLORS["Positive"] if p == "Positive" else CHART_PALETTE[0]
                for p in ordered["polarity_group"]
            ]
            fig = go.Figure(
                go.Bar(
                    x=ordered["review_count"],
                    y=ordered["business_label"],
                    orientation="h",
                    marker_color=colors,
                    text=ordered["review_count"],
                    textposition="outside",
                )
            )
            apply_snitch_plotly_template(fig, height=340, margin=dict(t=16, b=24, l=12, r=32))
            fig.update_layout(showlegend=False, xaxis=dict(range=[0, max(int(ordered["review_count"].max()), 10) + 8]))
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    with col2:
        with render_chart_card("Inspect cluster quotes", "Select a cluster to view keywords and evidence"):
            labels = view_df["business_label"].tolist()
            sel_label = st.selectbox("Cluster", labels, label_visibility="collapsed", key="topic_pick")
            row = view_df[view_df["business_label"] == sel_label].iloc[0]
            st.caption(f"**[{row['cluster_id']}]** {row['meaning']} · Keywords: `{row['top_keywords']}`")
            for q in str(row["representative_quotations"]).split(" | "):
                if q.strip():
                    st.markdown(f'<div class="snitch-quote">{escape(q)}</div>', unsafe_allow_html=True)

    render_takeaway_and_footnote(
        takeaway="Unsupervised clustering independently confirms that support, refunds, and delivery reliability dominate negative themes.",
        footnote="TF-IDF (1–2 n-grams) + K-Means (random_state=42) on 137 retained reviews.",
    )
