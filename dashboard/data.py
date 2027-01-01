"""Data access layer for Tasty Bytes Analytics Dashboard.

Queries Snowflake via `st.connection("snowflake")` (cached with `ttl=15m`) using
read-only `ANALYST_ROLE` when `.streamlit/secrets.toml` or `~/.snowflake/connections.toml`
is configured. When no live credentials are present (for example on a public
portfolio preview), loads the verified Snowflake snapshot outputs verbatim without
inventing synthetic rows or trends.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

CACHE_TTL = timedelta(minutes=15)

# ---------------------------------------------------------------------------
# Snowflake SQL definitions (shown in SQL inspector popovers and run live)
# ---------------------------------------------------------------------------
SQL_FLEET_SUMMARY = """
select
    fleet_powertrain,
    ownership_model,
    count(distinct truck_id) as trucks,
    sum(order_count) as total_orders,
    round(sum(total_line_revenue), 2) as total_revenue_usd,
    round(sum(total_gross_profit), 2) as total_gross_profit_usd,
    round(100.0 * sum(total_gross_profit) / nullif(sum(total_line_revenue), 0), 2) as blended_margin_pct,
    round(avg(avg_daily_revenue), 2) as avg_daily_revenue_usd
from {schema}.mart_fleet_unit_economics
group by 1, 2
order by total_gross_profit_usd desc
""".strip()

SQL_RFM_SUMMARY = """
select
    customer_segment,
    count(*) as customer_count,
    round(100.0 * count(*) / sum(count(*)) over (), 2) as pct_of_customers,
    round(avg(recency_days), 1) as avg_recency_days,
    round(avg(lifetime_orders), 1) as avg_orders,
    round(avg(avg_order_value), 2) as avg_aov_usd,
    round(sum(lifetime_revenue), 2) as total_ltv_usd
from {schema}.mart_customer_rfm
group by customer_segment
order by total_ltv_usd desc
""".strip()

SQL_MONTHLY_FLEET_TREND = """
select
    order_month,
    fleet_powertrain,
    round(sum(total_line_revenue), 2) as monthly_revenue_usd,
    round(sum(total_gross_profit), 2) as monthly_gross_profit_usd,
    round(100.0 * sum(total_gross_profit) / nullif(sum(total_line_revenue), 0), 2) as margin_pct,
    sum(order_count) as order_count
from {schema}.mart_fleet_unit_economics
group by 1, 2
order by 1, 2
""".strip()

SQL_BRAND_CATEGORY = """
select
    brand_category,
    sum(quantity) as units_sold,
    round(sum(line_revenue), 2) as total_revenue_usd,
    round(sum(gross_profit), 2) as total_gross_profit_usd,
    round(100.0 * sum(gross_profit) / nullif(sum(line_revenue), 0), 2) as blended_margin_pct
from {schema}.fct_order_items
group by brand_category
order by total_gross_profit_usd desc
""".strip()

# ---------------------------------------------------------------------------
# Metric glossary (rendered in the right-side definition drawer)
# ---------------------------------------------------------------------------
METRIC_DEFINITIONS: dict[str, dict[str, str]] = {
    "fleet_economics": {
        "title": "Fleet unit economics",
        "model": "TASTY_DBT.PROD.mart_fleet_unit_economics",
        "grain": "One row per truck per calendar month (4,701 rows).",
        "formula": (
            "blended_margin_pct = 100.0 * sum(total_gross_profit) / nullif(sum(total_line_revenue), 0)\n"
            "avg_daily_revenue = gross_order_revenue / nullif(active_operating_days, 0)"
        ),
        "notes": (
            "Reuses the null-safe `margin_pct` dbt macro and classifies trucks from `dim_truck` "
            "using `ev_flag = 1 -> EV` and `franchise_flag = 1 -> Franchise`."
        ),
    },
    "customer_rfm": {
        "title": "Loyalty RFM segmentation",
        "model": "TASTY_DBT.PROD.mart_customer_rfm",
        "grain": "One row per active loyalty member from dim_customer (222,540 rows).",
        "formula": (
            "recency_days = datediff('day', last_order_date, max(order_date))\n"
            "r_score, f_score, m_score = ntile(5) across active buyers\n"
            "Champions: R>=4 & F>=4 & M>=4 | Loyal: R>=3 & F>=3 | At Risk: R<=2 & F>=3"
        ),
        "notes": (
            "Recency is anchored to the dataset's max(order_date) rather than current_date() so "
            "segments remain valid on both historical snapshots and daily production feeds."
        ),
    },
    "pipeline_benchmarks": {
        "title": "Incremental & clustering benchmarks",
        "model": "fct_orders (126.3M) + fct_order_items (343.1M)",
        "grain": "Measured from dbt Snowflake production & dev execution logs.",
        "formula": (
            "fct_orders: incremental MERGE, 3-day lookback, cluster_by(order_date, truck_key)\n"
            "fct_order_items: incremental MERGE, 3-day lookback, cluster_by(order_date, brand_category)"
        ),
        "notes": (
            "Enforced model contracts guard `dim_customer`, `dim_location`, and `fct_orders`. "
            "All 56 data tests persist failures to `*_DBT_TEST__AUDIT`, paired with 5 native dbt unit tests."
        ),
    },
}


@dataclass(frozen=True)
class DataBundle:
    mode: str  # "live" | "snapshot"
    schema_label: str
    fleet_df: pd.DataFrame
    rfm_df: pd.DataFrame
    benchmarks_df: pd.DataFrame
    model_catalog_df: pd.DataFrame
    monthly_trend_df: Optional[pd.DataFrame] = None
    brand_category_df: Optional[pd.DataFrame] = None
    live_error: Optional[str] = None


def _has_snowflake_secrets() -> bool:
    """Return True if `[connections.snowflake]` is configured in Streamlit secrets."""
    try:
        return "connections" in st.secrets and "snowflake" in st.secrets["connections"]
    except Exception:
        return False


def _configured_schema() -> str:
    try:
        cfg = st.secrets["connections"]["snowflake"]
        db = cfg.get("database", "TASTY_DBT")
        sc = cfg.get("schema", "PROD")
        return f"{db}.{sc}"
    except Exception:
        return "TASTY_DBT.PROD"


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _snapshot_fleet_df() -> pd.DataFrame:
    """Exact verified Snowflake output from `mart_fleet_unit_economics` (450 trucks, 126.3M orders)."""
    return pd.DataFrame(
        [
            {
                "fleet_powertrain": "ICE",
                "ownership_model": "Franchise",
                "trucks": 253,
                "total_orders": 72_064_869,
                "total_revenue_usd": 2_995_559_766.25,
                "total_gross_profit_usd": 1_563_254_213.90,
                "blended_margin_pct": 52.19,
                "avg_daily_revenue_usd": 39_017.81,
            },
            {
                "fleet_powertrain": "EV",
                "ownership_model": "Franchise",
                "trucks": 157,
                "total_orders": 43_333_279,
                "total_revenue_usd": 1_655_315_083.75,
                "total_gross_profit_usd": 865_338_519.75,
                "blended_margin_pct": 52.28,
                "avg_daily_revenue_usd": 39_926.54,
            },
            {
                "fleet_powertrain": "ICE",
                "ownership_model": "Corporate",
                "trucks": 24,
                "total_orders": 5_927_237,
                "total_revenue_usd": 233_428_725.00,
                "total_gross_profit_usd": 124_773_370.45,
                "blended_margin_pct": 53.45,
                "avg_daily_revenue_usd": 31_832.89,
            },
            {
                "fleet_powertrain": "EV",
                "ownership_model": "Corporate",
                "trucks": 16,
                "total_orders": 4_992_358,
                "total_revenue_usd": 195_308_438.50,
                "total_gross_profit_usd": 104_836_647.90,
                "blended_margin_pct": 53.68,
                "avg_daily_revenue_usd": 44_890.00,
            },
        ]
    )


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _snapshot_rfm_df() -> pd.DataFrame:
    """Exact verified Snowflake output from `mart_customer_rfm` (222,540 loyalty members)."""
    return pd.DataFrame(
        [
            {
                "customer_segment": "Loyal",
                "customer_count": 52_616,
                "pct_of_customers": 23.64,
                "avg_recency_days": 5.2,
                "avg_orders": 25.5,
                "avg_aov_usd": 39.19,
                "total_ltv_usd": 52_412_915.25,
                "retention_status": "Healthy",
            },
            {
                "customer_segment": "At Risk",
                "customer_count": 49_477,
                "pct_of_customers": 22.23,
                "avg_recency_days": 20.4,
                "avg_orders": 25.6,
                "avg_aov_usd": 40.25,
                "total_ltv_usd": 51_032_725.00,
                "retention_status": "Action needed",
            },
            {
                "customer_segment": "Hibernating",
                "customer_count": 56_362,
                "pct_of_customers": 25.33,
                "avg_recency_days": 19.7,
                "avg_orders": 18.2,
                "avg_aov_usd": 40.21,
                "total_ltv_usd": 41_354_221.00,
                "retention_status": "Win-back",
            },
            {
                "customer_segment": "Champions",
                "customer_count": 31_431,
                "pct_of_customers": 14.12,
                "avg_recency_days": 2.2,
                "avg_orders": 28.7,
                "avg_aov_usd": 42.22,
                "total_ltv_usd": 37_925_724.00,
                "retention_status": "VIP",
            },
            {
                "customer_segment": "Potential Loyalist",
                "customer_count": 32_654,
                "pct_of_customers": 14.67,
                "avg_recency_days": 2.3,
                "avg_orders": 19.2,
                "avg_aov_usd": 40.26,
                "total_ltv_usd": 25_210_152.50,
                "retention_status": "Growing",
            },
        ]
    )


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _benchmarks_df() -> pd.DataFrame:
    """Verified Snowflake dbt before-vs-after optimization benchmarks."""
    return pd.DataFrame(
        [
            {
                "target": "fct_order_items (343.1M)",
                "before_sec": 36.99,
                "after_sec": 16.46,
                "rows_processed_before": "343,091,348 (full)",
                "rows_processed_after": "4,789,142 (3d merge)",
                "improvement": "55.5% faster (2.25x)",
            },
            {
                "target": "fct_orders (126.3M)",
                "before_sec": 14.52,
                "after_sec": 10.18,
                "rows_processed_before": "1,297,655 (no pushdown)",
                "rows_processed_after": "1,297,655 (pushdown + cluster)",
                "improvement": "29.9% faster",
            },
            {
                "target": "Full dbt build DAG",
                "before_sec": 83.29,
                "after_sec": 74.27,
                "rows_processed_before": "45 nodes (30 tests)",
                "rows_processed_after": "74 nodes (56 tests)",
                "improvement": "10.8% faster (+64% scope)",
            },
        ]
    )


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def _model_catalog_df() -> pd.DataFrame:
    """Verified dbt warehouse model inventory, materializations, contracts, and timings."""
    return pd.DataFrame(
        [
            {"model": "fct_order_items", "layer": "Mart (Fact)", "materialization": "incremental", "rows": 343_091_348, "build_sec": 16.46, "governance": "Clustered + ANALYST_ROLE"},
            {"model": "fct_orders", "layer": "Mart (Fact)", "materialization": "incremental", "rows": 126_317_743, "build_sec": 10.18, "governance": "Contract + Clustered + ANALYST_ROLE"},
            {"model": "dim_customer", "layer": "Mart (Dim)", "materialization": "table", "rows": 222_540, "build_sec": 1.83, "governance": "Contract + SCD2 + ANALYST_ROLE"},
            {"model": "mart_customer_rfm", "layer": "Mart (Analytics)", "materialization": "table", "rows": 222_540, "build_sec": 2.63, "governance": "Tested + ANALYST_ROLE"},
            {"model": "fct_daily_truck_sales", "layer": "Mart (Fact)", "materialization": "table", "rows": 129_538, "build_sec": 1.23, "governance": "ANALYST_ROLE"},
            {"model": "dim_location", "layer": "Mart (Dim)", "materialization": "table", "rows": 13_093, "build_sec": 0.62, "governance": "Contract + ANALYST_ROLE"},
            {"model": "mart_fleet_unit_economics", "layer": "Mart (Analytics)", "materialization": "table", "rows": 4_701, "build_sec": 9.18, "governance": "Tested + ANALYST_ROLE"},
            {"model": "dim_date", "layer": "Mart (Dim)", "materialization": "table", "rows": 1_461, "build_sec": 1.17, "governance": "Tested + ANALYST_ROLE"},
            {"model": "dim_truck", "layer": "Mart (Dim)", "materialization": "table", "rows": 450, "build_sec": 0.75, "governance": "Tested + ANALYST_ROLE"},
            {"model": "dim_menu", "layer": "Mart (Dim)", "materialization": "table", "rows": 100, "build_sec": 0.81, "governance": "Seed-enriched + ANALYST_ROLE"},
        ]
    )


def _normalize_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).lower() for c in df.columns]
    return df


def _add_retention_status(rfm_df: pd.DataFrame) -> pd.DataFrame:
    status_map = {
        "Champions": "VIP",
        "Loyal": "Healthy",
        "Potential Loyalist": "Growing",
        "At Risk": "Action needed",
        "Hibernating": "Win-back",
        "No Orders": "Inactive",
    }
    out = rfm_df.copy()
    out["retention_status"] = out["customer_segment"].map(status_map).fillna("Other")
    return out


def load_data(prefer_live: bool = True) -> DataBundle:
    """Load data from Snowflake via `st.connection` when configured, else verified snapshot."""
    schema = _configured_schema()
    if prefer_live and _has_snowflake_secrets():
        try:
            conn = st.connection("snowflake")
            fleet_df = _normalize_cols(conn.query(SQL_FLEET_SUMMARY.format(schema=schema), ttl=CACHE_TTL))
            rfm_df = _add_retention_status(
                _normalize_cols(conn.query(SQL_RFM_SUMMARY.format(schema=schema), ttl=CACHE_TTL))
            )
            monthly_df = _normalize_cols(conn.query(SQL_MONTHLY_FLEET_TREND.format(schema=schema), ttl=CACHE_TTL))
            brand_df = _normalize_cols(conn.query(SQL_BRAND_CATEGORY.format(schema=schema), ttl=CACHE_TTL))
            return DataBundle(
                mode="live",
                schema_label=schema,
                fleet_df=fleet_df,
                rfm_df=rfm_df,
                benchmarks_df=_benchmarks_df(),
                model_catalog_df=_model_catalog_df(),
                monthly_trend_df=monthly_df,
                brand_category_df=brand_df,
            )
        except Exception as exc:
            return DataBundle(
                mode="snapshot",
                schema_label=f"{schema} (verified snapshot)",
                fleet_df=_snapshot_fleet_df(),
                rfm_df=_snapshot_rfm_df(),
                benchmarks_df=_benchmarks_df(),
                model_catalog_df=_model_catalog_df(),
                live_error=str(exc),
            )

    return DataBundle(
        mode="snapshot",
        schema_label="TASTY_DBT.PROD (verified snapshot)",
        fleet_df=_snapshot_fleet_df(),
        rfm_df=_snapshot_rfm_df(),
        benchmarks_df=_benchmarks_df(),
        model_catalog_df=_model_catalog_df(),
    )


def secrets_path_exists() -> bool:
    return (Path(__file__).resolve().parent / ".streamlit" / "secrets.toml").exists()
