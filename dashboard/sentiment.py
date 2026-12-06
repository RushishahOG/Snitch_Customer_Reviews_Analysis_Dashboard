"""Page 3: Sentiment Intelligence."""

from html import escape
from typing import Any
import streamlit as st

from ui import (
    SENTIMENT_COLORS,
    render_chart_card,
    render_donut_chart,
    render_kpi_card,
    render_page_header,
    render_platform_stacked_bar,
    render_takeaway_and_footnote,
)
from utils.charts import confidence_histogram


def render_sentiment_page(data: dict[str, Any]) -> None:
    df = data["cleaned_df"]
    retained_all = df[df["is_retained"]].copy()
    export_paths = data.get("export_paths", {})

    sel_sources = st.session_state.get("filter_sources") or sorted(retained_all["source"].unique().tolist())
    sel_sents = st.session_state.get("filter_sentiments") or ["Positive", "Negative", "Mixed", "Neutral"]
    filtered = retained_all[
        retained_all["source"].isin(sel_sources) & retained_all["sentiment"].isin(sel_sents)
    ]

    _, right_col = render_page_header(
        title="Sentiment intelligence",
        subtitle="Clause-aware classification separating purely Positive/Negative reviews from Mixed experiences.",
        icon="◐",
    )
    with right_col:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("↻ Reset", width="stretch", key="sent_reset"):
                st.session_state["filter_sources"] = sorted(retained_all["source"].unique().tolist())
                st.session_state["filter_sentiments"] = ["Positive", "Negative", "Mixed", "Neutral"]
                st.rerun()
        with b2:
            sent_csv = export_paths.get("sentiment_csv")
            if sent_csv and sent_csv.exists():
                st.download_button(
                    "↓ CSV",
                    sent_csv.read_bytes(),
                    file_name=sent_csv.name,
                    mime="text/csv",
                    width="stretch",
                    key="sent_export",
                )

    pos_n = int((filtered["sentiment"] == "Positive").sum())
    neg_n = int((filtered["sentiment"] == "Negative").sum())
    mix_n = int((filtered["sentiment"] == "Mixed").sum())
    ratio = round(pos_n / neg_n, 2) if neg_n > 0 else 0.0
    mean_conf = round(float(filtered["sentiment_confidence"].mean()), 3) if not filtered.empty else 0.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Classified reviews", len(filtered), f"of {len(retained_all)} retained", icon="▤")
    with c2:
        render_kpi_card("Pos : Neg ratio", ratio, f"{pos_n} Positive / {neg_n} Negative", icon="⚖", pill_tone="mixed")
    with c3:
        render_kpi_card("Mean confidence", mean_conf, "Clause-level VADER score", icon="◎", pill_tone="positive")
    with c4:
        render_kpi_card("Mixed reviews", mix_n, f"{round(mix_n/max(len(filtered),1)*100,1)}% contain both pros & cons", icon="⇄", pill_tone="mixed")

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        with render_chart_card("Overall sentiment", "Thin-ring share across filtered reviews"):
            s_counts = filtered["sentiment"].value_counts()
            order = [s for s in ("Positive", "Mixed", "Negative", "Neutral") if s in s_counts.index]
            fig_d = render_donut_chart(
                labels=order,
                values=[int(s_counts[s]) for s in order],
                center_value=str(len(filtered)),
                center_label="reviews",
                color_map=SENTIMENT_COLORS,
                height=310,
            )
            st.plotly_chart(fig_d, width="stretch")
    with col2:
        with render_chart_card("Platform comparison", "100% stacked share with sample size n"):
            st.plotly_chart(render_platform_stacked_bar(filtered, height=310), width="stretch")

    with render_chart_card("Confidence distribution", "Model confidence across sentiment classes"):
        st.plotly_chart(confidence_histogram(filtered), width="stretch")

    with render_chart_card("Representative customer reviews", "Select a sentiment class to read actual quotes"):
        chosen_sent = st.segmented_control(
            "Sentiment class",
            ["Mixed", "Negative", "Positive", "Neutral"],
            default="Mixed",
            key="sent_quote_pick",
        ) or "Mixed"
        sub = filtered[filtered["sentiment"] == chosen_sent]
        if sub.empty:
            st.caption(f"No {chosen_sent} reviews match the active filters.")
        else:
            for _, row in sub.head(4).iterrows():
                st.markdown(
                    f'<div class="snitch-quote"><strong>[{escape(str(row["review_id"]))} · {escape(str(row["source"]))} · conf {row["sentiment_confidence"]:.2f}]</strong> {escape(str(row["review_text"]))}</div>',
                    unsafe_allow_html=True,
                )

    with render_chart_card("Review-level classification table", "Sorted by confidence; filtered by sidebar"):
        st.dataframe(
            filtered[["review_id", "source", "sentiment", "sentiment_confidence", "compound_score", "review_text"]],
            hide_index=True,
            width="stretch",
            height=360,
            column_config={
                "review_id": st.column_config.TextColumn("ID", width="small"),
                "source": st.column_config.TextColumn("Source", width="small"),
                "sentiment": st.column_config.TextColumn("Sentiment", width="small"),
                "sentiment_confidence": st.column_config.ProgressColumn("Confidence", min_value=0.0, max_value=1.0, format="%.2f"),
                "compound_score": st.column_config.NumberColumn("Compound", format="%.3f"),
                "review_text": st.column_config.TextColumn("Review text", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway="Nearly half of retained reviews (44.5%) are Mixed—customers like SNITCH's style/fit but hit post-purchase friction.",
        footnote="Trustpilot (n=111 retained) and MouthShut (n=26 retained) are shown proportionally to avoid raw-count bias.",
    )
