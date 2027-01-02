"""Tasty Bytes — Fleet Profitability, Margin & Loyalty Analytics Dashboard.

Built with Streamlit and Apache ECharts on a dark graphite neutral ramp:
- URL-bound sidebar navigation and filters (`st.query_params`, `st.pills`, `st.multiselect`)
- Quiet graphite chrome with two-tone editorial headers, numbers-only stat cards,
  asymmetric wide-chart + ranked-list layouts, inline SQL popovers, and a metric drawer
- `st.connection("snowflake")` with 15-minute query caching (`ANALYST_ROLE`) and
  a verified Snowflake snapshot fallback when local secrets are not configured
"""

from __future__ import annotations

from html import escape

import pandas as pd
import streamlit as st

from charts import (
    render_benchmark_chart,
    render_live_brand_category_chart,
    render_live_monthly_trend_chart,
    render_margin_comparison_chart,
    render_rfm_recency_orders_chart,
)
from data import (
    METRIC_DEFINITIONS,
    SQL_BRAND_CATEGORY,
    SQL_FLEET_SUMMARY,
    SQL_MONTHLY_FLEET_TREND,
    SQL_RFM_SUMMARY,
    has_snowflake_secrets,
    load_data,
)

# Flat warm-amber Tasty Bytes brand mark (high contrast on dark sidebar & browser tabs)
BRAND_MARK_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">'
    '<rect width="24" height="24" rx="6" fill="#F5B942"/>'
    '<path fill="#0F0F10" d="M4.5 7.5A1.5 1.5 0 0 1 6 6h7.5A1.5 1.5 0 0 1 15 7.5V9h2.1c.5 0 .97.25 1.25.67l1.35 2.03c.2.3.3.65.3 1.01V15a1 1 0 0 1-1 1h-.65a2.25 2.25 0 0 1-4.2 0h-4.3a2.25 2.25 0 0 1-4.2 0H5.5a1 1 0 0 1-1-1V7.5Zm2.25 1v2.25h6V8.5h-6Zm9.25 2v2h2.2l-.85-1.28a.75.75 0 0 0-.62-.32H16v-.4Zm-8.25 4.25a1 1 0 1 0 0 2 1 1 0 0 0 0-2Zm8.5 0a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z"/>'
    "</svg>"
)

st.set_page_config(
    page_title="Tasty Bytes Analytics",
    page_icon=BRAND_MARK_SVG,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Dark graphite tokens & layout styling (4px grid, nested radii, hairline depth)
# ---------------------------------------------------------------------------
APP_STYLES = """
<style>
:root {
  --side: #0f0f10;
  --bg: #141415;
  --card: #19191b;
  --raised: #232325;
  --line: rgba(237, 237, 237, 0.08);
  --line-strong: rgba(237, 237, 237, 0.13);
  --ink: #ededed;
  --ink-2: #a1a1a6;
  --muted: #85858b;
  --dim: #626268;
  --accent: #f5b942;
  --ok: #4cc38a;
  --bad: #e5484d;
  --blue: #60a5fa;
  --violet: #a78bfa;
  --pink: #f472b6;
  --font: "Geist", system-ui, -apple-system, sans-serif;
  --mono: "Geist Mono", ui-monospace, SFMono-Regular, monospace;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
}

/* Main canvas & quiet sidebar */
[data-testid="stAppViewContainer"] {
  background-color: var(--bg);
}
section[data-testid="stSidebar"] {
  background-color: var(--side);
  border-right: 1px solid var(--line);
}

/* Navigation rows: 36px height, left-aligned icon + label column */
section[data-testid="stSidebar"] button[kind="tertiary"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-tertiary"] {
  justify-content: flex-start !important;
  text-align: left !important;
  height: 36px;
  min-height: 36px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid transparent;
  font-size: 14px;
  font-weight: 400;
  color: var(--ink-2);
  transition: background-color 150ms var(--ease), color 150ms var(--ease);
}
section[data-testid="stSidebar"] button[kind="tertiary"]:hover,
section[data-testid="stSidebar"] button[data-testid="stBaseButton-tertiary"]:hover {
  background: rgba(237, 237, 237, 0.04);
  color: var(--ink);
}
section[data-testid="stSidebar"] button[kind="secondary"],
section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {
  justify-content: flex-start !important;
  text-align: left !important;
  height: 36px;
  min-height: 36px;
  padding: 0 10px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  background: linear-gradient(180deg, #2a2a2d 0%, #1e1e21 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
  font-size: 14px;
  font-weight: 500;
  color: var(--ink);
}
section[data-testid="stSidebar"] button[data-testid^="stBaseButton-"] > div {
  justify-content: flex-start !important;
  width: 100%;
}

/* Primary button on dark: off-white fill, dark ink, zero glow */
button[kind="primary"],
button[data-testid="stBaseButton-primary"] {
  height: 34px;
  min-height: 34px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  background: #ededed;
  color: #141415;
  font-size: 13px;
  font-weight: 500;
  transition: background-color 140ms var(--ease), transform 140ms var(--ease);
}
button[kind="primary"]:hover,
button[data-testid="stBaseButton-primary"]:hover {
  background: #ffffff;
  color: #0f0f10;
}
button[kind="primary"]:active,
button[data-testid="stBaseButton-primary"]:active {
  transform: scale(0.98);
}

/* Secondary header ghost button */
button[kind="tertiary"],
button[data-testid="stBaseButton-tertiary"] {
  transition: background-color 140ms var(--ease), color 140ms var(--ease);
}
button:focus-visible,
[role="button"]:focus-visible {
  outline: 2px solid var(--accent) !important;
  outline-offset: 2px !important;
}

/* Sidebar brand header, section labels, and cohort dot list */
.tb-brand-name {
  font: 500 16px/1.1 var(--font);
  color: var(--ink);
  letter-spacing: -0.01em;
}
.tb-brand-sep {
  height: 1px;
  background: var(--line);
  margin: 10px 0 14px;
}
.tb-side-label {
  font: 400 12.5px/16px var(--font);
  color: var(--muted);
  margin: 20px 0 8px 4px;
}
.tb-side-label.first {
  margin-top: 4px;
}
.tb-side-sep {
  height: 1px;
  background: var(--line);
  margin: 16px 0 0;
}

/* Sidebar segment dot rail (inspired by quiet plan breakdown) */
.tb-dot-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 4px;
}
.tb-dot-row {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 30px;
  padding: 0 6px;
  border-radius: 8px;
  font: 400 13.5px/1 var(--font);
  color: var(--ink-2);
}
.tb-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
}
.tb-dot-val {
  margin-left: auto;
  font: 400 12px/1 var(--mono);
  font-variant-numeric: tabular-nums;
  color: var(--muted);
}

/* Sidebar warehouse connection footer */
.tb-conn {
  margin-top: 10px;
  padding: 10px 12px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
}
.tb-conn-title {
  font: 500 13px/1.2 var(--font);
  color: var(--ink);
}
.tb-conn-sub {
  font: 400 11.5px/1.3 var(--mono);
  color: var(--muted);
  margin-top: 2px;
}

/* Top bar & two-tone editorial page title */
.tb-topbar {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
  margin-bottom: 20px;
  font: 400 14px/1 var(--font);
  color: var(--ink);
}
.tb-topbar-icon {
  color: var(--muted);
  display: inline-flex;
  align-items: center;
}
.tb-topbar-meta {
  margin-left: auto;
  font: 400 12px/1 var(--mono);
  color: var(--muted);
}
.tb-headline {
  font: 400 32px/1.15 var(--font);
  letter-spacing: -0.02em;
  color: var(--ink);
  margin: 0;
}
.tb-headline span {
  color: var(--dim);
  font-weight: 400;
  margin-left: 8px;
}
.tb-subline {
  font: 400 13.5px/20px var(--font);
  color: var(--muted);
  margin: 6px 0 0;
}

/* Stat cards row: numbers only + matte dark Fleet Pass moment on lead card */
.tb-stats {
  display: grid;
  grid-template-columns: 1.55fr 1fr 1fr 1fr;
  gap: 12px;
  margin: 20px 0 16px;
}
.tb-stats.even {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.tb-stat {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 126px;
  padding: 20px 22px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  transition: border-color 150ms var(--ease);
}
.tb-stat.has-pass {
  padding-right: 128px;
}
.tb-stat:hover {
  border-color: var(--line-strong);
}
.tb-stat-label,
.tb-stat-num,
.tb-stat-meta {
  position: relative;
  z-index: 2;
}
.tb-stat-label {
  font: 400 13.5px/18px var(--font);
  color: var(--ink-2);
}
.tb-stat-num {
  font: 500 32px/1.05 var(--font);
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
  margin-top: 10px;
}
.tb-stat-meta {
  font: 400 12.5px/18px var(--mono);
  font-variant-numeric: tabular-nums;
  color: var(--muted);
  margin-top: 10px;
}
.tb-stat-meta .ok { color: var(--ok); }
.tb-stat-meta .bad { color: var(--bad); }
.tb-stat-meta .accent { color: var(--accent); }

/* Tactile matte dark Fleet Pass object inside the lead stat card */
.tb-pass-stack {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-44%);
  width: 112px;
  height: 76px;
  z-index: 1;
  pointer-events: none;
}
.tb-pass-back {
  position: absolute;
  right: 2px;
  top: 0;
  width: 98px;
  height: 60px;
  border-radius: 9px;
  background: linear-gradient(135deg, #26262a 0%, #151517 100%);
  border: 1px solid rgba(255, 255, 255, 0.08);
  transform: rotate(7deg);
}
.tb-pass-front {
  position: absolute;
  right: 10px;
  top: 10px;
  width: 102px;
  height: 62px;
  padding: 9px 10px;
  border-radius: 9px;
  background: linear-gradient(135deg, #323236 0%, #1a1a1d 55%, #121214 100%);
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.16);
  transform: rotate(-4deg);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.tb-pass-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.tb-pass-chip {
  width: 16px;
  height: 12px;
  border-radius: 3px;
  background: linear-gradient(135deg, #d8d8dc 0%, #7d7d84 100%);
  border: 1px solid rgba(255, 255, 255, 0.25);
}
.tb-pass-tag {
  font: 500 8px/1 var(--mono);
  color: rgba(237, 237, 237, 0.72);
  letter-spacing: 0.06em;
}
.tb-pass-digits {
  font: 400 9px/1 var(--mono);
  color: rgba(237, 237, 237, 0.72);
  letter-spacing: 0.08em;
}

/* Embedded chart figure header inside focal chart card */
.tb-chart-hero {
  margin: 0 0 12px;
}
.tb-chart-hero-num {
  font: 500 28px/1.1 var(--font);
  letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}
.tb-chart-hero-delta {
  font: 400 12.5px/18px var(--mono);
  color: var(--muted);
  margin-top: 4px;
}
.tb-chart-hero-delta .ok { color: var(--ok); }
.tb-chart-hero-delta .bad { color: var(--bad); }
.tb-chart-hero-delta .accent { color: var(--accent); }

/* Ranked thin-bar list (narrow companion card next to wide focal chart) */
.tb-rank-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-top: 6px;
}
.tb-rank-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.tb-rank-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}
.tb-rank-name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font: 400 13.5px/18px var(--font);
  color: var(--ink);
}
.tb-rank-val {
  font: 500 13px/18px var(--mono);
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}
.tb-rank-sub {
  font: 400 11.5px/14px var(--mono);
  color: var(--muted);
}
.tb-rank-track {
  height: 4px;
  width: 100%;
  border-radius: 2px;
  background: rgba(237, 237, 237, 0.07);
  overflow: hidden;
}
.tb-rank-fill {
  height: 100%;
  border-radius: 2px;
}

@media (max-width: 1120px) {
  .tb-stats, .tb-stats.even { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 600px) {
  .tb-stats, .tb-stats.even { grid-template-columns: 1fr; }
  .tb-headline { font-size: 26px; }
  .tb-stat.has-pass { padding-right: 22px; }
  .tb-pass-stack { display: none; }
}
</style>
"""

st.html(APP_STYLES)

# ---------------------------------------------------------------------------
# View metadata, flat brand mark, and session state
# ---------------------------------------------------------------------------
VIEWS = ["Overview", "Fleet economics", "Loyalty RFM", "Pipeline health"]
POWERTRAINS = ["EV", "ICE"]
OWNERSHIPS = ["Corporate", "Franchise"]
RFM_SEGMENTS = ["Champions", "Loyal", "Potential Loyalist", "At Risk", "Hibernating"]

VIEW_META = {
    "Overview": {
        "lead": "Fleet & Loyalty",
        "suffix": "450 trucks",
        "topic": "fleet_economics",
        "icon": ":material/grid_view:",
    },
    "Fleet economics": {
        "lead": "Fleet Economics",
        "suffix": "126.3M orders",
        "topic": "fleet_economics",
        "icon": ":material/local_shipping:",
    },
    "Loyalty RFM": {
        "lead": "Loyalty RFM",
        "suffix": "222.5k members",
        "topic": "customer_rfm",
        "icon": ":material/groups:",
    },
    "Pipeline health": {
        "lead": "Pipeline Health",
        "suffix": "74.27s build",
        "topic": "pipeline_benchmarks",
        "icon": ":material/speed:",
    },
}

SEGMENT_DOT_COLORS = {
    "Champions": "#f5b942",
    "Loyal": "#4cc38a",
    "Potential Loyalist": "#60a5fa",
    "At Risk": "#e5484d",
    "Hibernating": "#a78bfa",
    "No Orders": "#85858b",
}


def _init_active_view() -> str:
    qp_view = st.query_params.get("view")
    if "active_view" not in st.session_state:
        st.session_state.active_view = qp_view if qp_view in VIEWS else "Overview"
    elif qp_view in VIEWS and qp_view != st.session_state.active_view:
        st.session_state.active_view = qp_view
    return str(st.session_state.active_view)


def _select_view(view_name: str) -> None:
    st.session_state.active_view = view_name
    st.query_params["view"] = view_name


def reset_filters() -> None:
    st.session_state.powertrains = []
    st.session_state.ownerships = []
    st.session_state.segments = []


def clear_cache_and_reload() -> None:
    st.cache_data.clear()


@st.dialog("Metric definition", width="small", position="right")
def show_definition_drawer(topic_key: str) -> None:
    defn = METRIC_DEFINITIONS[topic_key]
    st.subheader(defn["title"], anchor=False)
    st.caption(f"Source model: `{defn['model']}`")
    st.markdown(f"**Grain:** {defn['grain']}")
    st.markdown("**Formula**")
    st.code(defn["formula"], language="sql")
    st.markdown("**Notes**")
    st.write(defn["notes"])


def format_currency_compact(value: float) -> str:
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:,.2f}"


def format_count_short(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def _fleet_pass_visual(truck_count: int) -> str:
    """Subtle matte dark graphite Fleet Pass object placed inside the lead stat card."""
    return (
        '<div class="tb-pass-stack" aria-hidden="true">'
        '<div class="tb-pass-back"></div>'
        '<div class="tb-pass-front">'
        '<div class="tb-pass-top"><span class="tb-pass-chip"></span>'
        '<span class="tb-pass-tag">FLEET</span></div>'
        f'<div class="tb-pass-digits">TB · {truck_count:03d}</div>'
        "</div></div>"
    )


def render_stat_cards(cards: list[dict[str, str]], *, featured_first: bool = False, pass_trucks: int = 450) -> None:
    """Render numbers-only dark graphite stat cards (optional matte object on lead card)."""
    grid_cls = "tb-stats" if featured_first else "tb-stats even"
    parts = [f'<div class="{grid_cls}">']
    for idx, c in enumerate(cards):
        label = escape(c["label"])
        value = escape(c["value"])
        lead_change = escape(c.get("change", ""))
        change_tone = escape(c.get("tone", ""))
        compare = escape(c.get("compare", ""))
        meta_html = (
            f'<span class="{change_tone}">{lead_change}</span> {compare}'
            if lead_change
            else compare
        )
        has_pass = featured_first and idx == 0
        card_cls = "tb-stat has-pass" if has_pass else "tb-stat"
        obj_html = _fleet_pass_visual(pass_trucks) if has_pass else ""
        parts.append(
            f'<section class="{card_cls}">'
            f'<div class="tb-stat-label">{label}</div>'
            f'<div class="tb-stat-num">{value}</div>'
            f'<div class="tb-stat-meta">{meta_html}</div>'
            f"{obj_html}"
            f"</section>"
        )
    parts.append("</div>")
    st.html("".join(parts))


def render_fleet_rank_list(fleet_df: pd.DataFrame) -> None:
    """Narrow ranked list with thin proportional bars for daily revenue per truck."""
    df = fleet_df.sort_values("avg_daily_revenue_usd", ascending=False).reset_index(drop=True)
    max_val = float(df["avg_daily_revenue_usd"].max()) if not df.empty else 1.0
    rows = ['<div class="tb-rank-list">']
    for idx, row in enumerate(df.itertuples()):
        cohort = f"{row.ownership_model} {row.fleet_powertrain}"
        daily = float(row.avg_daily_revenue_usd)
        pct = max(6.0, 100.0 * daily / max_val)
        bar_color = "#f5b942" if idx == 0 else "#52525b"
        dot_color = "#f5b942" if idx == 0 else "#626268"
        rows.append(
            f'<div class="tb-rank-item">'
            f'<div class="tb-rank-head">'
            f'<span class="tb-rank-name"><span class="tb-dot" style="background:{dot_color}"></span>{escape(cohort)}</span>'
            f'<span class="tb-rank-val">${daily:,.0f}/d</span>'
            f"</div>"
            f'<div class="tb-rank-track"><div class="tb-rank-fill" style="width:{pct:.1f}%;background:{bar_color}"></div></div>'
            f'<div class="tb-rank-sub">{int(row.trucks)} trucks · {float(row.blended_margin_pct):.2f}% margin</div>'
            f"</div>"
        )
    rows.append("</div>")
    st.html("".join(rows))


def render_rfm_rank_list(rfm_df: pd.DataFrame) -> None:
    """Narrow ranked list of RFM segments with status dots, thin bars, and mono counts."""
    df = rfm_df.sort_values("total_ltv_usd", ascending=False).reset_index(drop=True)
    max_ltv = float(df["total_ltv_usd"].max()) if not df.empty else 1.0
    rows = ['<div class="tb-rank-list">']
    for row in df.itertuples():
        seg = str(row.customer_segment)
        ltv = float(row.total_ltv_usd)
        pct = max(6.0, 100.0 * ltv / max_ltv)
        dot_color = SEGMENT_DOT_COLORS.get(seg, "#85858b")
        bar_color = "#e5484d" if seg == "At Risk" else "#52525b"
        rows.append(
            f'<div class="tb-rank-item">'
            f'<div class="tb-rank-head">'
            f'<span class="tb-rank-name"><span class="tb-dot" style="background:{dot_color}"></span>{escape(seg)}</span>'
            f'<span class="tb-rank-val">{escape(format_currency_compact(ltv))}</span>'
            f"</div>"
            f'<div class="tb-rank-track"><div class="tb-rank-fill" style="width:{pct:.1f}%;background:{bar_color}"></div></div>'
            f'<div class="tb-rank-sub">{int(row.customer_count):,} members · {float(row.avg_orders):.1f} orders · {float(row.avg_recency_days):.1f}d recency</div>'
            f"</div>"
        )
    rows.append("</div>")
    st.html("".join(rows))


# ---------------------------------------------------------------------------
# Sidebar — flat mark, quiet nav rows, segment dot rail, filters, warehouse card
# ---------------------------------------------------------------------------
active_view = _init_active_view()
secrets_configured = has_snowflake_secrets()

with st.sidebar:
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.image(BRAND_MARK_SVG, width=26)
        st.html('<div class="tb-brand-name">Tasty Bytes</div>')
    st.html('<div class="tb-brand-sep"></div>')

    st.html('<div class="tb-side-label first">Navigation</div>')
    for view_name in VIEWS:
        is_current = view_name == active_view
        st.button(
            view_name,
            icon=VIEW_META[view_name]["icon"],
            type="secondary" if is_current else "tertiary",
            key=f"nav_{view_name.lower().replace(' ', '_')}",
            on_click=_select_view,
            args=(view_name,),
            width="stretch",
        )

    st.html('<div class="tb-side-sep"></div><div class="tb-side-label">Filters</div>')
    if active_view == "Pipeline health":
        st.caption("Filters apply to Fleet and Loyalty views")

    selected_powertrains = st.pills(
        "Powertrain",
        POWERTRAINS,
        selection_mode="multi",
        key="powertrains",
        bind="query-params",
    )
    selected_ownerships = st.pills(
        "Ownership",
        OWNERSHIPS,
        selection_mode="multi",
        key="ownerships",
        bind="query-params",
    )
    selected_segments = st.multiselect(
        "RFM segments",
        RFM_SEGMENTS,
        key="segments",
        bind="query-params",
        placeholder="All segments",
    )

    has_active_filters = bool(selected_powertrains or selected_ownerships or selected_segments)
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        type="tertiary",
        key="btn_reset_filters",
        on_click=reset_filters,
        disabled=not has_active_filters,
        width="stretch",
    )

    st.html('<div class="tb-side-sep"></div><div class="tb-side-label">Warehouse</div>')
    prefer_live = st.toggle(
        "Query live Snowflake",
        value=secrets_configured,
        disabled=not secrets_configured,
        key="prefer_live",
        help=(
            "Queries Snowflake via st.connection('snowflake') with read-only ANALYST_ROLE."
            if secrets_configured
            else "Add dashboard/.streamlit/secrets.toml with ANALYST_ROLE credentials to query Snowflake live."
        ),
    )

# Load data (live Snowflake if configured and toggled on, else snapshot)
bundle = load_data(prefer_live=prefer_live)

# Sidebar segment dot rail + bottom warehouse card
with st.sidebar:
    dot_rows = ['<div class="tb-side-sep"></div><div class="tb-side-label">Segments</div><div class="tb-dot-list">']
    for seg_row in bundle.rfm_df.itertuples():
        seg = str(seg_row.customer_segment)
        dot_color = SEGMENT_DOT_COLORS.get(seg, "#85858b")
        dot_rows.append(
            f'<div class="tb-dot-row">'
            f'<span class="tb-dot" style="background:{dot_color}"></span>'
            f'<span>{escape(seg)}</span>'
            f'<span class="tb-dot-val">{escape(format_count_short(int(seg_row.customer_count)))}</span>'
            f"</div>"
        )
    dot_rows.append("</div>")
    st.html("".join(dot_rows))

    dot_color = "#4cc38a" if bundle.mode == "live" else "#f5b942"
    conn_title = "Live Snowflake" if bundle.mode == "live" else "Verified snapshot"
    st.html(
        f'<div class="tb-conn">'
        f'<span class="tb-dot" style="background:{dot_color}"></span>'
        f'<div><div class="tb-conn-title">{conn_title}</div>'
        f'<div class="tb-conn-sub">{escape(bundle.schema_name)} · ANALYST_ROLE</div></div>'
        f"</div>"
    )

if bundle.live_error:
    st.warning(
        f"Live Snowflake query failed, so the app fell back to the verified snapshot. Error: {bundle.live_error}",
        title="Snowflake fallback",
        icon=":material/warning:",
    )

# Apply filters outside the cache
fleet_filtered = bundle.fleet_df.copy()
if selected_powertrains:
    fleet_filtered = fleet_filtered[fleet_filtered["fleet_powertrain"].isin(selected_powertrains)]
if selected_ownerships:
    fleet_filtered = fleet_filtered[fleet_filtered["ownership_model"].isin(selected_ownerships)]

rfm_filtered = bundle.rfm_df.copy()
if selected_segments:
    rfm_filtered = rfm_filtered[rfm_filtered["customer_segment"].isin(selected_segments)]

# ---------------------------------------------------------------------------
# Quiet top bar & two-tone editorial page header
# ---------------------------------------------------------------------------
mode_text = "Live Snowflake" if bundle.mode == "live" else "Verified snapshot"
top_left, top_right = st.columns([4, 3], vertical_alignment="center")
with top_left:
    st.markdown(f"{VIEW_META[active_view]['icon']} &nbsp; {active_view}")
with top_right:
    st.html(
        f'<div style="text-align:right;font:400 12px/1 var(--mono);color:var(--muted);">'
        f'{escape(bundle.schema_name)} · {mode_text}</div>'
    )
st.html('<div style="height:1px;background:var(--line);margin:4px 0 18px;"></div>')


def _page_subtitle() -> str:
    if active_view == "Pipeline health":
        return "Snowflake DBT_WH (4 threads) · 56 data tests, 5 unit tests, 3 enforced contracts"
    bits = []
    if selected_powertrains:
        bits.append(f"Powertrain: {', '.join(selected_powertrains)}")
    if selected_ownerships:
        bits.append(f"Ownership: {', '.join(selected_ownerships)}")
    if selected_segments:
        bits.append(f"Segments: {len(selected_segments)} selected")
    if bits:
        return " · ".join(bits) + " · dbt Core on Snowflake"
    if active_view == "Fleet economics":
        return "Snowflake mart_fleet_unit_economics · 450 trucks across 126.3M orders"
    if active_view == "Loyalty RFM":
        return "Snowflake mart_customer_rfm · 222,540 active loyalty members"
    return "Snowflake TASTY_DBT.PROD · 126.3M orders and 343.1M line items"


head_left, head_right = st.columns([4, 2], vertical_alignment="center")
with head_left:
    meta = VIEW_META[active_view]
    st.html(
        f'<h1 class="tb-headline">{escape(meta["lead"])}<span>{escape(meta["suffix"])}</span></h1>'
        f'<p class="tb-subline">{escape(_page_subtitle())}</p>'
    )

with head_right:
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        if st.button("Definitions", icon=":material/menu_book:", type="tertiary", size="medium", key="btn_definitions"):
            show_definition_drawer(VIEW_META[active_view]["topic"])
        st.button(
            "Refresh cache",
            icon=":material/refresh:",
            type="primary",
            size="medium",
            key="btn_refresh_cache",
            on_click=clear_cache_and_reload,
        )

# ---------------------------------------------------------------------------
# Headline KPI calculations (computed dynamically from filtered rows)
# ---------------------------------------------------------------------------
tot_rev = float(fleet_filtered["total_revenue_usd"].sum()) if not fleet_filtered.empty else 0.0
tot_gp = float(fleet_filtered["total_gross_profit_usd"].sum()) if not fleet_filtered.empty else 0.0
tot_orders = int(fleet_filtered["total_orders"].sum()) if not fleet_filtered.empty else 0
tot_trucks = int(fleet_filtered["trucks"].sum()) if not fleet_filtered.empty else 0
blended_margin = (100.0 * tot_gp / tot_rev) if tot_rev > 0 else 0.0

tot_ltv = float(rfm_filtered["total_ltv_usd"].sum()) if not rfm_filtered.empty else 0.0
tot_members = int(rfm_filtered["customer_count"].sum()) if not rfm_filtered.empty else 0
at_risk_rows = rfm_filtered[rfm_filtered["customer_segment"] == "At Risk"]
at_risk_ltv = float(at_risk_rows["total_ltv_usd"].sum()) if not at_risk_rows.empty else 0.0
at_risk_cnt = int(at_risk_rows["customer_count"].sum()) if not at_risk_rows.empty else 0
at_risk_share = (100.0 * at_risk_ltv / tot_ltv) if tot_ltv > 0 else 0.0
at_risk_recency = float(at_risk_rows["avg_recency_days"].iloc[0]) if not at_risk_rows.empty else None


def _fleet_rev_meta() -> tuple[str, str, str]:
    if fleet_filtered.empty:
        return ("", "", "no matching cohorts")
    corp_ev = fleet_filtered[
        (fleet_filtered["ownership_model"] == "Corporate") & (fleet_filtered["fleet_powertrain"] == "EV")
    ]
    corp_ice = fleet_filtered[
        (fleet_filtered["ownership_model"] == "Corporate") & (fleet_filtered["fleet_powertrain"] == "ICE")
    ]
    if not corp_ev.empty and not corp_ice.empty:
        lift = 100.0 * (
            float(corp_ev["avg_daily_revenue_usd"].iloc[0]) / float(corp_ice["avg_daily_revenue_usd"].iloc[0]) - 1.0
        )
        return (f"+{lift:.1f}%", "ok", "EV vs ICE / day")
    top = fleet_filtered.sort_values("avg_daily_revenue_usd", ascending=False).iloc[0]
    return (f"${float(top['avg_daily_revenue_usd']):,.0f}/d", "accent", f"{tot_trucks} trucks")


def _margin_meta() -> tuple[str, str, str]:
    if fleet_filtered.empty:
        return ("", "", "no matching cohorts")
    corp = fleet_filtered[fleet_filtered["ownership_model"] == "Corporate"]
    fran = fleet_filtered[fleet_filtered["ownership_model"] == "Franchise"]
    if not corp.empty and not fran.empty:
        c_m = 100.0 * float(corp["total_gross_profit_usd"].sum()) / float(corp["total_revenue_usd"].sum())
        f_m = 100.0 * float(fran["total_gross_profit_usd"].sum()) / float(fran["total_revenue_usd"].sum())
        return (f"+{c_m - f_m:.2f} pp", "ok", f"Corp vs Fran ({blended_margin:.2f}%)")
    return (f"{blended_margin:.2f}%", "ok", "blended margin")


def _loyalty_meta() -> tuple[str, str, str]:
    if rfm_filtered.empty:
        return ("", "", "no matching segments")
    df = rfm_filtered.copy()
    df["ltv_per_cust"] = df["total_ltv_usd"] / df["customer_count"]
    top = df.sort_values("ltv_per_cust", ascending=False).iloc[0]
    return (f"${float(top['ltv_per_cust']):,.0f}", "accent", f"{top['customer_segment']} avg LTV")


def render_kpi_strip() -> None:
    rev_c, rev_t, rev_cmp = _fleet_rev_meta()
    gp_c, gp_t, gp_cmp = _margin_meta()
    loy_c, loy_t, loy_cmp = _loyalty_meta()
    if at_risk_recency is not None:
        risk_c, risk_t, risk_cmp = (f"{at_risk_share:.1f}%", "bad", f"of LTV · {at_risk_recency:.1f}d recency")
    else:
        risk_c, risk_t, risk_cmp = ("", "", "not in current filter")

    render_stat_cards(
        [
            {
                "label": "Fleet revenue",
                "value": format_currency_compact(tot_rev),
                "change": rev_c,
                "tone": rev_t,
                "compare": rev_cmp,
            },
            {
                "label": "Gross profit",
                "value": format_currency_compact(tot_gp),
                "change": gp_c,
                "tone": gp_t,
                "compare": gp_cmp,
            },
            {
                "label": "Loyalty LTV",
                "value": format_currency_compact(tot_ltv),
                "change": loy_c,
                "tone": loy_t,
                "compare": loy_cmp,
            },
            {
                "label": "At-risk LTV",
                "value": format_currency_compact(at_risk_ltv),
                "change": risk_c,
                "tone": risk_t,
                "compare": risk_cmp,
            },
        ],
        featured_first=True,
        pass_trucks=tot_trucks,
    )


def render_fleet_section(show_table: bool = True) -> None:
    if fleet_filtered.empty:
        st.info(
            "No fleet cohorts match these filters. Clear Powertrain or Ownership to see all 450 trucks.",
            title="No matching fleet cohorts",
            icon=":material/filter_alt_off:",
        )
        return

    top_fleet = fleet_filtered.sort_values("avg_daily_revenue_usd", ascending=False).iloc[0]
    corp_ev_df = fleet_filtered[
        (fleet_filtered["ownership_model"] == "Corporate") & (fleet_filtered["fleet_powertrain"] == "EV")
    ]
    corp_ice_df = fleet_filtered[
        (fleet_filtered["ownership_model"] == "Corporate") & (fleet_filtered["fleet_powertrain"] == "ICE")
    ]
    if not corp_ev_df.empty and not corp_ice_df.empty:
        ev_daily = float(corp_ev_df["avg_daily_revenue_usd"].iloc[0])
        ice_daily = float(corp_ice_df["avg_daily_revenue_usd"].iloc[0])
        ev_lift = 100.0 * (ev_daily / ice_daily - 1.0)
        daily_caption = f"Corporate EV averages ${ev_daily:,.0f}/day, {ev_lift:.0f}% above Corporate ICE"
    else:
        daily_caption = (
            f"{top_fleet['ownership_model']} {top_fleet['fleet_powertrain']} leads at "
            f"${float(top_fleet['avg_daily_revenue_usd']):,.0f}/day"
        )

    corp_df = fleet_filtered[fleet_filtered["ownership_model"] == "Corporate"]
    fran_df = fleet_filtered[fleet_filtered["ownership_model"] == "Franchise"]
    if not corp_df.empty and not fran_df.empty:
        corp_m = 100.0 * float(corp_df["total_gross_profit_usd"].sum()) / float(corp_df["total_revenue_usd"].sum())
        fran_m = 100.0 * float(fran_df["total_gross_profit_usd"].sum()) / float(fran_df["total_revenue_usd"].sum())
        margin_delta_html = (
            f'<span class="ok">{blended_margin:.2f}%</span> blended margin · '
            f"+{corp_m - fran_m:.2f} pp Corporate vs Franchise"
        )
    else:
        margin_delta_html = f'<span class="ok">{blended_margin:.2f}%</span> blended margin across {tot_trucks} trucks'

    # Asymmetric 8:4 split — wide focal chart on left, compact ranked bar list on right
    col_main, col_side = st.columns([8, 4], gap="small")
    with col_main:
        with st.card("Revenue, gross profit, and margin") as card:
            with card.header_extras.popover("SQL", icon=":material/data_object:"):
                st.code(SQL_FLEET_SUMMARY.format(schema=bundle.schema_name), language="sql")
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_fleet_margin",
            ):
                show_definition_drawer("fleet_economics")
            st.html(
                f'<div class="tb-chart-hero">'
                f'<div class="tb-chart-hero-num">{escape(format_currency_compact(tot_gp))}</div>'
                f'<div class="tb-chart-hero-delta">{margin_delta_html}</div>'
                f"</div>"
            )
            render_margin_comparison_chart(fleet_filtered, key="chart_fleet_margin")

    with col_side:
        with st.card("Daily revenue per truck", caption=daily_caption) as card:
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_fleet_daily",
            ):
                show_definition_drawer("fleet_economics")
            render_fleet_rank_list(fleet_filtered)

    if show_table:
        with st.card(
            "Fleet cohort breakdown",
            caption="From mart_fleet_unit_economics · 450 trucks across 126.3M orders",
        ):
            st.dataframe(
                fleet_filtered,
                hide_index=True,
                column_config={
                    "fleet_powertrain": st.column_config.TextColumn("Powertrain"),
                    "ownership_model": st.column_config.TextColumn("Ownership"),
                    "trucks": st.column_config.NumberColumn("Trucks", format="%d"),
                    "total_orders": st.column_config.NumberColumn("Orders", format="%,d"),
                    "total_revenue_usd": st.column_config.NumberColumn("Revenue", format="$%,.0f"),
                    "total_gross_profit_usd": st.column_config.NumberColumn("Gross profit", format="$%,.0f"),
                    "blended_margin_pct": st.column_config.ProgressColumn(
                        "Margin %", min_value=45, max_value=60, format="%.2f%%"
                    ),
                    "avg_daily_revenue_usd": st.column_config.NumberColumn("Avg daily rev", format="$%,.2f"),
                },
                alt="Fleet unit economics breakdown across powertrain and ownership cohorts",
            )

    if bundle.monthly_trend_df is not None and not bundle.monthly_trend_df.empty:
        live_left, live_right = st.columns([7, 5], gap="small")
        with live_left:
            with st.card(
                "Monthly revenue trend",
                caption="Live Snowflake query · mart_fleet_unit_economics",
            ) as card:
                with card.header_extras.popover("SQL", icon=":material/data_object:"):
                    st.code(SQL_MONTHLY_FLEET_TREND.format(schema=bundle.schema_name), language="sql")
                render_live_monthly_trend_chart(bundle.monthly_trend_df, key="chart_live_monthly")
        with live_right:
            if bundle.brand_category_df is not None and not bundle.brand_category_df.empty:
                with st.card(
                    "Gross profit by brand category",
                    caption="Live Snowflake query · fct_order_items (343.1M rows)",
                ) as card:
                    with card.header_extras.popover("SQL", icon=":material/data_object:"):
                        st.code(SQL_BRAND_CATEGORY.format(schema=bundle.schema_name), language="sql")
                    render_live_brand_category_chart(bundle.brand_category_df, key="chart_live_brand")


def render_rfm_section(show_table: bool = True) -> None:
    if rfm_filtered.empty:
        st.info(
            "No loyalty segments match this filter. Clear RFM segments to see all 222,540 members.",
            title="No matching RFM segments",
            icon=":material/filter_alt_off:",
        )
        return

    rfm_delta_html = (
        f'<span class="bad">{escape(format_currency_compact(at_risk_ltv))}</span> ({at_risk_share:.1f}% of LTV) '
        f"in At Risk · {float(at_risk_rows['avg_recency_days'].iloc[0]):.1f}d avg recency"
        if (at_risk_cnt > 0 and len(rfm_filtered) > 1)
        else f"{tot_members:,} selected members across {len(rfm_filtered)} segment{'s' if len(rfm_filtered) != 1 else ''}"
    )
    rank_caption = f"{tot_members:,} loyalty members ranked by total LTV"

    # Asymmetric 8:4 split — wide RFM chart on left, segment ranked list on right
    col_main, col_side = st.columns([8, 4], gap="small")
    with col_main:
        with st.card("Loyalty LTV, orders, and recency") as card:
            with card.header_extras.popover("SQL", icon=":material/data_object:"):
                st.code(SQL_RFM_SUMMARY.format(schema=bundle.schema_name), language="sql")
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_rfm_recency",
            ):
                show_definition_drawer("customer_rfm")
            st.html(
                f'<div class="tb-chart-hero">'
                f'<div class="tb-chart-hero-num">{escape(format_currency_compact(tot_ltv))}</div>'
                f'<div class="tb-chart-hero-delta">{rfm_delta_html}</div>'
                f"</div>"
            )
            render_rfm_recency_orders_chart(rfm_filtered, key="chart_rfm_recency")

    with col_side:
        with st.card("Segments by lifetime value", caption=rank_caption) as card:
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_rfm_ltv",
            ):
                show_definition_drawer("customer_rfm")
            render_rfm_rank_list(rfm_filtered)

    if show_table:
        with st.card(
            "Loyalty segment summary",
            caption="From mart_customer_rfm · recency measured from the latest order date",
        ):
            display_rfm = rfm_filtered.copy()
            display_rfm["status_badge"] = display_rfm["retention_status"].apply(lambda s: [s])
            display_rfm["ltv_per_customer"] = (display_rfm["total_ltv_usd"] / display_rfm["customer_count"]).round(2)
            st.dataframe(
                display_rfm[
                    [
                        "customer_segment",
                        "status_badge",
                        "customer_count",
                        "pct_of_customers",
                        "avg_recency_days",
                        "avg_orders",
                        "avg_aov_usd",
                        "ltv_per_customer",
                        "total_ltv_usd",
                    ]
                ],
                hide_index=True,
                column_config={
                    "customer_segment": st.column_config.TextColumn("Segment"),
                    "status_badge": st.column_config.MultiselectColumn(
                        "Status",
                        options=["VIP", "Healthy", "Growing", "Action needed", "Win-back", "Inactive"],
                        color=["#f5b942", "#4cc38a", "#60a5fa", "#e5484d", "#a78bfa", "#85858b"],
                    ),
                    "customer_count": st.column_config.NumberColumn("Customers", format="%,d"),
                    "pct_of_customers": st.column_config.NumberColumn("Share", format="%.2f%%"),
                    "avg_recency_days": st.column_config.NumberColumn("Recency (d)", format="%.1f"),
                    "avg_orders": st.column_config.NumberColumn("Avg orders", format="%.1f"),
                    "avg_aov_usd": st.column_config.NumberColumn("Avg AOV", format="$%.2f"),
                    "ltv_per_customer": st.column_config.NumberColumn("LTV / cust", format="$%,.2f"),
                    "total_ltv_usd": st.column_config.NumberColumn("Total LTV", format="$%,.0f"),
                },
                alt="Loyalty customer RFM summary across 222,540 members",
            )


def render_pipeline_section() -> None:
    render_stat_cards(
        [
            {
                "label": "Full dbt build",
                "value": "74.27s",
                "change": "-10.8%",
                "tone": "ok",
                "compare": "vs 83.29s (74/74 nodes)",
            },
            {
                "label": "fct_order_items merge",
                "value": "16.46s",
                "change": "-55.5%",
                "tone": "ok",
                "compare": "2.25x faster (4.79M rows)",
            },
            {
                "label": "Automated tests",
                "value": "61",
                "change": "100%",
                "tone": "ok",
                "compare": "56 data + 5 unit tests",
            },
            {
                "label": "Airflow schedule",
                "value": "06:00 IST",
                "change": "Daily",
                "tone": "accent",
                "compare": "4-step DAG · 20m SLA",
            },
        ],
        featured_first=False,
    )

    col_chart, col_table = st.columns([5, 7], gap="small")
    with col_chart:
        with st.card(
            "Snowflake build times",
            caption="Before vs after 3-day incremental merge, clustering, and pushdown",
        ) as card:
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Benchmark details"],
                type="tertiary",
                help="More options",
                key="menu_benchmarks",
            ):
                show_definition_drawer("pipeline_benchmarks")
            render_benchmark_chart(bundle.benchmarks_df, key="chart_benchmarks")

    with col_table:
        with st.card(
            "Warehouse marts",
            caption="10 models in TASTY_DBT.PROD with SELECT granted to ANALYST_ROLE",
        ):
            st.dataframe(
                bundle.model_catalog_df,
                hide_index=True,
                height=392,
                column_config={
                    "model": st.column_config.TextColumn("Model"),
                    "layer": st.column_config.TextColumn("Layer"),
                    "materialization": st.column_config.TextColumn("Type"),
                    "rows": st.column_config.NumberColumn("Rows", format="%,d"),
                    "build_sec": st.column_config.NumberColumn("Build (s)", format="%.2fs"),
                    "governance": st.column_config.TextColumn("Governance"),
                },
                alt="Warehouse dbt marts with row counts, build times, and governance",
            )


# ---------------------------------------------------------------------------
# Main view routing
# ---------------------------------------------------------------------------
if active_view == "Overview":
    render_kpi_strip()
    render_fleet_section(show_table=False)
    render_rfm_section(show_table=False)
    if bundle.mode == "snapshot":
        st.info(
            "Showing verified Snowflake snapshot outputs (450 trucks, 126.3M orders, 222,540 loyalty members). "
            "Add read-only `ANALYST_ROLE` credentials in `dashboard/.streamlit/secrets.toml` to query Snowflake live "
            "and load monthly trends and brand-category breakdowns.",
            title="Verified snapshot mode",
            icon=":material/info:",
        )
elif active_view == "Fleet economics":
    render_kpi_strip()
    render_fleet_section(show_table=True)
elif active_view == "Loyalty RFM":
    render_kpi_strip()
    render_rfm_section(show_table=True)
elif active_view == "Pipeline health":
    render_pipeline_section()
