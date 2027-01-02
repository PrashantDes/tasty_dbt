"""Apache ECharts builders for the dark graphite Tasty Bytes dashboard.

Chart conventions:
- Dark graphite surface (#19191B), hairline dashed gridlines, muted mono axis
  ticks (#85858B), and one focal accent per visualization.
- All series draw strictly from verified Snowflake values.
- Plain-text `alt` summaries on every chart.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

INK = "#EDEDED"
INK_2 = "#A1A1A6"
MUTED = "#85858B"
GRID_LINE = "rgba(237, 237, 237, 0.07)"
AXIS_LINE = "rgba(237, 237, 237, 0.10)"
NEUTRAL_BAR = "#2E2E33"
NEUTRAL_BAR_ALT = "#3F3F46"
ACCENT_AMBER = "#F5B942"
ACCENT_BLUE = "#60A5FA"
STATUS_OK = "#4CC38A"
STATUS_BAD = "#E5484D"

MONO_FONT = "Geist Mono, ui-monospace, monospace"
SANS_FONT = "Geist, system-ui, sans-serif"

AXIS_LABEL = {"color": MUTED, "fontSize": 11.5, "fontFamily": MONO_FONT}
AXIS_NAME = {"color": MUTED, "fontSize": 11, "fontFamily": MONO_FONT}
SPLIT_LINE = {"lineStyle": {"color": GRID_LINE, "type": "dashed"}}
TOOLTIP_STYLE = {
    "backgroundColor": "#1F1F22",
    "borderColor": "rgba(237, 237, 237, 0.12)",
    "borderWidth": 1,
    "textStyle": {"color": INK, "fontSize": 12.5, "fontFamily": SANS_FONT},
}


def render_margin_comparison_chart(fleet_df: pd.DataFrame, *, key: str = "fleet_margin_chart") -> None:
    """Focal fleet chart: Revenue and Gross Profit bars with smooth Margin % curve."""
    df = fleet_df.copy()
    df["cohort"] = df["ownership_model"] + " " + df["fleet_powertrain"]
    df["revenue_m"] = (df["total_revenue_usd"] / 1_000_000.0).round(2)
    df["gross_profit_m"] = (df["total_gross_profit_usd"] / 1_000_000.0).round(2)
    df = df.sort_values("blended_margin_pct", ascending=False).reset_index(drop=True)
    max_rev = float(df["revenue_m"].max()) if not df.empty else 3000.0
    y_rev_max = max(500, int(((max_rev * 1.15) // 500 + 1) * 500))

    option = {
        "backgroundColor": "transparent",
        "tooltip": {**TOOLTIP_STYLE, "trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {
            "top": 0,
            "left": 0,
            "itemGap": 16,
            "itemWidth": 10,
            "itemHeight": 10,
            "icon": "roundRect",
            "textStyle": {"color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "grid": {"left": 8, "right": 12, "top": 48, "bottom": 8, "containLabel": True},
        "dataset": {"source": df[["cohort", "revenue_m", "gross_profit_m", "blended_margin_pct"]]},
        "xAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLine": {"lineStyle": {"color": AXIS_LINE}},
            "axisLabel": {"interval": 0, "color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "yAxis": [
            {
                "type": "value",
                "name": "USD (M)",
                "nameGap": 10,
                "nameTextStyle": AXIS_NAME,
                "max": y_rev_max,
                "axisLabel": {**AXIS_LABEL, "formatter": "${value}M"},
                "splitLine": SPLIT_LINE,
            },
            {
                "type": "value",
                "name": "Margin %",
                "nameGap": 10,
                "nameTextStyle": AXIS_NAME,
                "min": 50,
                "max": 55,
                "axisLabel": {**AXIS_LABEL, "formatter": "{value}%"},
                "splitLine": {"show": False},
            },
        ],
        "series": [
            {
                "name": "Revenue ($M)",
                "type": "bar",
                "barMaxWidth": 26,
                "itemStyle": {"color": NEUTRAL_BAR, "borderRadius": [6, 6, 0, 0]},
                "encode": {"x": "cohort", "y": "revenue_m"},
            },
            {
                "name": "Gross profit ($M)",
                "type": "bar",
                "barMaxWidth": 26,
                "itemStyle": {
                    "color": {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": "#F5B942"},
                            {"offset": 1, "color": "rgba(245, 185, 66, 0.35)"},
                        ],
                    },
                    "borderRadius": [6, 6, 0, 0],
                },
                "encode": {"x": "cohort", "y": "gross_profit_m"},
            },
            {
                "name": "Blended margin %",
                "type": "line",
                "smooth": 0.35,
                "yAxisIndex": 1,
                "symbol": "circle",
                "symbolSize": 7,
                "itemStyle": {"color": STATUS_OK, "borderColor": "#19191B", "borderWidth": 1.5},
                "lineStyle": {"width": 2.4, "color": STATUS_OK},
                "encode": {"x": "cohort", "y": "blended_margin_pct"},
            },
        ],
    }
    st.echarts_chart(
        option,
        height=296,
        key=key,
        alt=(
            "Revenue, gross profit, and blended gross margin by fleet cohort; "
            "Corporate trucks average 53.55% margin compared to 52.22% for Franchise"
        ),
    )


def render_rfm_recency_orders_chart(rfm_df: pd.DataFrame, *, key: str = "rfm_recency_chart") -> None:
    """Focal loyalty chart: LTV bars with crimson highlight on At Risk + smooth recency curve."""
    df = rfm_df.sort_values("avg_recency_days", ascending=True).reset_index(drop=True)
    ltv_bars = [
        {
            "value": round(float(r.total_ltv_usd) / 1_000_000.0, 2),
            "itemStyle": {
                "color": (
                    {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": STATUS_BAD},
                            {"offset": 1, "color": "rgba(229, 72, 77, 0.32)"},
                        ],
                    }
                    if r.customer_segment == "At Risk"
                    else NEUTRAL_BAR_ALT
                ),
                "borderRadius": [6, 6, 0, 0],
            },
        }
        for r in df.itertuples()
    ]
    recency_vals = [float(r.avg_recency_days) for r in df.itertuples()]
    order_vals = [float(r.avg_orders) for r in df.itertuples()]

    option = {
        "backgroundColor": "transparent",
        "tooltip": {**TOOLTIP_STYLE, "trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {
            "top": 0,
            "left": 0,
            "itemGap": 16,
            "itemWidth": 10,
            "itemHeight": 10,
            "icon": "roundRect",
            "textStyle": {"color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "grid": {"left": 8, "right": 26, "top": 48, "bottom": 12, "containLabel": True},
        "xAxis": {
            "type": "category",
            "data": df["customer_segment"].tolist(),
            "axisTick": {"show": False},
            "axisLine": {"lineStyle": {"color": AXIS_LINE}},
            "axisLabel": {"interval": 0, "width": 84, "overflow": "break", "color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "yAxis": [
            {
                "type": "value",
                "name": "LTV ($M)",
                "nameGap": 10,
                "nameTextStyle": AXIS_NAME,
                "axisLabel": {**AXIS_LABEL, "formatter": "${value}M"},
                "splitLine": SPLIT_LINE,
            },
            {
                "type": "value",
                "name": "Orders / d",
                "nameGap": 10,
                "nameTextStyle": AXIS_NAME,
                "axisLabel": AXIS_LABEL,
                "splitLine": {"show": False},
            },
        ],
        "series": [
            {
                "name": "Total LTV ($M)",
                "type": "bar",
                "barMaxWidth": 30,
                "itemStyle": {"color": NEUTRAL_BAR_ALT},
                "data": ltv_bars,
            },
            {
                "name": "Avg orders",
                "type": "line",
                "smooth": 0.35,
                "yAxisIndex": 1,
                "symbol": "circle",
                "symbolSize": 6,
                "itemStyle": {"color": ACCENT_BLUE, "borderColor": "#19191B", "borderWidth": 1.5},
                "lineStyle": {"width": 2, "color": ACCENT_BLUE},
                "data": order_vals,
            },
            {
                "name": "Avg recency (days)",
                "type": "line",
                "smooth": 0.35,
                "yAxisIndex": 1,
                "symbol": "circle",
                "symbolSize": 7,
                "itemStyle": {"color": STATUS_BAD, "borderColor": "#19191B", "borderWidth": 1.5},
                "lineStyle": {"width": 2.4, "color": STATUS_BAD},
                "data": recency_vals,
            },
        ],
    }
    st.echarts_chart(
        option,
        height=296,
        key=key,
        alt=(
            "Total LTV, average lifetime orders, and recency days per RFM segment; "
            "At Risk holds $51.03M with 25.6 average orders and 20.4 days since last purchase"
        ),
    )


def render_benchmark_chart(benchmarks_df: pd.DataFrame, *, key: str = "dbt_benchmark_chart") -> None:
    """Before vs after Snowflake build duration on dark graphite."""
    df = benchmarks_df[["target", "before_sec", "after_sec"]].copy()
    option = {
        "backgroundColor": "transparent",
        "tooltip": {**TOOLTIP_STYLE, "trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": "%.2fs"},
        "legend": {
            "top": 0,
            "left": 0,
            "itemGap": 16,
            "itemWidth": 10,
            "itemHeight": 10,
            "icon": "roundRect",
            "textStyle": {"color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "grid": {"left": 8, "right": 14, "top": 48, "bottom": 12, "containLabel": True},
        "dataset": {"source": df},
        "xAxis": {
            "type": "category",
            "axisTick": {"show": False},
            "axisLine": {"lineStyle": {"color": AXIS_LINE}},
            "axisLabel": {"interval": 0, "color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "yAxis": {
            "type": "value",
            "name": "Seconds",
            "nameGap": 10,
            "nameTextStyle": AXIS_NAME,
            "max": 100,
            "axisLabel": {**AXIS_LABEL, "formatter": "{value}s"},
            "splitLine": SPLIT_LINE,
        },
        "series": [
            {
                "name": "Before (s)",
                "type": "bar",
                "barMaxWidth": 28,
                "itemStyle": {"color": NEUTRAL_BAR_ALT, "borderRadius": [6, 6, 0, 0]},
                "encode": {"x": "target", "y": "before_sec"},
                "label": {
                    "show": True,
                    "position": "top",
                    "formatter": "{@before_sec}s",
                    "color": MUTED,
                    "fontSize": 11.5,
                    "fontFamily": MONO_FONT,
                },
            },
            {
                "name": "After (s)",
                "type": "bar",
                "barMaxWidth": 28,
                "itemStyle": {
                    "color": {
                        "type": "linear",
                        "x": 0,
                        "y": 0,
                        "x2": 0,
                        "y2": 1,
                        "colorStops": [
                            {"offset": 0, "color": STATUS_OK},
                            {"offset": 1, "color": "rgba(76, 195, 138, 0.35)"},
                        ],
                    },
                    "borderRadius": [6, 6, 0, 0],
                },
                "encode": {"x": "target", "y": "after_sec"},
                "label": {
                    "show": True,
                    "position": "top",
                    "formatter": "{@after_sec}s",
                    "color": INK,
                    "fontSize": 11.5,
                    "fontFamily": MONO_FONT,
                    "fontWeight": 500,
                },
            },
        ],
    }
    st.echarts_chart(
        option,
        height=392,
        key=key,
        alt=(
            "Snowflake dbt build durations before and after incremental clustering; "
            "fct_order_items dropped from 36.99s to 16.46s and full dbt build fell from 83.29s to 74.27s"
        ),
    )


def render_live_monthly_trend_chart(monthly_df: pd.DataFrame, *, key: str = "live_monthly_trend") -> None:
    """Live-mode monthly revenue trend split by EV vs ICE with smooth dark-graphite curves."""
    wide = (
        monthly_df.pivot(index="order_month", columns="fleet_powertrain", values="monthly_revenue_usd")
        .fillna(0)
        .reset_index()
    )
    wide["order_month"] = wide["order_month"].astype(str)
    series = []
    for col in [c for c in wide.columns if c != "order_month"]:
        color = ACCENT_AMBER if col == "EV" else MUTED
        series.append(
            {
                "name": col,
                "type": "line",
                "smooth": 0.35,
                "showSymbol": False,
                "lineStyle": {"width": 2.4, "color": color},
                "itemStyle": {"color": color},
                "encode": {"x": "order_month", "y": col},
            }
        )
    option = {
        "backgroundColor": "transparent",
        "tooltip": {**TOOLTIP_STYLE, "trigger": "axis", "valueFormatter": "dollar"},
        "legend": {"top": 0, "left": 0, "textStyle": {"color": INK_2, "fontSize": 12}},
        "grid": {"left": 8, "right": 16, "top": 36, "bottom": 44, "containLabel": True},
        "dataset": {"source": wide},
        "xAxis": {"type": "category", "axisLabel": AXIS_LABEL, "axisLine": {"lineStyle": {"color": AXIS_LINE}}},
        "yAxis": {"type": "value", "axisLabel": {**AXIS_LABEL, "formatter": "dollar"}, "splitLine": SPLIT_LINE},
        "dataZoom": [{"type": "inside"}, {"type": "slider", "height": 18}],
        "series": series,
    }
    st.echarts_chart(
        option,
        height=300,
        key=key,
        alt="Monthly fleet revenue by powertrain from live Snowflake mart_fleet_unit_economics",
    )


def render_live_brand_category_chart(brand_df: pd.DataFrame, *, key: str = "live_brand_cat") -> None:
    """Live-mode culinary brand category gross profit ranking."""
    df = brand_df.sort_values("total_gross_profit_usd", ascending=True).reset_index(drop=True)
    df["gross_profit_m"] = (df["total_gross_profit_usd"] / 1_000_000.0).round(2)
    top_val = float(df["gross_profit_m"].max()) if not df.empty else 0.0
    points = [
        {
            "value": float(r.gross_profit_m),
            "itemStyle": {
                "color": ACCENT_AMBER if float(r.gross_profit_m) == top_val else NEUTRAL_BAR_ALT,
                "borderRadius": [0, 4, 4, 0],
            },
        }
        for r in df.itertuples()
    ]
    option = {
        "backgroundColor": "transparent",
        "tooltip": {**TOOLTIP_STYLE, "trigger": "axis", "axisPointer": {"type": "shadow"}, "valueFormatter": "$%.2fM"},
        "grid": {"left": 8, "right": 56, "top": 8, "bottom": 8, "containLabel": True},
        "xAxis": {"type": "value", "axisLabel": {**AXIS_LABEL, "formatter": "${value}M"}, "splitLine": SPLIT_LINE},
        "yAxis": {
            "type": "category",
            "data": df["brand_category"].tolist(),
            "axisTick": {"show": False},
            "axisLine": {"show": False},
            "axisLabel": {"color": INK_2, "fontSize": 12, "fontFamily": SANS_FONT},
        },
        "series": [
            {
                "name": "Gross profit ($M)",
                "type": "bar",
                "barMaxWidth": 20,
                "data": points,
            }
        ],
    }
    st.echarts_chart(
        option,
        height=max(240, 44 + 26 * len(df)),
        key=key,
        alt="Gross profit in millions USD by culinary brand category from live Snowflake fct_order_items",
    )
