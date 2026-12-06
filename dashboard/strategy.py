"""Pages 10 & 11: Snitch Now Strategy, Prioritization, Roadmap, KPIs & Final Verdict."""

from html import escape
from typing import Any
import pandas as pd
import streamlit as st

from analysis.prioritization import SCORING_METHODOLOGY
from ui import (
    CHART_PALETTE,
    render_chart_card,
    render_donut_chart,
    render_final_verdict_cards,
    render_insight_brief,
    render_kpi_card,
    render_page_header,
    render_takeaway_and_footnote,
)
from utils.charts import impact_effort_scatter


def render_strategy_page(data: dict[str, Any]) -> None:
    rel = data["snitch_now_rel"]
    diag = data["diagnosis"]
    prio_df = data["prio_df"]
    strat = data["strategy_pack"]["strategy"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Snitch Now strategy",
        subtitle="Connecting review evidence to Rented Customer, Tiny Rack, Why Open Snitch, and the core gap.",
        icon="⚡",
    )
    with right_col:
        prio_csv = export_paths.get("prioritization_csv")
        if prio_csv and prio_csv.exists():
            st.download_button(
                "↓ Priority CSV",
                prio_csv.read_bytes(),
                file_name=prio_csv.name,
                mime="text/csv",
                width="stretch",
                key="strat_export",
            )

    rc = rel["rented_customer"]["trust_repeat_friction"]
    tr = rel["tiny_rack"]["sizing_stock_fit"]

    c1, c2, c3 = st.columns(3)
    with c1:
        with render_chart_card("A. Rented customer", f"{rc['total_mentions']} trust/repeat mentions ({rc['pct_of_reviews']}%)"):
            st.write(rel["rented_customer"]["assessment"])
    with c2:
        with render_chart_card("B. Tiny rack", f"{tr['total_mentions']} sizing/fit/return mentions ({tr['pct_of_reviews']}%)"):
            st.write(rel["tiny_rack"]["assessment"])
    with c3:
        with render_chart_card("C. Why open Snitch?", "Hypotheses to test in direct channel"):
            for h in rel["why_open_snitch"]["hypotheses_to_test"]:
                st.markdown(f'<div class="snitch-brief-row"><span class="snitch-brief-icon">◎</span><span>{escape(h)}</span></div>', unsafe_allow_html=True)

    render_insight_brief(
        title="Channel preference evidence gap",
        subtitle="What the review dataset does NOT tell us",
        items=[("⚠", escape(rel["channel_preference_gap"]["evidence_gap_statement"]))]
        + [("↳", escape(r)) for r in rel["channel_preference_gap"]["recommended_research"]],
    )

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    col_p1, col_p2 = st.columns([1.15, 1.0])
    with col_p1:
        with render_chart_card("Impact vs. effort prioritization", "Bubble size reflects weighted priority score (0–100)"):
            st.plotly_chart(impact_effort_scatter(prio_df), width="stretch")
    with col_p2:
        with render_chart_card("Priority ranking", SCORING_METHODOLOGY):
            st.dataframe(
                prio_df[["problem", "priority_score", "severity", "category", "recommended_action"]],
                hide_index=True,
                width="stretch",
                height=420,
                column_config={
                    "problem": st.column_config.TextColumn("Pain point", width="medium"),
                    "priority_score": st.column_config.ProgressColumn("Priority", min_value=0, max_value=100, format="%.1f"),
                    "severity": st.column_config.TextColumn("Severity", width="small"),
                    "category": st.column_config.TextColumn("Horizon", width="medium"),
                    "recommended_action": st.column_config.TextColumn("Action", width="large"),
                },
            )

    with render_chart_card(
        title="The one core gap SNITCH must solve",
        subtitle=f"Evidence: {diag.get('supporting_count', 0)}/{diag.get('total_retained', 0)} retained reviews ({diag.get('pct_of_retained', 0)}%)",
    ):
        st.markdown(f"**Primary problem:** {diag.get('primary_problem', '')}")
        st.markdown(f"**Why it matters:** {diag.get('why_it_matters', '')}")
        st.markdown(f"**Why it matters for Snitch Now:** {diag.get('snitch_now_relevance', '')}")
        st.markdown(f"**Confidence:** {diag.get('confidence', '')}")

        with st.expander("Supporting review IDs, quotes & alternative hypotheses"):
            st.markdown(f"**Review IDs:** `{', '.join(diag.get('supporting_review_ids', []))}`")
            for q in diag.get("quotations", []):
                st.markdown(f'<div class="snitch-quote"><strong>[{escape(q["review_id"])} · {escape(q["source"])}]</strong> {escape(q["quote"])}</div>', unsafe_allow_html=True)
            st.markdown("**Alternative hypotheses evaluated:**")
            for alt in diag.get("alternative_hypotheses", []):
                st.markdown(f"- **{alt['hypothesis']}**: {alt['why_less_compelling']}")

    with render_chart_card(
        title=f"Recommended strategy: {strat['name']}",
        subtitle=strat["city_footprint"],
    ):
        st.write(strat["core_value_prop"])
        st.caption(f"**Partner coexistence:** {strat['partner_coexistence']}")

    render_takeaway_and_footnote(
        takeaway="Quick-commerce wins on habit & safety; Snitch Now wins by pairing 60-minute delivery with Try & Swap size confidence and instant refunds.",
        footnote="Channel-preference comparisons require direct customer interviews and funnel telemetry beyond public reviews.",
    )


def render_roadmap_kpis_page(data: dict[str, Any]) -> None:
    pack = data["strategy_pack"]
    kpis = data["kpis"]
    verdict = data["verdict"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Roadmap & KPIs",
        subtitle="12-month execution plan, indicative ₹30 Cr budget, and success/guardrail metrics.",
        icon="⚑",
    )
    with right_col:
        strat_json = export_paths.get("strategy_json")
        if strat_json and strat_json.exists():
            st.download_button(
                "↓ JSON",
                strat_json.read_bytes(),
                file_name=strat_json.name,
                mime="application/json",
                width="stretch",
                key="road_export",
            )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Order share goal", "15% → 40%", "Case-study assumption (12 mo)", icon="◎", pill_tone="accent")
    with c2:
        render_kpi_card("Indicative budget", "₹30.0 Cr", "Proposed estimate (not actual)", icon="₹")
    with c3:
        render_kpi_card("City cap", "≤ 3 cities", "Bengaluru · Mumbai · Delhi NCR", icon="⌖")
    with c4:
        render_kpi_card("Delivery promise", "60 min", "Guardrail: total orders >= baseline", icon="⚡", pill_tone="positive")

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    with render_chart_card("12-month execution roadmap", "Four phased milestones from trust foundation to 40% direct share"):
        phases = pack["roadmap"]
        for row_start in (0, 2):
            cols = st.columns(2)
            for idx, col in enumerate(cols):
                ph = phases[row_start + idx]
                with col:
                    with render_chart_card(ph["phase"], ph["timeline"]):
                        st.markdown(f"**Initiatives:** {ph['initiatives']}")
                        st.markdown(f"**Success criteria:** {ph['success_criteria']}")
                        st.caption(f"**Dependencies:** {ph['dependencies']} · **Risks:** {ph['major_risks']}")

    budget_df = pd.DataFrame(pack["budget"])
    col1, col2 = st.columns([1.25, 1.0])
    with col1:
        with render_chart_card("Indicative budget allocation (proposed estimate)", "Totals ₹30.0 Cr across 5 workstreams"):
            st.dataframe(
                budget_df,
                hide_index=True,
                width="stretch",
                column_config={
                    "category": st.column_config.TextColumn("Workstream", width="large"),
                    "amount_inr_crore": st.column_config.NumberColumn("₹ Crore", format="₹%.1f Cr"),
                    "share_pct": st.column_config.ProgressColumn("Share", min_value=0, max_value=100, format="%.1f%%"),
                    "notes": st.column_config.TextColumn("Notes", width="large"),
                },
            )
    with col2:
        with render_chart_card("Budget split", "Proposed ₹30 Cr allocation"):
            fig_b = render_donut_chart(
                labels=[b["category"].split("(")[0].strip() for b in pack["budget"]],
                values=[int(b["amount_inr_crore"] * 10) for b in pack["budget"]],
                center_value="₹30 Cr",
                center_label="proposed",
                height=310,
            )
            st.plotly_chart(fig_b, width="stretch")

    with render_chart_card(
        title="KPI & metrics framework",
        subtitle="Internal operational KPIs require OMS/app telemetry and cannot be computed from public reviews",
    ):
        st.dataframe(pd.DataFrame(kpis), hide_index=True, width="stretch")

    render_final_verdict_cards(verdict)

    render_takeaway_and_footnote(
        takeaway="Phase 1 fixes post-purchase trust (Months 1–2) before scaling 60-minute Try & Swap across Bengaluru, Mumbai, and Delhi NCR.",
        footnote="15% baseline share and ₹30 Cr budget are case-study assumptions; operational KPIs require internal SNITCH telemetry.",
    )
