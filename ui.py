"""Shared UI theme, layout, card, and Plotly chart helpers for SNITCH Intelligence.

Uses Streamlit CSS variables so both Dark mode and Light mode stay 100% consistent.
"""

from contextlib import contextmanager
from html import escape
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ACCENT_COLOR = "#E06F3A"
CHART_PALETTE = ["#E06F3A", "#1F9E93", "#7B74E8", "#8A8378"]

SENTIMENT_COLORS = {
    "Positive": "#2FB58A",
    "Negative": "#E5605A",
    "Mixed": "#E8A33D",
    "Neutral": "#8A8378",
}

SEVERITY_COLORS = {
    "Critical": "#E5605A",
    "High": "#E06F3A",
    "Medium": "#E8A33D",
    "Low": "#2FB58A",
}


@st.cache_data(ttl=3600, show_spinner=False)
def get_cached_file_bytes(path_str: str, mtime: float) -> bytes:
    """Cache file bytes in memory keyed by path and mtime to avoid repeated disk reads on reruns."""
    from pathlib import Path
    return Path(path_str).read_bytes()


def is_dark_theme() -> bool:
    """Detect active theme using backgroundColor luminance when available, defaulting to Dark."""
    try:
        theme = st.context.theme
        bg = theme.get("backgroundColor") if hasattr(theme, "get") else getattr(theme, "backgroundColor", None)
        if isinstance(bg, str) and bg.startswith("#") and len(bg) == 7:
            r, g, b = int(bg[1:3], 16), int(bg[3:5], 16), int(bg[5:7], 16)
            luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            return luminance < 0.5
    except Exception:
        pass
    return True


def get_theme_tokens() -> dict[str, str]:
    """Return adaptive color tokens for Plotly & inline styles."""
    if is_dark_theme():
        return {
            "bg": "#151310",
            "surface": "#1B1713",
            "text": "#F1EADF",
            "muted": "#968F85",
            "border": "#332E28",
            "divider": "#26221D",
            "grid": "#2A2520",
        }
    return {
        "bg": "#FAF7F2",
        "surface": "#FFFFFF",
        "text": "#1C1915",
        "muted": "#6B6359",
        "border": "#E2DAD0",
        "divider": "#EDE7DF",
        "grid": "#EDE7DF",
    }


def inject_theme_css() -> None:
    """Inject minimal CSS using Streamlit's native theme variables for Light & Dark compatibility."""
    st.markdown(
        """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Instrument+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
html, body, [class*="css"] {
    font-family: 'Instrument Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 15px;
    color: var(--text-color);
}
.block-container {
    max-width: 1400px;
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
}
[data-testid="stHorizontalBlock"] {
    gap: 16px;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: var(--secondary-background-color);
    border: 1px solid color-mix(in srgb, var(--text-color) 16%, transparent) !important;
    border-radius: 12px !important;
    box-shadow: none !important;
}
.stButton button,
[data-testid="stDownloadButton"] button,
[data-testid="stDownloadButton"] a,
[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-primary"],
[data-testid="stBaseLinkButton-secondary"],
[data-testid="stBaseLinkButton-primary"] {
    border-radius: 10px !important;
    border: 1px solid color-mix(in srgb, var(--text-color) 24%, transparent) !important;
    background-color: var(--secondary-background-color) !important;
    color: var(--text-color) !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    padding: 0.5rem 0.95rem !important;
    box-shadow: none !important;
    transition: border-color 0.15s ease, background-color 0.15s ease !important;
}
[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"],
[data-testid="stSidebar"] [data-testid="stBaseLinkButton-secondary"] {
    background-color: var(--background-color) !important;
    border: 1px solid color-mix(in srgb, var(--text-color) 26%, transparent) !important;
}
.stButton button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stDownloadButton"] a:hover,
[data-testid="stBaseButton-secondary"]:hover,
[data-testid="stBaseLinkButton-secondary"]:hover {
    border-color: #E06F3A !important;
    background-color: rgba(224, 111, 58, 0.12) !important;
    color: var(--text-color) !important;
}
[data-testid="stBaseButton-primary"],
[data-testid="stBaseLinkButton-primary"],
[data-testid="stDownloadButton"] button[kind="primary"] {
    background-color: #E06F3A !important;
    border-color: #E06F3A !important;
    color: #FFFFFF !important;
}
[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseLinkButton-primary"]:hover,
[data-testid="stDownloadButton"] button[kind="primary"]:hover {
    background-color: #C95E2C !important;
    border-color: #C95E2C !important;
    color: #FFFFFF !important;
}
.snitch-page-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: clamp(26px, 4.2vw, 40px);
    font-weight: 600;
    line-height: 1.12;
    letter-spacing: -0.02em;
    color: var(--text-color);
    margin: 0 0 6px 0;
    overflow-wrap: break-word;
}
.snitch-page-subtitle {
    font-size: clamp(13.5px, 1.8vw, 15px);
    color: color-mix(in srgb, var(--text-color) 64%, transparent);
    margin: 0 0 18px 0;
    line-height: 1.45;
}
.snitch-kpi-card {
    background-color: var(--secondary-background-color);
    border: 1px solid color-mix(in srgb, var(--text-color) 16%, transparent);
    border-radius: 12px;
    padding: 15px 16px;
    min-height: 154px;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
}
.snitch-kpi-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    color: color-mix(in srgb, var(--text-color) 64%, transparent);
    font-size: 13px;
    font-weight: 500;
}
.snitch-kpi-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    white-space: nowrap;
}
.snitch-kpi-help {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 16px;
    height: 16px;
    border-radius: 999px;
    border: 1px solid color-mix(in srgb, var(--text-color) 20%, transparent);
    color: color-mix(in srgb, var(--text-color) 64%, transparent);
    font-size: 11px;
    cursor: help;
    flex-shrink: 0;
}
.snitch-kpi-value {
    font-family: 'Fraunces', Georgia, serif;
    font-size: clamp(24px, 2.0vw, 32px);
    font-weight: 600;
    line-height: 1.15;
    color: var(--text-color);
    margin: 8px 0 6px 0;
    white-space: nowrap;
}
.snitch-pill {
    display: inline-block;
    width: fit-content;
    max-width: 100%;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 500;
    line-height: 1.3;
    border: 1px solid color-mix(in srgb, var(--text-color) 16%, transparent);
    background-color: var(--background-color);
    color: color-mix(in srgb, var(--text-color) 68%, transparent);
}
.snitch-pill-positive {
    color: #2FB58A;
    border-color: rgba(47, 181, 138, 0.35);
    background-color: rgba(47, 181, 138, 0.10);
}
.snitch-pill-negative {
    color: #E5605A;
    border-color: rgba(229, 96, 90, 0.35);
    background-color: rgba(229, 96, 90, 0.10);
}
.snitch-pill-mixed {
    color: #E8A33D;
    border-color: rgba(232, 163, 61, 0.35);
    background-color: rgba(232, 163, 61, 0.10);
}
.snitch-pill-accent {
    color: #E06F3A;
    border-color: rgba(224, 111, 58, 0.35);
    background-color: rgba(224, 111, 58, 0.10);
}
.snitch-card-title {
    font-family: 'Fraunces', Georgia, serif;
    font-size: 17px;
    font-weight: 600;
    color: var(--text-color);
    margin: 0 0 2px 0;
}
.snitch-card-subtitle {
    font-size: 13.5px;
    color: color-mix(in srgb, var(--text-color) 64%, transparent);
    margin: 0 0 12px 0;
}
.snitch-brief-row {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 0;
    border-bottom: 1px solid color-mix(in srgb, var(--text-color) 10%, transparent);
    font-size: 14.5px;
    line-height: 1.45;
    color: var(--text-color);
}
.snitch-brief-row:last-child {
    border-bottom: none;
    padding-bottom: 2px;
}
.snitch-brief-icon {
    flex-shrink: 0;
    font-size: 15px;
    margin-top: 1px;
    color: #E06F3A;
}
.snitch-takeaway {
    background-color: var(--secondary-background-color);
    border: 1px solid color-mix(in srgb, var(--text-color) 16%, transparent);
    border-left: 3px solid #E06F3A;
    border-radius: 12px;
    padding: 12px 16px;
    font-size: 14.5px;
    color: var(--text-color);
    margin-top: 14px;
}
.snitch-footnote {
    font-size: 12.5px;
    color: color-mix(in srgb, var(--text-color) 60%, transparent);
    margin-top: 8px;
}
.snitch-quote {
    border-left: 2px solid color-mix(in srgb, var(--text-color) 20%, transparent);
    padding: 6px 12px;
    margin: 6px 0;
    color: var(--text-color);
    font-size: 14px;
    line-height: 1.45;
    overflow-wrap: anywhere;
}
/* Responsive charts & tables: prevent horizontal page overflow */
.js-plotly-plot, .plot-container, [data-testid="stPlotlyChart"] {
    max-width: 100% !important;
    overflow: hidden !important;
}
[data-testid="stDataFrame"] {
    max-width: 100% !important;
    overflow-x: auto !important;
}
/* Tablet breakpoint (<= 1024px): wrap multi-column rows cleanly */
@media (max-width: 1024px) {
    .block-container {
        padding-left: 1.25rem !important;
        padding-right: 1.25rem !important;
    }
    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 12px !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        min-width: calc(50% - 10px) !important;
        flex: 1 1 calc(50% - 10px) !important;
    }
    .snitch-kpi-card {
        min-height: 136px;
    }
}
/* Mobile breakpoint (<= 640px): single-column stack & 44px touch targets */
@media (max-width: 640px) {
    .block-container {
        padding-top: 0.9rem !important;
        padding-left: 0.85rem !important;
        padding-right: 0.85rem !important;
        padding-bottom: 2rem !important;
    }
    [data-testid="stHorizontalBlock"] {
        gap: 10px !important;
    }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        min-width: 100% !important;
        flex: 1 1 100% !important;
    }
    .snitch-kpi-card {
        min-height: auto;
        padding: 13px 14px;
    }
    .snitch-kpi-value {
        font-size: 26px;
        margin: 6px 0 4px 0;
    }
    .stButton button,
    [data-testid="stDownloadButton"] button,
    [data-testid="stDownloadButton"] a,
    [data-testid="stBaseButton-secondary"],
    [data-testid="stBaseButton-primary"],
    [data-testid="stBaseLinkButton-secondary"],
    [data-testid="stBaseLinkButton-primary"] {
        min-height: 44px !important;
        width: 100% !important;
    }
}
</style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(
    title: str,
    subtitle: str,
    icon: str = "",
) -> tuple[Any, Any]:
    """Render icon + 40px Fraunces title + muted subtitle, returning (left, right) columns."""
    left, right = st.columns([3.2, 1.3], vertical_alignment="center")
    with left:
        prefix = f"{escape(icon)} " if icon else ""
        st.markdown(
            f'<h1 class="snitch-page-title">{prefix}{escape(title)}</h1>'
            f'<p class="snitch-page-subtitle">{escape(subtitle)}</p>',
            unsafe_allow_html=True,
        )
    return left, right


def render_kpi_card(
    label: str,
    value: str | int | float,
    context_pill: str,
    icon: str = "",
    help_text: str = "",
    pill_tone: str = "neutral",
) -> None:
    """Render an equal-height bordered KPI card (zero leading indentation so Markdown never treats HTML as code)."""
    tone_cls = {
        "positive": "snitch-pill-positive",
        "negative": "snitch-pill-negative",
        "mixed": "snitch-pill-mixed",
        "accent": "snitch-pill-accent",
    }.get(pill_tone, "")

    help_html = (
        f'<span class="snitch-kpi-help" title="{escape(help_text)}">?</span>'
        if help_text
        else ""
    )
    icon_html = f"<span>{escape(icon)}</span>" if icon else ""

    html_str = (
        f'<div class="snitch-kpi-card">'
        f'<div class="snitch-kpi-head">'
        f'<span class="snitch-kpi-label">{icon_html}<span>{escape(label)}</span></span>'
        f"{help_html}"
        f"</div>"
        f'<div class="snitch-kpi-value">{escape(str(value))}</div>'
        f'<div class="snitch-pill {tone_cls}">{escape(context_pill)}</div>'
        f"</div>"
    )
    st.markdown(html_str, unsafe_allow_html=True)


@contextmanager
def render_chart_card(title: str, subtitle: str = ""):
    """Bordered card container with 17px title and muted subtitle."""
    with st.container(border=True):
        st.markdown(f'<div class="snitch-card-title">{escape(title)}</div>', unsafe_allow_html=True)
        if subtitle:
            st.markdown(f'<div class="snitch-card-subtitle">{escape(subtitle)}</div>', unsafe_allow_html=True)
        yield


def render_insight_brief(
    title: str,
    subtitle: str,
    items: list[tuple[str, str]],
) -> None:
    """Render a single bordered Insight Brief card with icon + sentence rows."""
    with render_chart_card(title, subtitle):
        rows_html = "".join(
            f'<div class="snitch-brief-row">'
            f'<span class="snitch-brief-icon">{escape(icon)}</span>'
            f"<span>{text_html}</span>"
            f"</div>"
            for icon, text_html in items
        )
        st.markdown(rows_html, unsafe_allow_html=True)


def render_final_verdict_cards(verdict: dict[str, Any]) -> None:
    """Render the Final Verdict as two bordered cards in sentence case."""
    c1, c2 = st.columns(2)
    with c1:
        with render_chart_card(
            "Final verdict: diagnosis",
            "What is broken and what evidence supports it",
        ):
            html1 = (
                f'<div class="snitch-brief-row"><span class="snitch-brief-icon">◆</span><span><strong>Core problem:</strong> {escape(verdict.get("core_problem", ""))}</span></div>'
                f'<div class="snitch-brief-row"><span class="snitch-brief-icon">◈</span><span><strong>Strongest evidence:</strong> {escape(verdict.get("strongest_evidence", ""))}</span></div>'
                f'<div class="snitch-brief-row"><span class="snitch-brief-icon">↳</span><span><strong>Root-cause hypothesis:</strong> {escape(verdict.get("root_cause_hypothesis", ""))}</span></div>'
            )
            st.markdown(html1, unsafe_allow_html=True)
    with c2:
        with render_chart_card(
            "Final verdict: action & metrics",
            "Recommended Snitch Now strategy and target guardrails",
        ):
            html2 = (
                f'<div class="snitch-brief-row"><span class="snitch-brief-icon">◎</span><span><strong>Recommended solution:</strong> {escape(verdict.get("recommended_solution", ""))}</span></div>'
                f'<div class="snitch-brief-row"><span class="snitch-brief-icon">↗</span><span><strong>Primary metric (case-study assumption):</strong> {escape(verdict.get("primary_metric", ""))}</span></div>'
                f'<div class="snitch-brief-row"><span class="snitch-brief-icon">▣</span><span><strong>Guardrail metric:</strong> {escape(verdict.get("guardrail_metric", ""))}</span></div>'
            )
            st.markdown(html2, unsafe_allow_html=True)


def render_takeaway_and_footnote(takeaway: str, footnote: str) -> None:
    """Render one-line takeaway banner and muted data-source footnote."""
    st.markdown(
        f'<div class="snitch-takeaway"><strong>Takeaway:</strong> {escape(takeaway)}</div>'
        f'<div class="snitch-footnote">{escape(footnote)}</div>',
        unsafe_allow_html=True,
    )


def apply_snitch_plotly_template(
    fig: go.Figure,
    height: int = 340,
    legend_position: str = "top",
    margin: dict[str, int] | None = None,
) -> go.Figure:
    """Apply the unified adaptive Plotly template (Light/Dark) with transparent background and faint horizontal gridlines."""
    legend_cfg = (
        dict(orientation="h", yanchor="bottom", y=1.02, x=0.0, font=dict(color="#8A8378", size=12))
        if legend_position == "top"
        else dict(orientation="h", yanchor="top", y=-0.08, x=0.5, xanchor="center", font=dict(color="#8A8378", size=12))
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Instrument Sans, sans-serif", color="#8A8378", size=13),
        colorway=CHART_PALETTE,
        height=height,
        margin=margin or dict(t=36, b=28, l=16, r=16),
        legend=legend_cfg,
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            automargin=True,
            linecolor="rgba(138, 131, 120, 0.25)",
            tickfont=dict(color="#8A8378", size=12),
        ),
        yaxis=dict(
            showgrid=True,
            automargin=True,
            gridcolor="rgba(138, 131, 120, 0.16)",
            gridwidth=1,
            zeroline=False,
            tickfont=dict(color="#8A8378", size=12),
        ),
    )
    return fig


def render_donut_chart(
    labels: list[str],
    values: list[int],
    center_value: str,
    center_label: str,
    color_map: dict[str, str] | None = None,
    height: int = 320,
) -> go.Figure:
    """Thin-ring donut chart with total in centre and legend below."""
    t = get_theme_tokens()
    colors = [
        (color_map or {}).get(lbl, CHART_PALETTE[i % len(CHART_PALETTE)])
        for i, lbl in enumerate(labels)
    ]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.72,
                marker=dict(colors=colors, line=dict(color=t["surface"], width=2)),
                textinfo="percent",
                textposition="inside",
                textfont=dict(size=12, color="#FFFFFF"),
                hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
            )
        ]
    )
    fig.add_annotation(
        text=f"<b style='font-size:26px;color:{ACCENT_COLOR}'>{center_value}</b><br><span style='font-size:12px;color:#8A8378'>{center_label}</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
    )
    return apply_snitch_plotly_template(
        fig,
        height=height,
        legend_position="bottom",
        margin=dict(t=14, b=46, l=10, r=10),
    )


def render_platform_stacked_bar(df: pd.DataFrame, height: int = 320) -> go.Figure:
    """100% stacked bar chart comparing platforms with sample size n shown."""
    if df.empty:
        return apply_snitch_plotly_template(go.Figure(), height=height)

    totals = df.groupby("source").size().to_dict()
    grp = df.groupby(["source", "sentiment"]).size().reset_index(name="count")
    grp["total"] = grp["source"].map(totals)
    grp["pct"] = (grp["count"] / grp["total"] * 100).round(1)
    grp["source_label"] = grp["source"].apply(lambda s: f"{s} (n={totals.get(s, 0)})")

    fig = go.Figure()
    for sent in ("Positive", "Mixed", "Negative", "Neutral"):
        sub = grp[grp["sentiment"] == sent]
        if sub.empty:
            continue
        fig.add_trace(
            go.Bar(
                name=sent,
                x=sub["source_label"],
                y=sub["pct"],
                marker_color=SENTIMENT_COLORS[sent],
                text=sub.apply(lambda r: f"{r['pct']:.0f}% ({int(r['count'])})", axis=1),
                textposition="inside",
                insidetextanchor="middle",
                textfont=dict(color="#FFFFFF", size=12),
                hovertemplate="%{x}<br>" + sent + ": %{y:.1f}%<extra></extra>",
            )
        )

    fig.update_layout(barmode="stack", yaxis=dict(range=[0, 105], ticksuffix="%"))
    return apply_snitch_plotly_template(
        fig,
        height=height,
        legend_position="top",
        margin=dict(t=42, b=24, l=24, r=16),
    )
