"""Tasty Bytes — Fleet Profitability, Margin & Loyalty Analytics Dashboard.

Conflict-free stack:
- `streamlit-shadcn-ui`: crisp breadcrumb, metric cards, and restrained status badges
- `yasirnoori/unslop-dashboard`: Geist typography, white surfaces, hairline borders,
  single #194AFB brand accent, big-number hierarchy, semantic-only color
- `developing-with-streamlit` (1.69): URL-bound filters, `st.card` + `header_extras`,
  right-side `@st.dialog` definition drawer, `st.echarts_chart` with `alt=`,
  `st.connection("snowflake")` with 15-minute query caching
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
import streamlit_shadcn_ui as ui

from charts import (
    render_benchmark_chart,
    render_daily_revenue_chart,
    render_live_brand_category_chart,
    render_live_monthly_trend_chart,
    render_margin_comparison_chart,
    render_rfm_ltv_chart,
    render_rfm_recency_orders_chart,
)
from data import (
    METRIC_DEFINITIONS,
    SQL_BRAND_CATEGORY,
    SQL_FLEET_SUMMARY,
    SQL_MONTHLY_FLEET_TREND,
    SQL_RFM_SUMMARY,
    load_data,
)

st.set_page_config(
    page_title="Tasty Bytes Analytics — Fleet & Loyalty",
    page_icon=":material/local_shipping:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Session state initialization & filter reset callback
# ---------------------------------------------------------------------------
VIEWS = ["Overview", "Fleet economics", "Loyalty RFM", "Pipeline health"]
POWERTRAINS = ["EV", "ICE"]
OWNERSHIPS = ["Corporate", "Franchise"]
RFM_SEGMENTS = ["Champions", "Loyal", "Potential Loyalist", "At Risk", "Hibernating"]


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
    st.markdown("**Implementation notes**")
    st.write(defn["notes"])


def format_currency_compact(value: float) -> str:
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:,.2f}"


# ---------------------------------------------------------------------------
# Sidebar — soft warm tint (#FBF9F7), quiet navigation & warehouse status
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("#### :material/local_shipping: Tasty Bytes")
    st.caption("Fleet profitability & loyalty BI")

    active_view = st.segmented_control(
        "Workspace view",
        VIEWS,
        default="Overview",
        required=True,
        key="view",
        bind="query-params",
        width="stretch",
    )

    st.divider()

    st.markdown("**Global filters**")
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
        placeholder="All loyalty segments",
    )

    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        type="tertiary",
        key="btn_reset_filters",
        on_click=reset_filters,
        width="stretch",
    )

    st.divider()
    prefer_live = st.toggle(
        "Query live Snowflake",
        value=True,
        key="prefer_live",
        help="Uses st.connection('snowflake') with read-only ANALYST_ROLE when secrets.toml is configured.",
    )

# Load data (live Snowflake if configured, else verified Snowflake snapshot)
bundle = load_data(prefer_live=prefer_live)

with st.sidebar:
    mode_badge = (
        ":green-badge[:material/verified: Live Snowflake]"
        if bundle.mode == "live"
        else ":blue-badge[:material/fact_check: Verified snapshot]"
    )
    st.markdown(mode_badge)
    st.caption(f"Schema: `{bundle.schema_label}`")
    st.caption("Access: `ANALYST_ROLE` (read-only)")

if bundle.live_error:
    st.warning(
        f"Live Snowflake query failed; showing verified snapshot instead. Details: {bundle.live_error}",
        title="Snowflake connection fallback",
        icon=":material/warning:",
    )

# Apply cheap interactive filters outside the cache
fleet_filtered = bundle.fleet_df.copy()
if selected_powertrains:
    fleet_filtered = fleet_filtered[fleet_filtered["fleet_powertrain"].isin(selected_powertrains)]
if selected_ownerships:
    fleet_filtered = fleet_filtered[fleet_filtered["ownership_model"].isin(selected_ownerships)]

rfm_filtered = bundle.rfm_df.copy()
if selected_segments:
    rfm_filtered = rfm_filtered[rfm_filtered["customer_segment"].isin(selected_segments)]

# ---------------------------------------------------------------------------
# Top bar — breadcrumb + calm 18px heading + single primary action
# ---------------------------------------------------------------------------
ui.breadcrumb(
    [
        ui.BreadcrumbItem("Tasty Bytes"),
        ui.BreadcrumbItem("Analytics"),
        ui.BreadcrumbItem(active_view, current=True),
    ],
    key="top_breadcrumb",
)

head_left, head_right = st.columns([4, 2], vertical_alignment="center")
with head_left:
    st.header("Fleet profitability & loyalty analytics", anchor=False)
    filter_bits = []
    if selected_powertrains:
        filter_bits.append(f"Powertrain: {', '.join(selected_powertrains)}")
    if selected_ownerships:
        filter_bits.append(f"Ownership: {', '.join(selected_ownerships)}")
    if selected_segments:
        filter_bits.append(f"Segments: {len(selected_segments)} selected")
    filter_summary = " · ".join(filter_bits) if filter_bits else "All 450 trucks · All 222,540 loyalty members"
    st.caption(f"{filter_summary} · Modeled via dbt Core on Snowflake")

with head_right:
    with st.container(horizontal=True, horizontal_alignment="right", vertical_alignment="center"):
        if st.button("Definitions", icon=":material/menu_book:", type="tertiary", size="medium", key="btn_definitions"):
            show_definition_drawer("fleet_economics")
        st.button(
            "Refresh cache",
            icon=":material/refresh:",
            type="primary",
            size="medium",
            key="btn_refresh_cache",
            on_click=clear_cache_and_reload,
        )

ui.badges(
    [
        ("126.3M orders", "secondary"),
        ("343.1M line items", "secondary"),
        ("56 data tests + 5 unit tests", "outline"),
        ("3 enforced contracts", "outline"),
    ],
    key="status_badges",
)

# ---------------------------------------------------------------------------
# Shared headline KPI calculations (strictly from real filtered rows)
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


def render_kpi_strip() -> None:
    """Four equal-height shadcn metric cards — numbers lead cleanly over labels."""
    c1, c2, c3, c4 = st.columns(4, gap="small")
    with c1:
        ui.metric_card(
            label="Fleet revenue",
            value=format_currency_compact(tot_rev),
            description=f"{tot_orders:,} orders across {tot_trucks} trucks",
            delta="Corp EV +41.0% daily rev",
            key="kpi_rev",
        )
    with c2:
        ui.metric_card(
            label="Gross profit",
            value=format_currency_compact(tot_gp),
            description=f"{blended_margin:.2f}% blended margin",
            delta="+1.34 pp Corp vs Fran",
            key="kpi_gp",
        )
    with c3:
        ui.metric_card(
            label="Loyalty LTV",
            value=format_currency_compact(tot_ltv),
            description=f"{tot_members:,} active loyalty members",
            delta="Champions $1,207 / cust",
            key="kpi_ltv",
        )
    with c4:
        ui.metric_card(
            label="At-risk loyalty LTV",
            value=format_currency_compact(at_risk_ltv),
            description=f"{at_risk_cnt:,} members ({at_risk_share:.1f}% of LTV)",
            delta="20.4d avg recency",
            key="kpi_risk",
        )


def render_fleet_section(show_table: bool = True) -> None:
    if fleet_filtered.empty:
        st.info(
            "No fleet cohorts match the selected filters. Clear Powertrain or Ownership filters to view results.",
            title="No matching fleet cohorts",
            icon=":material/filter_alt_off:",
        )
        return

    col1, col2 = st.columns(2, gap="medium")
    with col1:
        with st.card(
            "Daily revenue per truck :green-badge[:material/verified:]",
            icon=":material/electric_car:",
            caption="Corporate EV leads at $44,890/day (+41.0% vs Corporate ICE)",
        ) as card:
            with card.header_extras.popover("SQL", icon=":material/data_object:"):
                st.code(SQL_FLEET_SUMMARY.format(schema=bundle.schema_label.split()[0]), language="sql")
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_fleet_daily",
            ):
                show_definition_drawer("fleet_economics")
            render_daily_revenue_chart(fleet_filtered, key="chart_fleet_daily")

    with col2:
        with st.card(
            "Revenue, gross profit & margin",
            icon=":material/bar_chart:",
            caption="Corporate fleet beats Franchise by +1.34 pp gross margin",
        ) as card:
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_fleet_margin",
            ):
                show_definition_drawer("fleet_economics")
            render_margin_comparison_chart(fleet_filtered, key="chart_fleet_margin")

    if show_table:
        with st.card(
            "Fleet cohort breakdown",
            icon=":material/table_chart:",
            caption="Source: mart_fleet_unit_economics (450 trucks, 126.3M orders)",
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
        live_left, live_right = st.columns(2, gap="medium")
        with live_left:
            with st.card(
                "Monthly revenue trend (live)",
                icon=":material/show_chart:",
                caption="Queried live from Snowflake mart_fleet_unit_economics",
            ) as card:
                with card.header_extras.popover("SQL", icon=":material/data_object:"):
                    st.code(SQL_MONTHLY_FLEET_TREND.format(schema=bundle.schema_label.split()[0]), language="sql")
                render_live_monthly_trend_chart(bundle.monthly_trend_df, key="chart_live_monthly")
        with live_right:
            if bundle.brand_category_df is not None and not bundle.brand_category_df.empty:
                with st.card(
                    "Gross profit by brand category (live)",
                    icon=":material/restaurant:",
                    caption="Queried live from Snowflake fct_order_items (343.1M rows)",
                ) as card:
                    with card.header_extras.popover("SQL", icon=":material/data_object:"):
                        st.code(SQL_BRAND_CATEGORY.format(schema=bundle.schema_label.split()[0]), language="sql")
                    render_live_brand_category_chart(bundle.brand_category_df, key="chart_live_brand")


def render_rfm_section(show_table: bool = True) -> None:
    if rfm_filtered.empty:
        st.info(
            "No loyalty segments match the current filter. Clear RFM segments to restore all 222,540 members.",
            title="No matching RFM segments",
            icon=":material/filter_alt_off:",
        )
        return

    col1, col2 = st.columns(2, gap="medium")
    with col1:
        with st.card(
            "Lifetime value by RFM segment :green-badge[:material/verified:]",
            icon=":material/groups:",
            caption="$51.03M (24.5% of loyalty LTV) sits in the At Risk tier",
        ) as card:
            with card.header_extras.popover("SQL", icon=":material/data_object:"):
                st.code(SQL_RFM_SUMMARY.format(schema=bundle.schema_label.split()[0]), language="sql")
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_rfm_ltv",
            ):
                show_definition_drawer("customer_rfm")
            render_rfm_ltv_chart(rfm_filtered, key="chart_rfm_ltv")

    with col2:
        with st.card(
            "Order frequency vs recency",
            icon=":material/schedule:",
            caption="At Risk members average 25.6 orders but lapsed to 20.4 days",
        ) as card:
            if card.header_extras.menu_button(
                ":material/more_vert:",
                [":material/menu_book: Metric definition"],
                type="tertiary",
                help="More options",
                key="menu_rfm_recency",
            ):
                show_definition_drawer("customer_rfm")
            render_rfm_recency_orders_chart(rfm_filtered, key="chart_rfm_recency")

    if show_table:
        with st.card(
            "Loyalty segment summary",
            icon=":material/loyalty:",
            caption="Source: mart_customer_rfm (dataset-relative recency, zero No-Orders accounts)",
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
                        color=["#194AFB", "#187A33", "#620FBC", "#C4262E", "#A15600", "#5E5E60"],
                    ),
                    "customer_count": st.column_config.NumberColumn("Customers", format="%,d"),
                    "pct_of_customers": st.column_config.NumberColumn("Share", format="%.2f%%"),
                    "avg_recency_days": st.column_config.NumberColumn("Recency (d)", format="%.1f"),
                    "avg_orders": st.column_config.NumberColumn("Avg orders", format="%.1f"),
                    "avg_aov_usd": st.column_config.NumberColumn("Avg AOV", format="$%.2f"),
                    "ltv_per_customer": st.column_config.NumberColumn("LTV / cust", format="$%,.2f"),
                    "total_ltv_usd": st.column_config.NumberColumn("Total LTV", format="$%,.0f"),
                },
                alt="Loyalty customer RFM segmentation summary across 222,540 members",
            )


def render_pipeline_section() -> None:
    p1, p2, p3, p4 = st.columns(4, gap="small")
    with p1:
        ui.metric_card(
            label="Full dbt build",
            value="74.27s",
            description="74 / 74 nodes passing",
            delta="-10.8% vs 45-node baseline",
            key="pipe_build",
        )
    with p2:
        ui.metric_card(
            label="fct_order_items merge",
            value="16.46s",
            description="4.79M rows (3d window)",
            delta="-55.5% (2.25x faster)",
            key="pipe_items",
        )
    with p3:
        ui.metric_card(
            label="Automated tests",
            value="61",
            description="56 data tests + 5 unit tests",
            delta="100% passing",
            key="pipe_tests",
        )
    with p4:
        ui.metric_card(
            label="Airflow schedule",
            value="06:00 IST",
            description="4-step daily Airflow DAG",
            delta="retries=2 · 20m SLA",
            key="pipe_airflow",
        )

    col1, col2 = st.columns([9, 15], gap="medium")
    with col1:
        with st.card(
            "Snowflake optimization speedup",
            icon=":material/speed:",
            caption="Incremental MERGE + clustering + semi-join pushdown",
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

    with col2:
        with st.card(
            "Production warehouse inventory",
            icon=":material/database:",
            caption="All 10 marts auto-granted SELECT to ANALYST_ROLE via post-hook",
        ):
            st.dataframe(
                bundle.model_catalog_df,
                hide_index=True,
                height=270,
                column_config={
                    "model": st.column_config.TextColumn("Model"),
                    "layer": st.column_config.TextColumn("Layer"),
                    "materialization": st.column_config.TextColumn("Type"),
                    "rows": st.column_config.NumberColumn("Rows", format="%,d"),
                    "build_sec": st.column_config.NumberColumn("Build (s)", format="%.2fs"),
                    "governance": st.column_config.TextColumn("Governance"),
                },
                alt="Production dbt mart inventory with row counts, build times, and governance controls",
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
            "Showing verified Snowflake production outputs (`450` trucks, `126.3M` orders, `222,540` loyalty members). "
            "Configure `dashboard/.streamlit/secrets.toml` with read-only `ANALYST_ROLE` credentials to unlock live monthly "
            "time-series trends and culinary brand-category drilldowns.",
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
