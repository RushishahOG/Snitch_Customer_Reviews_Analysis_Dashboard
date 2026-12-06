"""Page 5: Negative Customer Experience Analysis."""

from html import escape
from typing import Any
import streamlit as st

from ui import (
    render_chart_card,
    render_kpi_card,
    render_page_header,
    render_takeaway_and_footnote,
)
from utils.charts import negative_problems_bar


def render_negative_page(data: dict[str, Any]) -> None:
    neg_df = data["neg_problems_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Customer pain points",
        subtitle="Complaints ranked by operational & financial severity, not raw mention count alone.",
        icon="⚑",
    )
    with right_col:
        neg_csv = export_paths.get("negative_complaints_csv")
        if neg_csv and neg_csv.exists():
            st.download_button(
                "↓ CSV",
                neg_csv.read_bytes(),
                file_name=neg_csv.name,
                mime="text/csv",
                width="stretch",
                key="neg_export",
            )

    if neg_df.empty:
        st.warning("No negative problem clusters found.")
        return

    crit_cnt = int((neg_df["severity"] == "Critical").sum())
    high_cnt = int((neg_df["severity"] == "High").sum())
    top_vol = neg_df.sort_values("complaint_count", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Critical categories", crit_cnt, "Refunds & missing orders", icon="⚑", pill_tone="negative")
    with c2:
        render_kpi_card("High-severity categories", high_cnt, "Support, returns & delays", icon="⚠", pill_tone="mixed")
    with c3:
        render_kpi_card("Highest-volume issue", int(top_vol["complaint_count"]), str(top_vol["problem"])[:34], icon="▤", pill_tone="negative")
    with c4:
        render_kpi_card("Pain categories", len(neg_df), "Across Negative + Mixed reviews", icon="◎")

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    col1, col2 = st.columns([1.25, 1.0])
    with col1:
        with render_chart_card("Problems ranked by severity & volume", "Color indicates Critical / High / Medium impact"):
            st.plotly_chart(negative_problems_bar(neg_df), width="stretch")

    with col2:
        with render_chart_card("Inspect complaints & quotes", "Select any pain point to see impact and evidence"):
            sel_prob = st.selectbox("Problem", neg_df["problem"].tolist(), label_visibility="collapsed", key="neg_prob_pick")
            row = neg_df[neg_df["problem"] == sel_prob].iloc[0]
            st.caption(f"**Severity:** {row['severity']} · **Customer impact:** {row['customer_impact']}")
            for q in str(row["representative_quotations"]).split(" | "):
                if q.strip():
                    st.markdown(f'<div class="snitch-quote">{escape(q)}</div>', unsafe_allow_html=True)

    with render_chart_card("Ranked problem table", "A review can mention multiple issues, so percentages may sum above 100%"):
        st.dataframe(
            neg_df[["problem", "severity", "complaint_count", "pct_of_total_reviews", "pct_of_negative_mixed_reviews", "customer_impact"]],
            hide_index=True,
            width="stretch",
            column_config={
                "problem": st.column_config.TextColumn("Problem category", width="medium"),
                "severity": st.column_config.TextColumn("Severity", width="small"),
                "complaint_count": st.column_config.NumberColumn("Complaints", width="small"),
                "pct_of_total_reviews": st.column_config.ProgressColumn("% of retained", min_value=0.0, max_value=100.0, format="%.1f%%"),
                "pct_of_negative_mixed_reviews": st.column_config.NumberColumn("% of Neg/Mix", format="%.1f%%"),
                "customer_impact": st.column_config.TextColumn("Customer impact", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway="Unresponsive support (59), return/pickup failures (39), and refund/wallet delays (27) form the dominant post-purchase friction cluster.",
        footnote="Denominator: 137 retained reviews (104 Negative + Mixed).",
    )
