"""Apache ECharts builders styled with yasirnoori/unslop-dashboard restraint.

Design rules applied across every chart:
- Highlight the focal category/winner in brand blue (#194AFB) or semantic status
  color; keep comparison bars in calm slate (#CBD5E1 / #94A3B8).
- Pass DataFrames through `dataset.source` (Arrow transport, Show data toolbar).
- Provide descriptive plain-text `alt` takeaways for every chart.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

BRAND_BLUE = "#194AFB"
NEUTRAL_BAR = "#CBD5E1"
NEUTRAL_DARK = "#64748B"
STATUS_OK = "#187A33"
STATUS_WAIT = "#A15600"
STATUS_BAD = "#C4262E"
STATUS_TRACK = "#620FBC"


def render_daily_revenue_chart(fleet_df: pd.DataFrame, *, key: str = "fleet_daily_rev_chart") -> None:
    """Horizontal bar chart comparing avg daily revenue per truck; highlights top cohort."""
    df = fleet_df.copy()
    df["cohort"] = df["ownership_model"] + " " + df["fleet_powertrain"]
    df = df.sort_values("avg_daily_revenue_usd", ascending=True).reset_index(drop=True)
    top_val = float(df["avg_daily_revenue_usd"].max()) if not df.empty else 0.0

    # Highlight the winning cohort in brand blue; keep comparison cohorts calm slate
    styled_points = [
        {
            "value": float(row.avg_daily_revenue_usd),
            "itemStyle": {"color": BRAND_BLUE if float(row.avg_daily_revenue_usd) == top_val else NEUTRAL_BAR},
        }
        for row in df.itertuples()
    ]

    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": "dollar"},
        "grid": {"left": 12, "right": 64, "top": 12, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "value",
            "axisLabel": {"formatter": "dollar"},
            "splitLine": {"lineStyle": {"type": "dashed"}},
        },
        "yAxis": {
            "type": "category",
            "data": df["cohort"].tolist(),
            "axisTick": {"show": False},
            "axisLine": {"show": False},
        },
        "series": [
            {
                "name": "Avg daily revenue",
                "type": "bar",
                "barMaxWidth": 28,
                "data": styled_points,
                "label": {"show": True, "position": "right", "formatter": "dollar"},
            }
        ],
    }
    chart_height = max(210, 56 + 44 * len(df))
    st.echarts_chart(
        option,
        height=chart_height,
        key=key,
        alt=(
            "Average daily revenue per truck by ownership and powertrain; "
            "Corporate EV leads at $44,890 per day, 41% above Corporate ICE"
        ),
    )


def render_margin_comparison_chart(fleet_df: pd.DataFrame, *, key: str = "fleet_margin_chart") -> None:
    """Bar chart comparing gross profit and blended margin across fleet cohorts."""
    df = fleet_df.copy()
    df["cohort"] = df["ownership_model"] + " " + df["fleet_powertrain"]
    df["revenue_m"] = (df["total_revenue_usd"] / 1_000_000.0).round(2)
    df["gross_profit_m"] = (df["total_gross_profit_usd"] / 1_000_000.0).round(2)
    df = df.sort_values("blended_margin_pct", ascending=False).reset_index(drop=True)

    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"top": 0, "left": 0, "itemGap": 14},
        "grid": {"left": 12, "right": 16, "top": 60, "bottom": 12, "containLabel": True},
        "dataset": {"source": df[["cohort", "revenue_m", "gross_profit_m", "blended_margin_pct"]]},
        "xAxis": {"type": "category", "axisTick": {"show": False}, "axisLabel": {"interval": 0}},
        "yAxis": [
            {"type": "value", "name": "USD (M)", "nameGap": 12, "axisLabel": {"formatter": "${value}M"}},
            {"type": "value", "name": "Margin %", "nameGap": 12, "min": 50, "max": 55, "axisLabel": {"formatter": "{value}%"}},
        ],
        "series": [
            {
                "name": "Revenue ($M)",
                "type": "bar",
                "barMaxWidth": 26,
                "itemStyle": {"color": NEUTRAL_BAR},
                "encode": {"x": "cohort", "y": "revenue_m"},
            },
            {
                "name": "Gross profit ($M)",
                "type": "bar",
                "barMaxWidth": 26,
                "itemStyle": {"color": BRAND_BLUE},
                "encode": {"x": "cohort", "y": "gross_profit_m"},
            },
            {
                "name": "Blended margin %",
                "type": "line",
                "yAxisIndex": 1,
                "symbolSize": 8,
                "itemStyle": {"color": STATUS_OK},
                "lineStyle": {"width": 2.5},
                "encode": {"x": "cohort", "y": "blended_margin_pct"},
            },
        ],
    }
    st.echarts_chart(
        option,
        height=275,
        key=key,
        alt=(
            "Revenue, gross profit, and blended gross margin across fleet cohorts; "
            "Corporate trucks average 53.55% margin vs 52.22% for Franchise"
        ),
    )


def render_rfm_ltv_chart(rfm_df: pd.DataFrame, *, key: str = "rfm_ltv_chart") -> None:
    """Horizontal LTV chart with semantic highlight on At Risk ($51.0M) and Champions."""
    df = rfm_df.sort_values("total_ltv_usd", ascending=True).reset_index(drop=True)
    color_map = {
        "At Risk": STATUS_BAD,
        "Champions": BRAND_BLUE,
        "Loyal": STATUS_OK,
        "Hibernating": STATUS_WAIT,
        "Potential Loyalist": NEUTRAL_BAR,
        "No Orders": NEUTRAL_BAR,
    }
    points = [
        {
            "value": round(float(r.total_ltv_usd) / 1_000_000.0, 2),
            "itemStyle": {"color": color_map.get(r.customer_segment, NEUTRAL_BAR)},
        }
        for r in df.itertuples()
    ]

    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": "$%.2fM"},
        "grid": {"left": 12, "right": 64, "top": 12, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "value",
            "axisLabel": {"formatter": "${value}M"},
            "splitLine": {"lineStyle": {"type": "dashed"}},
        },
        "yAxis": {
            "type": "category",
            "data": df["customer_segment"].tolist(),
            "axisTick": {"show": False},
            "axisLine": {"show": False},
        },
        "series": [
            {
                "name": "Total LTV ($M)",
                "type": "bar",
                "barMaxWidth": 26,
                "data": points,
                "label": {"show": True, "position": "right", "formatter": "${c}M"},
            }
        ],
    }
    st.echarts_chart(
        option,
        height=max(230, 56 + 40 * len(df)),
        key=key,
        alt=(
            "Total loyalty lifetime value by RFM segment; Loyal leads at $52.41M "
            "while At Risk holds $51.03M in immediately recoverable revenue"
        ),
    )


def render_rfm_recency_orders_chart(rfm_df: pd.DataFrame, *, key: str = "rfm_recency_chart") -> None:
    """Comparison of average recency days vs average lifetime orders per segment."""
    df = rfm_df.sort_values("avg_recency_days", ascending=True).reset_index(drop=True)
    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"top": 0, "left": 0, "itemGap": 14},
        "grid": {"left": 12, "right": 28, "top": 60, "bottom": 14, "containLabel": True},
        "dataset": {"source": df[["customer_segment", "avg_recency_days", "avg_orders"]]},
        "xAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLabel": {"interval": 0, "width": 76, "overflow": "break"},
        },
        "yAxis": [
            {"type": "value", "name": "Orders", "nameGap": 12},
            {"type": "value", "name": "Recency (d)", "nameGap": 12},
        ],
        "series": [
            {
                "name": "Avg lifetime orders",
                "type": "bar",
                "barMaxWidth": 26,
                "itemStyle": {"color": BRAND_BLUE},
                "encode": {"x": "customer_segment", "y": "avg_orders"},
            },
            {
                "name": "Avg recency (days)",
                "type": "line",
                "yAxisIndex": 1,
                "symbolSize": 8,
                "itemStyle": {"color": STATUS_BAD},
                "lineStyle": {"width": 2.5},
                "encode": {"x": "customer_segment", "y": "avg_recency_days"},
            },
        ],
    }
    st.echarts_chart(
        option,
        height=275,
        key=key,
        alt=(
            "Average lifetime orders and recency days per RFM segment; At Risk buyers average "
            "25.6 orders like Loyal members but have lapsed to 20.4 days since last purchase"
        ),
    )


def render_benchmark_chart(benchmarks_df: pd.DataFrame, *, key: str = "dbt_benchmark_chart") -> None:
    """Before vs after Snowflake build duration in seconds."""
    df = benchmarks_df[["target", "before_sec", "after_sec"]].copy()
    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": "%.2fs"},
        "legend": {"top": 0, "left": 0, "itemGap": 14},
        "grid": {"left": 12, "right": 24, "top": 60, "bottom": 12, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLabel": {"interval": 0, "width": 110, "overflow": "break"},
        },
        "yAxis": {"type": "value", "name": "Seconds", "nameGap": 12, "axisLabel": {"formatter": "{value}s"}},
        "series": [
            {
                "name": "Before optimization (s)",
                "type": "bar",
                "barMaxWidth": 30,
                "itemStyle": {"color": NEUTRAL_BAR},
                "encode": {"x": "target", "y": "before_sec"},
                "label": {"show": True, "position": "top", "formatter": "{@before_sec}s"},
            },
            {
                "name": "After optimization (s)",
                "type": "bar",
                "barMaxWidth": 30,
                "itemStyle": {"color": BRAND_BLUE},
                "encode": {"x": "target", "y": "after_sec"},
                "label": {"show": True, "position": "top", "formatter": "{@after_sec}s"},
            },
        ],
    }
    st.echarts_chart(
        option,
        height=270,
        key=key,
        alt=(
            "Snowflake dbt build duration before and after incremental clustering optimization; "
            "fct_order_items dropped from 36.99s to 16.46s and full DAG fell from 83.29s to 74.27s"
        ),
    )


def render_live_monthly_trend_chart(monthly_df: pd.DataFrame, *, key: str = "live_monthly_trend") -> None:
    """Live-mode monthly revenue trend split by EV vs ICE."""
    wide = (
        monthly_df.pivot(index="order_month", columns="fleet_powertrain", values="monthly_revenue_usd")
        .fillna(0)
        .reset_index()
    )
    wide["order_month"] = wide["order_month"].astype(str)
    series = []
    for col in [c for c in wide.columns if c != "order_month"]:
        series.append(
            {
                "name": col,
                "type": "line",
                "showSymbol": False,
                "lineStyle": {"width": 2.5},
                "itemStyle": {"color": BRAND_BLUE if col == "EV" else NEUTRAL_DARK},
                "encode": {"x": "order_month", "y": col},
            }
        )
    option = {
        "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
        "legend": {"top": 0, "left": 0},
        "grid": {"left": 12, "right": 16, "top": 36, "bottom": 44, "containLabel": True},
        "dataset": {"source": wide},
        "xAxis": {"type": "category"},
        "yAxis": {"type": "value", "axisLabel": {"formatter": "dollar"}},
        "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 18}],
        "series": series,
    }
    st.echarts_chart(
        option,
        height=300,
        key=key,
        alt="Monthly fleet revenue trend by powertrain (EV vs ICE) from live Snowflake mart_fleet_unit_economics",
    )


def render_live_brand_category_chart(brand_df: pd.DataFrame, *, key: str = "live_brand_cat") -> None:
    """Live-mode culinary brand category gross profit ranking."""
    df = brand_df.sort_values("total_gross_profit_usd", ascending=True).reset_index(drop=True)
    df["gross_profit_m"] = (df["total_gross_profit_usd"] / 1_000_000.0).round(2)
    option = {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": "$%.2fM"},
        "grid": {"left": 12, "right": 56, "top": 12, "bottom": 12, "containLabel": True},
        "dataset": {"source": df[["brand_category", "gross_profit_m"]]},
        "xAxis": {"type": "value", "axisLabel": {"formatter": "${value}M"}},
        "yAxis": {"type": "category", "axisTick": {"show": False}, "axisLine": {"show": False}},
        "series": [
            {
                "name": "Gross profit ($M)",
                "type": "bar",
                "barMaxWidth": 22,
                "itemStyle": {"color": BRAND_BLUE},
                "encode": {"x": "gross_profit_m", "y": "brand_category"},
            }
        ],
    }
    st.echarts_chart(
        option,
        height=max(240, 48 + 26 * len(df)),
        key=key,
        alt="Gross profit in millions USD by culinary brand category from live Snowflake fct_order_items",
    )
