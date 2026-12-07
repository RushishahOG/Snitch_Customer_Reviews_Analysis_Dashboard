"""Pages 1, 2 & 12: Executive Overview, Data Quality & Raw Review Explorer."""

from typing import Any
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ui import (
    ACCENT_COLOR,
    SENTIMENT_COLORS,
    SEVERITY_COLORS,
    apply_snitch_plotly_template,
    get_cached_file_bytes,
    render_chart_card,
    render_donut_chart,
    render_final_verdict_cards,
    render_insight_brief,
    render_kpi_card,
    render_page_header,
    render_platform_stacked_bar,
    render_takeaway_and_footnote,
)


def render_executive_overview(data: dict[str, Any]) -> None:
    quality = data["quality_report"]
    pos_df = data["pos_themes_df"]
    neg_df = data["neg_problems_df"]
    diagnosis = data["diagnosis"]
    verdict = data["verdict"]
    export_paths = data.get("export_paths", {})

    raw_df = data["cleaned_df"]
    retained_all = raw_df[raw_df["is_retained"]].copy()

    # Apply working sidebar filters
    sel_sources = st.session_state.get("filter_sources") or sorted(retained_all["source"].unique().tolist())
    sel_sents = st.session_state.get("filter_sentiments") or ["Positive", "Negative", "Mixed", "Neutral"]
    filtered = retained_all[
        retained_all["source"].isin(sel_sources) & retained_all["sentiment"].isin(sel_sents)
    ]

    _, right_col = render_page_header(
        title="Executive overview",
        subtitle="Customer review intelligence for SNITCH (Trustpilot & MouthShut) mapped to Snitch Now 60-minute delivery strategy.",
        icon="◈",
    )
    with right_col:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("↻ Reset", width="stretch", key="exec_reset"):
                st.session_state["filter_sources"] = sorted(retained_all["source"].unique().tolist())
                st.session_state["filter_sentiments"] = ["Positive", "Negative", "Mixed", "Neutral"]
                st.rerun()
        with b2:
            docx_p = export_paths.get("final_docx_report")
            pdf_p = export_paths.get("final_pdf_report")
            with st.popover("↓ Final Analysis", width="stretch"):
                st.caption("Download complete consulting report")
                if pdf_p and pdf_p.exists():
                    st.download_button(
                        "PDF Report (.pdf)",
                        get_cached_file_bytes(str(pdf_p), pdf_p.stat().st_mtime),
                        file_name=pdf_p.name,
                        mime="application/pdf",
                        icon=":material/picture_as_pdf:",
                        type="primary",
                        width="stretch",
                        key="exec_export_pdf",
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
                        key="exec_export_docx",
                    )

    n_filtered = len(filtered)
    tp_raw = quality["source_distribution_raw"].get("Trustpilot", 0)
    ms_raw = quality["source_distribution_raw"].get("MouthShut", 0)
    tp_ret = int((filtered["source"] == "Trustpilot").sum())
    ms_ret = int((filtered["source"] == "MouthShut").sum())

    pos_cnt = int((filtered["sentiment"] == "Positive").sum())
    neg_cnt = int((filtered["sentiment"] == "Negative").sum())
    mix_cnt = int((filtered["sentiment"] == "Mixed").sum())
    pos_pct = round(pos_cnt / max(n_filtered, 1) * 100, 1)

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card(
            label="Retained reviews",
            value=n_filtered,
            context_pill=f"{quality['total_reviews_received']} raw · {quality['duplicate_reviews']} near-dups excluded",
            icon="▤",
            help_text="Reviews retained after deduplication and spam/empty checks.",
        )
    with c2:
        render_kpi_card(
            label="Platform split",
            value=f"{tp_ret} / {ms_ret}",
            context_pill=f"TP {tp_raw} raw · MS {ms_raw} raw ({quality['source_distribution_retained'].get('MouthShut', 0)} ret.)",
            icon="⇄",
            help_text="Trustpilot (111 raw/111 retained) and MouthShut (28 raw/26 retained) are not equally representative.",
        )
    with c3:
        render_kpi_card(
            label="Positive share",
            value=f"{pos_pct}%",
            context_pill=f"{pos_cnt} of {n_filtered} retained",
            icon="✦",
            help_text="Share of retained reviews classified as purely Positive.",
            pill_tone="positive",
        )
    with c4:
        render_kpi_card(
            label="Negative + Mixed",
            value=neg_cnt + mix_cnt,
            context_pill=f"Negative: {neg_cnt} · Mixed: {mix_cnt}",
            icon="⚑",
            help_text="Reviews expressing dissatisfaction or mixed positive/negative clauses.",
            pill_tone="negative",
        )
    with c5:
        render_kpi_card(
            label="Snitch Now target",
            value="15% → 40%",
            context_pill="Assumption · ₹30 Cr · ≤3 cities",
            icon="◎",
            help_text="15% baseline and ₹30 Cr budget are case-study assumptions, not observed review metrics.",
            pill_tone="accent",
        )

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    top_pos = pos_df.iloc[0]["theme"] if not pos_df.empty else "N/A"
    top_pos_cnt = int(pos_df.iloc[0]["positive_review_count"]) if not pos_df.empty else 0
    top_neg = neg_df.iloc[0]["problem"] if not neg_df.empty else "N/A"
    top_neg_cnt = int(neg_df.iloc[0]["complaint_count"]) if not neg_df.empty else 0

    col_a, col_b = st.columns([1.25, 1.0])
    with col_a:
        brief_items = [
            (
                "✦",
                f"<strong>Most appreciated attribute:</strong> {top_pos} appears in <strong>{top_pos_cnt}</strong> positive reviews.",
            ),
            (
                "⚑",
                f"<strong>Top critical pain point:</strong> {top_neg} accounts for <strong>{top_neg_cnt}</strong> complaints.",
            ),
            (
                "◆",
                f"<strong>Core diagnosis ({diagnosis.get('supporting_count', 0)}/{quality['reviews_retained_for_analysis']} = {diagnosis.get('pct_of_retained', 0)}%):</strong> {diagnosis.get('primary_problem', '')}",
            ),
            (
                "◎",
                f"<strong>Primary strategic opportunity:</strong> {data['strategy_pack']['strategy']['name']}.",
            ),
        ]
        render_insight_brief(
            title="Insight brief",
            subtitle="Key evidence-backed findings across retained customer reviews",
            items=brief_items,
        )

    with col_b:
        with render_chart_card(
            title="Sentiment distribution",
            subtitle="Clause-aware classification across filtered reviews",
        ):
            s_counts = filtered["sentiment"].value_counts()
            order = [s for s in ("Positive", "Mixed", "Negative", "Neutral") if s in s_counts.index]
            fig_donut = render_donut_chart(
                labels=order,
                values=[int(s_counts[s]) for s in order],
                center_value=str(n_filtered),
                center_label="reviews",
                color_map=SENTIMENT_COLORS,
                height=300,
            )
            st.plotly_chart(fig_donut, width="stretch")

    col_c, col_d = st.columns([1.0, 1.0])
    with col_c:
        with render_chart_card(
            title="Platform sentiment comparison",
            subtitle="100% stacked share by source (sample sizes shown)",
        ):
            st.plotly_chart(render_platform_stacked_bar(filtered, height=300), width="stretch")

    with col_d:
        with render_chart_card(
            title="Top customer pain points",
            subtitle="Complaint volume colored by operational severity",
        ):
            top_neg_df = neg_df.head(6).sort_values("complaint_count", ascending=True).copy()
            short_y = top_neg_df["problem"].apply(lambda s: s[:26] + ("…" if len(s) > 26 else ""))
            fig_bar = go.Figure(
                go.Bar(
                    x=top_neg_df["complaint_count"],
                    y=short_y,
                    orientation="h",
                    marker_color=[SEVERITY_COLORS.get(s, ACCENT_COLOR) for s in top_neg_df["severity"]],
                    text=top_neg_df["complaint_count"],
                    textposition="outside",
                    hovertext=top_neg_df["problem"],
                )
            )
            apply_snitch_plotly_template(
                fig_bar,
                height=300,
                margin=dict(t=16, b=24, l=12, r=34),
            )
            fig_bar.update_layout(showlegend=False, xaxis=dict(range=[0, max(int(top_neg_df["complaint_count"].max()) + 14, 10)]))
            st.plotly_chart(fig_bar, width="stretch", config={"displayModeBar": False})

    render_final_verdict_cards(verdict)

    if export_paths:
        with st.expander("Additional downloadable reports & datasets"):
            d1, d2, d3 = st.columns(3)
            pdf_p = export_paths.get("pdf_report")
            md_p = export_paths.get("markdown_report")
            xlsx_p = export_paths.get("cleaned_xlsx")
            if pdf_p and pdf_p.exists():
                d1.download_button("Download PDF report", pdf_p.read_bytes(), file_name=pdf_p.name, mime="application/pdf")
            if md_p and md_p.exists():
                d2.download_button("Download Markdown report", md_p.read_bytes(), file_name=md_p.name, mime="text/markdown")
            if xlsx_p and xlsx_p.exists():
                d3.download_button("Download cleaned Excel", xlsx_p.read_bytes(), file_name=xlsx_p.name)

    render_takeaway_and_footnote(
        takeaway="SNITCH wins on design & fabric appeal, but post-purchase trust failures (support, returns, refunds, missing items) block direct-channel repeat orders.",
        footnote="Data source: 139 raw reviews (Trustpilot 111 raw/111 retained; MouthShut 28 raw/26 retained). Fast-delivery 15% → 40% share & ₹30 Cr budget are case-study assumptions.",
    )


def render_data_quality(data: dict[str, Any]) -> None:
    q = data["quality_report"]
    df = data["cleaned_df"]
    export_paths = data.get("export_paths", {})

    _, right_col = render_page_header(
        title="Data quality",
        subtitle="Completeness, deduplication, language detection, and text-length checks before NLP.",
        icon="▤",
    )
    with right_col:
        csv_p = export_paths.get("cleaned_csv")
        if csv_p and csv_p.exists():
            st.download_button(
                "↓ Export cleaned CSV",
                csv_p.read_bytes(),
                file_name=csv_p.name,
                mime="text/csv",
                width="stretch",
                key="dq_export_csv",
            )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            label="Reviews received",
            value=q["total_reviews_received"],
            context_pill="Trustpilot 111 · MouthShut 28 raw",
            icon="▤",
            help_text="Total rows loaded from snitch_combined_reviews.xls.",
        )
    with c2:
        render_kpi_card(
            label="Retained for NLP",
            value=q["reviews_retained_for_analysis"],
            context_pill=f"{round(q['reviews_retained_for_analysis']/max(q['total_reviews_received'],1)*100,1)}% retention rate",
            icon="✓",
            help_text="Unique, non-empty, non-spam reviews used in all downstream modules.",
            pill_tone="positive",
        )
    with c3:
        render_kpi_card(
            label="Duplicates excluded",
            value=q["duplicate_reviews"],
            context_pill=f"Exact: {q['exact_duplicates']} · Near: {q['near_duplicates']}",
            icon="⧉",
            help_text="Near-duplicates detected via TF-IDF cosine similarity >= 0.88.",
            pill_tone="mixed",
        )
    with c4:
        render_kpi_card(
            label="Empty / Spam",
            value=f"{q['empty_or_missing_reviews']} / {q['suspected_spam']}",
            context_pill="0 exclusions for empty or spam",
            icon="⚑",
            help_text="Reviews missing text or flagged as promotional/gibberish.",
        )

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    col1, col2 = st.columns([1.1, 1.0])
    with col1:
        with render_chart_card(
            title="Raw vs. retained by source",
            subtitle="MouthShut lost 2 near-duplicates during cleaning",
        ):
            src_rows = []
            for src in ("Trustpilot", "MouthShut"):
                src_rows.append({"Source": src, "Stage": "Raw", "Reviews": q["source_distribution_raw"].get(src, 0)})
                src_rows.append({"Source": src, "Stage": "Retained", "Reviews": q["source_distribution_retained"].get(src, 0)})
            src_df = pd.DataFrame(src_rows)
            fig = px.bar(
                src_df,
                x="Source",
                y="Reviews",
                color="Stage",
                barmode="group",
                text="Reviews",
                color_discrete_sequence=["#8A8378", ACCENT_COLOR],
            )
            apply_snitch_plotly_template(fig, height=300, legend_position="top")
            st.plotly_chart(fig, width="stretch")

    with col2:
        with render_chart_card(
            title="Detected language",
            subtitle="Offline script & token-ratio classification",
        ):
            lang_items = list(q["language_distribution"].items())
            fig_lang = render_donut_chart(
                labels=[k for k, _ in lang_items],
                values=[int(v) for _, v in lang_items],
                center_value=str(q["total_reviews_received"]),
                center_label="total",
                height=300,
            )
            st.plotly_chart(fig_lang, width="stretch")

    wc = q["word_count_stats"]
    cc = q["character_count_stats"]
    with render_chart_card(
        title="Review length summary (retained reviews)",
        subtitle="Word and character distribution across the 137 cleaned reviews",
    ):
        len_df = pd.DataFrame(
            [
                {"Metric": "Word count", "Mean": wc["mean"], "Median": wc["median"], "Min": wc["min"], "Max": wc["max"]},
                {"Metric": "Character count", "Mean": cc["mean"], "Median": cc["median"], "Min": cc["min"], "Max": cc["max"]},
            ]
        )
        st.dataframe(len_df, hide_index=True, width="stretch")

    with render_chart_card(
        title="Preprocessing audit table",
        subtitle="Inspect status, flags, and normalized text for all 139 raw records",
    ):
        st.dataframe(
            df[["review_id", "source", "preprocessing_status", "detected_language", "word_count", "duplicate_flag", "spam_flag", "normalized_text"]],
            hide_index=True,
            width="stretch",
            height=360,
            column_config={
                "review_id": st.column_config.TextColumn("ID", width="small"),
                "source": st.column_config.TextColumn("Source", width="small"),
                "preprocessing_status": st.column_config.TextColumn("Status", width="medium"),
                "detected_language": st.column_config.TextColumn("Language", width="small"),
                "word_count": st.column_config.NumberColumn("Words", width="small"),
                "duplicate_flag": st.column_config.CheckboxColumn("Dup", width="small"),
                "spam_flag": st.column_config.CheckboxColumn("Spam", width="small"),
                "normalized_text": st.column_config.TextColumn("Normalized text", width="large"),
            },
        )

    render_takeaway_and_footnote(
        takeaway=q["exclusion_explanation"],
        footnote="Original review_text is preserved untouched; all NLP modules run on the 137 retained reviews.",
    )


def render_raw_explorer(data: dict[str, Any]) -> None:
    df = data["cleaned_df"].copy()
    mentions_df = data["aspect_mentions_df"]

    _, right_col = render_page_header(
        title="Review explorer",
        subtitle="Search and audit original customer reviews with sidebar Source, Sentiment, and Aspect filters.",
        icon="⌕",
    )
    with right_col:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("↻ Reset", width="stretch", key="raw_reset"):
                st.session_state["filter_sources"] = sorted(df["source"].dropna().unique().tolist())
                st.session_state["filter_sentiments"] = ["Positive", "Negative", "Mixed", "Neutral"]
                st.session_state["filter_aspect"] = "All"
                st.rerun()
        with b2:
            st.download_button(
                "↓ CSV",
                df.to_csv(index=False).encode("utf-8-sig"),
                file_name="snitch_reviews_filtered.csv",
                mime="text/csv",
                width="stretch",
                key="raw_export",
            )

    f1, f2 = st.columns([2.2, 1.0])
    search_q = f1.text_input("Search original review text", placeholder="Type a keyword, e.g. refund, fit, shirt, delivery...")
    scope = f2.segmented_control("Dataset scope", ["Retained only", "All rows"], default="Retained only", key="raw_scope")

    sel_sources = st.session_state.get("filter_sources") or sorted(df["source"].dropna().unique().tolist())
    sel_sents = st.session_state.get("filter_sentiments") or ["Positive", "Negative", "Mixed", "Neutral"]
    sel_aspect = st.session_state.get("filter_aspect", "All")

    filtered = df[df["is_retained"]] if scope != "All rows" else df
    filtered = filtered[filtered["source"].isin(sel_sources) & filtered["sentiment"].isin(sel_sents)]
    if sel_aspect != "All" and not mentions_df.empty:
        matching_ids = set(mentions_df[mentions_df["aspect"] == sel_aspect]["review_id"].astype(str))
        filtered = filtered[filtered["review_id"].astype(str).isin(matching_ids)]
    if search_q.strip():
        filtered = filtered[filtered["review_text"].astype(str).str.contains(search_q.strip(), case=False, na=False)]

    with render_chart_card(
        title=f"Matching reviews ({len(filtered)} of {len(df)})",
        subtitle="Use the sidebar to filter by Source, Sentiment, or Aspect",
    ):
        st.dataframe(
            filtered[["review_id", "source", "sentiment", "sentiment_confidence", "detected_language", "word_count", "review_text", "source_url"]],
            hide_index=True,
            width="stretch",
            height=480,
            column_config={
                "review_id": st.column_config.TextColumn("ID", width="small"),
                "source": st.column_config.TextColumn("Source", width="small"),
                "sentiment": st.column_config.TextColumn("Sentiment", width="small"),
                "sentiment_confidence": st.column_config.ProgressColumn("Confidence", min_value=0.0, max_value=1.0, format="%.2f"),
                "detected_language": st.column_config.TextColumn("Language", width="small"),
                "word_count": st.column_config.NumberColumn("Words", width="small"),
                "review_text": st.column_config.TextColumn("Original review", width="large"),
                "source_url": st.column_config.LinkColumn("Source URL", display_text="Open"),
            },
        )
