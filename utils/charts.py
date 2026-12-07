"""Reusable Plotly charts for the Streamlit BI dashboard (Light & Dark adaptive)."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from ui import (
    ACCENT_COLOR,
    CHART_PALETTE,
    SENTIMENT_COLORS,
    SEVERITY_COLORS,
    apply_snitch_plotly_template,
    get_theme_tokens,
)


def confidence_histogram(df: pd.DataFrame) -> go.Figure:
    fig = px.histogram(
        df,
        x="sentiment_confidence",
        color="sentiment",
        nbins=15,
        color_discrete_map=SENTIMENT_COLORS,
    )
    fig.update_layout(xaxis_title="Confidence score", yaxis_title="Reviews")
    return apply_snitch_plotly_template(fig, height=300, legend_position="top")


def aspect_heatmap(aspect_summary_df: pd.DataFrame) -> go.Figure:
    if aspect_summary_df.empty:
        return apply_snitch_plotly_template(go.Figure(), height=420)
    t = get_theme_tokens()
    top = aspect_summary_df.head(16).copy()
    z_data = top[["positive_mentions", "negative_mentions", "mixed_mentions", "neutral_mentions"]].values
    fig = go.Figure(
        data=go.Heatmap(
            z=z_data,
            x=["Positive", "Negative", "Mixed", "Neutral"],
            y=top["aspect"],
            colorscale=[[0.0, t["surface"]], [0.35, "#E8A33D"], [1.0, "#E06F3A"]],
            text=z_data,
            texttemplate="%{text}",
            showscale=False,
        )
    )
    return apply_snitch_plotly_template(
        fig,
        height=460,
        margin=dict(t=16, b=24, l=12, r=16),
    )


def negative_problems_bar(problems_df: pd.DataFrame) -> go.Figure:
    ordered = problems_df.sort_values("complaint_count", ascending=True).copy()
    short_y = ordered["problem"].apply(lambda s: s[:28] + ("…" if len(s) > 28 else ""))
    fig = go.Figure(
        go.Bar(
            x=ordered["complaint_count"],
            y=short_y,
            orientation="h",
            marker_color=[SEVERITY_COLORS.get(s, ACCENT_COLOR) for s in ordered["severity"]],
            text=ordered["complaint_count"],
            textposition="outside",
            hovertext=ordered["problem"],
        )
    )
    max_x = max(int(ordered["complaint_count"].max()), 10) + 14
    fig = apply_snitch_plotly_template(
        fig,
        height=360,
        margin=dict(t=16, b=24, l=12, r=32),
    )
    fig.update_layout(showlegend=False, xaxis=dict(range=[0, max_x]))
    return fig


def impact_effort_scatter(prio_df: pd.DataFrame) -> go.Figure:
    if prio_df.empty:
        return apply_snitch_plotly_template(go.Figure(), height=420)
    t = get_theme_tokens()
    fig = px.scatter(
        prio_df,
        x="effort_score",
        y="impact_score",
        size="priority_score",
        color="category",
        color_discrete_sequence=CHART_PALETTE,
        text=prio_df["problem"].apply(lambda s: s[:28] + ("…" if len(s) > 28 else "")),
        range_x=[1.3, 4.7],
        range_y=[2.6, 5.4],
    )
    positions = ["top right", "bottom right", "middle right", "top left", "bottom center", "top center", "bottom left", "middle left"]
    text_pos = [positions[i % len(positions)] for i in range(len(prio_df))]
    fig.update_traces(textposition=text_pos, textfont=dict(size=10.5, color=t["text"]))
    fig.add_vline(x=3.0, line_dash="dash", line_color=t["muted"], line_width=1)
    fig.add_hline(y=4.0, line_dash="dash", line_color=t["muted"], line_width=1)
    fig.update_layout(
        xaxis_title="Implementation effort (1 = Low, 5 = High)",
        yaxis_title="Customer & Snitch Now impact (1 = Low, 5 = High)",
    )
    return apply_snitch_plotly_template(
        fig,
        height=440,
        legend_position="top",
        margin=dict(t=64, b=36, l=48, r=24),
    )


def journey_bar_chart(journey_df: pd.DataFrame) -> go.Figure:
    melted = journey_df.melt(
        id_vars=["stage"],
        value_vars=["positive_mentions", "negative_mixed_mentions"],
        var_name="polarity",
        value_name="mentions",
    )
    melted["polarity"] = melted["polarity"].replace(
        {"positive_mentions": "Positive", "negative_mixed_mentions": "Negative / Mixed"}
    )
    fig = px.bar(
        melted,
        x="stage",
        y="mentions",
        color="polarity",
        barmode="group",
        color_discrete_map={"Positive": SENTIMENT_COLORS["Positive"], "Negative / Mixed": SENTIMENT_COLORS["Negative"]},
    )
    fig.update_layout(xaxis_tickangle=-28, xaxis_title="", yaxis_title="Supporting reviews")
    return apply_snitch_plotly_template(
        fig,
        height=420,
        legend_position="top",
        margin=dict(t=40, b=90, l=40, r=20),
    )
