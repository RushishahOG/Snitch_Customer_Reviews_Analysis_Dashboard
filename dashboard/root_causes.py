"""Page 8: Root-Cause Analysis & 5 Whys."""

from html import escape
from typing import Any
import plotly.graph_objects as go
import streamlit as st

from ui import (
    ACCENT_COLOR,
    CHART_PALETTE,
    apply_snitch_plotly_template,
    get_theme_tokens,
    render_chart_card,
    render_insight_brief,
    render_page_header,
    render_takeaway_and_footnote,
)


def render_root_causes_page(data: dict[str, Any]) -> None:
    rc_df = data["root_cause_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Root-cause analysis",
        subtitle="Separating observed customer symptoms from internal operational hypotheses and validation needs.",
        icon="↳",
    )
    with right_col:
        rc_csv = export_paths.get("root_cause_csv")
        if rc_csv and rc_csv.exists():
            st.download_button(
                "↓ CSV",
                rc_csv.read_bytes(),
                file_name=rc_csv.name,
                mime="text/csv",
                width="stretch",
                key="rc_export",
            )

    render_insight_brief(
        title="Analytical integrity boundary",
        subtitle="External reviews reveal symptoms, not SNITCH's internal systems",
        items=[
            ("◈", "<strong>Observed evidence:</strong> Customer complaints, counts, and review quotations."),
            ("↳", "<strong>Root-cause hypothesis:</strong> Proposed operational failure mode requiring internal OMS/3PL audit."),
        ],
    )

    if rc_df.empty:
        st.warning("No root-cause rows available.")
        return

    t = get_theme_tokens()
    with render_chart_card("Symptom → operational hypothesis → business impact", "Flow width reflects supporting complaint count"):
        labels: list[str] = []
        sources: list[int] = []
        targets: list[int] = []
        values: list[int] = []
        node_colors: list[str] = []

        for _, row in rc_df.iterrows():
            s_node = row["observed_problem"]
            o_node = row["problem_category"]
            b_node = "Direct-channel trust & repeat loss"
            for n, col in ((s_node, ACCENT_COLOR), (o_node, CHART_PALETTE[1]), (b_node, CHART_PALETTE[2])):
                if n not in labels:
                    labels.append(n)
                    node_colors.append(col)
            cnt = max(int(row["complaint_count"]), 1)
            sources.extend([labels.index(s_node), labels.index(o_node)])
            targets.extend([labels.index(o_node), labels.index(b_node)])
            values.extend([cnt, cnt])

        fig = go.Figure(
            data=[
                go.Sankey(
                    node=dict(pad=16, thickness=16, label=labels, color=node_colors),
                    link=dict(source=sources, target=targets, value=values, color="rgba(224, 111, 58, 0.22)"),
                    textfont=dict(color=t["text"], size=12),
                )
            ]
        )
        apply_snitch_plotly_template(fig, height=380, margin=dict(t=12, b=12, l=12, r=12))
        st.plotly_chart(fig, width="stretch")

    with render_chart_card("Interactive 5 Whys drill-down", "Select a problem category to trace the hypothesis and validation plan"):
        sel_cat = st.selectbox("Problem category", rc_df["problem_category"].tolist(), label_visibility="collapsed", key="rc_pick")
        r = rc_df[rc_df["problem_category"] == sel_cat].iloc[0]

        c1, c2 = st.columns([1.2, 1.0])
        with c1:
            whys = [line.strip() for line in str(r["five_whys"]).split("\n") if line.strip()]
            for w in whys:
                st.markdown(f'<div class="snitch-brief-row"><span class="snitch-brief-icon">↳</span><span>{escape(w)}</span></div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f"**Observed symptom ({int(r['complaint_count'])} reviews · {r['severity']}):** {r['customer_symptom']}")
            st.markdown(f"**Business impact:** {r['business_impact']}")
            st.markdown(f"**Confidence:** {r['confidence_level']}")
            st.markdown(f"**Internal data needed to validate:** {r['validation_needed']}")

    with render_chart_card("Root-cause summary matrix", "Complete mapping across all 5 operational clusters"):
        st.dataframe(
            rc_df[["problem_category", "complaint_count", "severity", "root_cause_hypothesis", "confidence_level", "validation_needed"]],
            hide_index=True,
            width="stretch",
            column_config={
                "problem_category": st.column_config.TextColumn("Category", width="medium"),
                "complaint_count": st.column_config.NumberColumn("Complaints", width="small"),
                "severity": st.column_config.TextColumn("Severity", width="small"),
                "root_cause_hypothesis": st.column_config.TextColumn("Root-cause hypothesis", width="large"),
                "confidence_level": st.column_config.TextColumn("Confidence", width="medium"),
                "validation_needed": st.column_config.TextColumn("Validation needed", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway="Post-purchase failures stem from disconnected OMS-to-3PL verification, warehouse-gated refunds, and bot-deflected support.",
        footnote="All root causes are explicitly framed as hypotheses pending internal OMS, 3PL, and PG audit logs.",
    )
