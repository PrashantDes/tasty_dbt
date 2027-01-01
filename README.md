<div align="center">

# 🚚 Tasty Bytes — Fleet Profitability, Menu Margin & Loyalty Analytics Platform

**Production-grade Snowflake + dbt Core + Apache Airflow analytics platform transforming 922M+ raw food-truck POS records into a governed, tested Kimball Star Schema.**

[![Snowflake](https://img.shields.io/badge/Snowflake-Cloud%20Warehouse-29B5E8?style=for-the-badge&logo=snowflake&logoColor=white)](https://www.snowflake.com/)
[![dbt Core](https://img.shields.io/badge/dbt%20Core-1.13-FF694B?style=for-the-badge&logo=dbt&logoColor=white)](https://docs.getdbt.com/)
[![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-2.10.5%20(WSL)-017CEE?style=for-the-badge&logo=apacheairflow&logoColor=white)](https://airflow.apache.org/)
[![SQLFluff](https://img.shields.io/badge/SQLFluff-Snowflake%20%2B%20Jinja-0F172A?style=for-the-badge)](https://sqlfluff.com/)
[![GitHub Actions CI](https://img.shields.io/badge/GitHub%20Actions-3--Stage%20dbt%20CI-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](.github/workflows/dbt_ci.yml)
[![Streamlit BI](https://img.shields.io/badge/Streamlit-1.69%20%2B%20shadcn--ui-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](dashboard/streamlit_app.py)

[Architecture](#-system-architecture) • [BI Dashboard](#-interactive-bi-dashboard-streamlit) • [Problems Solved](#-engineering-problems-solved) • [Data Model](#-data-modeling--lineage) • [Airflow Scheduling](#-production-scheduling-with-apache-airflow-wsl) • [Quickstart](#-quickstart)

</div>

---

## 📌 Executive Summary

This repository implements an end-to-end **Analytics Engineering** platform for **Tasty Bytes**, a global food truck network operating across multiple cities, brands, and ordering channels (`POS`, `Mobile`, `Online`). Built on **Snowflake**, modeled with **dbt Core**, linted automatically via **SQLFluff + GitHub Actions CI**, and orchestrated daily at **06:00 IST** using **Apache Airflow 2.10.5 on WSL Ubuntu**, the pipeline turns **922M+ raw transactional rows (~5.2 GB)** into a clean, business-ready **Kimball Star Schema** with historical SCD Type 2 customer tracking, incremental fact processing, automated RBAC grants, and fail-fast data quality gates.

### Production Metrics at a Glance

| Dimension | Verified Production Benchmark |
| :--- | :--- |
| **Raw Source Scale** | **922.1M+ rows** across 6 Snowflake tables (`ORDER_HEADER`: 248.2M, `ORDER_DETAIL`: 673.7M, `CUSTOMER_LOYALTY`: 222.5K, `LOCATION`: 13.1K, `TRUCK`: 450, `MENU`: 100) |
| **Analytics Mart Scale** | **469.5M+ modeled fact rows** (`fct_orders`: 126.3M, `fct_order_items`: 343.1M, `fct_daily_truck_sales`: 129.5K), **5 conformed dimensions**, and **2 executive analytics marts** (`mart_customer_rfm`, `mart_fleet_unit_economics`) |
| **Incremental & Clustering** | **Both** `fct_orders` (`cluster_by=['order_date', 'truck_key']`) and `fct_order_items` (`cluster_by=['order_date', 'brand_category']`) run **incremental `MERGE`** with **3-day sliding lookbacks**, pushdown semi-joins, and `on_schema_change='sync_all_columns'` — cutting `fct_order_items` from **36.99s (343.1M rows)** to **16.46s (4.79M rows)** (**2.25x faster**, **98.6% fewer rows**) |
| **Data Quality & Contracts** | **56 / 56 data tests passing** + **5 dbt native unit tests** (SCD2 boundaries, 3-day lookback, margin/discount edge cases) + **3 enforced model contracts** (`dim_customer`, `dim_location`, `fct_orders`) |
| **End-to-End Build Speed** | **74 / 74 dbt build nodes passing** (16 materialized models + 1 ephemeral, 1 seed, 1 SCD2 snapshot, 56 tests) in **74.27 seconds** — **10.8% faster** than the earlier 45-node pipeline (`83.29s`) despite **+64% more models & tests** |
| **Orchestration & Alerting** | Daily **06:00 IST** (`0 6 * * *`, `tz="Asia/Kolkata"`) Airflow DAG (`dbt_deps >> dbt_source_freshness >> dbt_snapshot >> dbt_build`) with retries, 20m SLA, and Slack/Discord failure webhooks |
| **CI/CD & Governance** | **3-stage GitHub Actions CI** (SQLFluff + DAG syntax lint → offline `dbt parse` → ephemeral `CI_PR_<N>` Snowflake unit tests, `--empty` contract dry-build & safe auto-drop) + automated `ANALYST_ROLE` grants |

---

## 🗺️ System Architecture

> **Editable Excalidraw Source:** Open [`docs/architecture.excalidraw`](docs/architecture.excalidraw) directly in [excalidraw.com](https://excalidraw.com) or the VS Code Excalidraw extension to inspect or customize every layer.

![Tasty Bytes Production Architecture Diagram](docs/architecture.png)

---

## 🧭 Table of Contents

1. [Interactive BI Dashboard (Streamlit)](#-interactive-bi-dashboard-streamlit)
2. [Engineering Problems Solved](#-engineering-problems-solved)
3. [How the Project Was Built (7-Phase Journey)](#-how-the-project-was-built)
4. [Data Modeling & Lineage](#-data-modeling--lineage)
5. [Data Quality, Testing & Circuit Breaker](#-data-quality-testing--circuit-breaker)
6. [Production Scheduling with Apache Airflow (WSL)](#-production-scheduling-with-apache-airflow-wsl)
7. [Taking It to Production](#-taking-it-to-production)
8. [Repository Structure](#-repository-structure)
9. [Quickstart](#-quickstart)
10. [Key Business Insights Discovered](#-key-business-insights-discovered)
11. [Sample Business Queries Enabled](#-sample-business-queries-enabled)
12. [Production Roadmap](#-production-roadmap)

---

## 📈 Interactive BI Dashboard (Streamlit)

Built in [`dashboard/streamlit_app.py`](dashboard/streamlit_app.py) with **Streamlit 1.69**, **`streamlit-shadcn-ui`**, **Apache ECharts**, and **`unslop-dashboard` (Fintrack)** design tokens (Geist typography, hairline borders, equal-height KPI cards, semantic status colors, zero custom CSS hacks). Connects directly to `TASTY_DBT.PROD` via `st.connection("snowflake")` using read-only **`ANALYST_ROLE`** (`15m` query cache), with URL-bound global filters, inline `SQL` query popovers, a right-side Metric Definitions drawer, and a Verified Snapshot preview mode.

### Executive Overview — Fleet Profitability & Loyalty RFM
![Tasty Bytes Streamlit Dashboard — Executive Overview](docs/dashboard_overview.png)

### Pipeline Health — Snowflake Optimization Benchmarks & Warehouse Inventory
![Tasty Bytes Streamlit Dashboard — Pipeline Health](docs/dashboard_pipeline.png)

---

## 🛠️ Engineering Problems Solved

Rather than building a toy SQL script, every component in this project solves a specific production data engineering challenge:

| # | Real-World Problem | Engineered Solution | Measurable Impact |
| :-: | :--- | :--- | :--- |
| **1** | **Expensive full refreshes & late-arriving orders** on 248M+ order headers and 673M+ line items | Scoped staging via `var('start_date')` (`2022-01-01`) and configured **both** `fct_orders` and `fct_order_items` as `incremental` (`merge`) with **3-day sliding lookbacks**, pushdown semi-joins on `stg_order_items` / `int_order_items_priced`, `on_schema_change='sync_all_columns'`, and Snowflake `cluster_by` keys. | Verified in Snowflake: `fct_order_items` dropped from **36.99s (343.1M rows)** to **16.46s (4.79M rows)** (**2.25x speedup**, **98.6% fewer rows**); `fct_orders` dropped from **14.52s** to **10.18s** (**30% faster**) even with the new `dim_location` join. |
| **2** | **Historical customer attribution drift & unused demographic/location data** | Implemented an **SCD Type 2 snapshot** (`customers_snapshot`, `strategy='check'` on `city`, `country`, `favourite_brand`), enriched `dim_customer` with static demographics from `stg_customers` (`gender`, `birthday_date`, `email`), built `dim_location` from `stg_locations`, and joined `fct_orders` via a **point-in-time range join** (`order_ts >= valid_from AND order_ts < valid_to`). | Zero orphaned staging views, exact `customer_city_at_order` historical attribution, and full location-level regional analytics across all 13.1K POS locations. |
| **3** | **Silent financial discrepancies & corrupted BI dashboards** if upstream POS data breaks | Built a **56-test validation suite** including singular reconciliation test `assert_order_total_matches_items` (`abs(order_total - sum(line_price)) <= 0.01`), enabled global `+store_failures: true` into `*_DBT_TEST__AUDIT`, and ran `dbt build` as an Airflow circuit breaker. | Verified via negative testing: a failing staging test immediately fails `dbt_build` and **halts downstream mart rebuilds**, isolating bad records in audit tables. |
| **4** | **Warehouse storage bloat & inconsistent margin formulas** (including divide-by-zero crashes) | Created an **ephemeral intermediate model** (`int_order_items_priced`) compiled inline as a CTE and extracted margin logic into a reusable Jinja macro [`margin_pct(revenue, cost)`](macros/margin_pct.sql) guarded by `nullif(revenue, 0)`. | Zero intermediate storage footprint in Snowflake and guaranteed metric consistency across line-item profitability analytics. |
| **5** | **Unmapped brand categories & sparse calendar gaps** breaking BI time-series and category rollups | Managed a version-controlled CSV seed ([`seeds/truck_brand_category.csv`](seeds/truck_brand_category.csv)) mapping 15 brands to 10 culinary categories in `dim_menu`, and generated a gap-free 4-year `dim_date` table (`1,461` days) using `dbt_utils.date_spine`. | Analysts can slice revenue/margin by `brand_category` and weekend/weekday patterns without ad-hoc `CASE` statements. |
| **6** | **Manual Snowflake permission drift** every time mart tables are rebuilt | Configured a mart-level `+post-hook` in `dbt_project.yml` executing `grant select on {{ this }} to role ANALYST_ROLE` after every build, paired with isolated developer sandbox (`DEV_<USER>`) vs. `PROD` schemas. | BI tools and analysts maintain uninterrupted read-only access to `TASTY_DBT.PROD` without ever gaining write privileges or raw schema access. |
| **7** | **Airflow vs. dbt dependency conflicts & cross-OS Windows/WSL friction** | Separated `~/airflow_venv` (Airflow `2.10.5` pinned with official constraints) and `~/dbt_venv` (`dbt-snowflake`), invoked dbt via absolute binary path (`~/dbt_venv/bin/dbt`), mounted the repository directly into WSL via `TASTY_DBT_PROJECT_DIR`, and parameterized secrets with `env_var()`. | Eliminated transitive Python dependency clashes, avoided local Docker overhead, and removed hardcoded paths and credentials from Git and `profiles.yml`. |
| **8** | **SQL style drift, silent schema breaks & unverified PR logic** | Built a **3-stage GitHub Actions CI pipeline** ([`.github/workflows/dbt_ci.yml`](.github/workflows/dbt_ci.yml)): SQLFluff + DAG syntax lint, offline `dbt parse`, and optional ephemeral `CI_PR_<N>` Snowflake CI running **5 native unit tests**, `dbt build --empty` contract verification, and safe schema teardown via [`macros/drop_pr_schema.sql`](macros/drop_pr_schema.sql). | Enforces code style, catches breaking schema changes via `contract: {enforced: true}`, and validates SCD2/incremental/margin edge cases before merge at near-zero Snowflake credit cost. |
| **9** | **Executive blind spots in loyalty retention & EV/franchise fleet economics** | Built [`mart_customer_rfm`](models/marts/mart_customer_rfm.sql) (dataset-relative recency, `ntile(5)` RFM scoring, preferred channel, and 6 customer segments) and [`mart_fleet_unit_economics`](models/marts/mart_fleet_unit_economics.sql) (monthly EV vs. ICE and Franchise vs. Corporate truck P&L reusing the `margin_pct` macro). | Delivers self-service churn risk segmentation and powertrain/ownership margin comparisons directly in `TASTY_DBT.PROD`. |

<details>
<summary><strong>🔍 Engineering Issues Debugged During Development (Real Build Log Lessons)</strong></summary>

1. **Source Freshness Scope (`invalid identifier 'ORDER_TS'`)**: Applying `loaded_at_field: order_ts` at the source block level caused Snowflake compilation errors on static dimension sources (`menu`, `truck`, `location`, `order_detail`). Fixed by scoping freshness configuration strictly to `order_header` (`warn_after: 24h`, `error_after: 48h`).
2. **Ambiguous Column Resolution in Joins**: Joining `stg_menu` with seed `truck_brand_category` initially triggered Snowflake error `002028: ambiguous column name 'TRUCK_BRAND_NAME'` in `dim_menu`. Fixed by explicitly qualifying every joined column with table aliases (`m.truck_brand_name`).
3. **dbt Config Schema Validation**: Early variable placement triggered `CustomTopLevelKeyDeprecation` (`Additional properties are not allowed ('start_date' was unexpected)`). Fixed by properly nesting project-level parameters under `vars:` in `dbt_project.yml`.
4. **Timezone Drift in Airflow Scheduling**: Default Airflow schedules evaluate in UTC (`06:00 UTC` = `11:30 IST`). Fixed by constructing `start_date` with `pendulum.datetime(2026, 1, 1, tz="Asia/Kolkata")` so daily runs fire accurately at **06:00 IST**.

</details>

---

## 🏗️ How the Project Was Built

The platform evolved iteratively across 7 structured engineering phases:

1. **Phase 1 — Foundation & Snowflake Raw Ingestion**
   - Connected dbt Core (`dbt-snowflake`) to Snowflake POS and loyalty sources (`TASTY_BYTES_SAMPLE_DATA.RAW_POS` and `RAW_CUSTOMER`) and isolated local development inside per-developer sandbox schemas (`TASTY_DBT.DEV_<USER>`).
   - Declared all 6 source tables in [`models/sources.yml`](models/sources.yml) with source freshness SLA thresholds on `order_header` (24h warning / 48h error).
2. **Phase 2 — Modular Staging Layer (Views)**
   - Created 6 lightweight staging views (`stg_orders`, `stg_order_items`, `stg_trucks`, `stg_menu`, `stg_customers`, `stg_locations`) to standardize column naming (`e_mail -> email`), derive `order_date`, scope transactional volume using `var('start_date')`, and filter `stg_order_items` strictly to scoped `stg_orders`.
3. **Phase 3 — Reusable Business Logic (Macro, Seed, Intermediate & SCD Type 2)**
   - Authored [`macros/margin_pct.sql`](macros/margin_pct.sql) for null-safe gross margin percentage calculations.
   - Built [`models/intermediate/int_order_items_priced.sql`](models/intermediate/int_order_items_priced.sql) as an **ephemeral** model computing COGS, gross profit, and margin per order line.
   - Created [`seeds/truck_brand_category.csv`](seeds/truck_brand_category.csv) (explicit Snowflake column types in `dbt_project.yml`) and [`snapshots/customers_snapshot.sql`](snapshots/customers_snapshot.sql) capturing SCD Type 2 changes into `TASTY_DBT.SNAPSHOTS`.
4. **Phase 4 — Kimball Star Schema, Clustering & Executive Analytics Marts**
   - Built 5 conformed dimensions (`dim_customer`, `dim_date`, `dim_truck`, `dim_location`, `dim_menu`) with deterministic surrogate keys via `dbt_utils.generate_surrogate_key`, enriching `dim_customer` with static demographics from `stg_customers` so zero staging views are orphaned.
   - Built 3 core fact tables (`fct_orders`, `fct_order_items`, `fct_daily_truck_sales`)—upgrading **both** `fct_orders` and `fct_order_items` to incremental `MERGE` with 3-day lookbacks, pushdown semi-joins, Snowflake `cluster_by`, and `on_schema_change='sync_all_columns'`.
   - Added 2 executive decision marts: `mart_customer_rfm` (loyalty RFM segmentation & LTV) and `mart_fleet_unit_economics` (monthly EV vs. ICE and Franchise vs. Corporate truck profitability).
5. **Phase 5 — Automated Data Quality & Auditability**
   - Added **55 generic tests** (`unique`, `not_null`, `relationships`, `accepted_values`, `dbt_utils.accepted_range`) across staging and marts plus **1 singular financial reconciliation test** ([`tests/assert_order_total_matches_items.sql`](tests/assert_order_total_matches_items.sql)).
   - Enabled `+store_failures: true` globally so any failed test persists offending rows into `*_DBT_TEST__AUDIT` tables for root-cause inspection.
6. **Phase 6 — Feature Branching, Documentation & SQLFluff CI**
   - Documented models and reusable column definitions ([`models/docs.md`](models/docs.md)), generating the interactive `dbt docs` catalog and lineage graph.
   - Delivered enhancements via feature branches and Pull Requests: **PR #1** added `discount_pct` (`order_discount_amount / nullif(order_amount, 0)`) to `fct_orders`; **PR #2** introduced **SQLFluff** configuration and **GitHub Actions PR CI** (`.github/workflows/dbt_lint.yml`), fixing lint issues across all 14 SQL files.
7. **Phase 7 — Production Promotion & Airflow Orchestration (WSL)**
   - Provisioned production Snowflake target (`TASTY_DBT.PROD`, `DBT_USER`, `DBT_ROLE`, `DBT_WH`, 4 threads) with environment-variable credentials and automated `ANALYST_ROLE` `SELECT` post-hooks.
   - Configured dual-venv **Apache Airflow 2.10.5** on WSL Ubuntu scheduling `tasty_dbt_daily` at **06:00 IST**, verified green production runs (`PASS=45, ERROR=0`), and validated pipeline circuit-breaking with a deliberate staging test failure.

---

## 🧩 Data Modeling & Lineage

### End-to-End dbt Lineage DAG

```mermaid
flowchart LR
    subgraph SRC["Snowflake Raw Sources"]
        S1["RAW_POS.order_header (248.2M)"]
        S2["RAW_POS.order_detail (673.7M)"]
        S3["RAW_POS.menu (100)"]
        S4["RAW_POS.truck (450)"]
        S5["RAW_POS.location (13.1K)"]
        S6["RAW_CUSTOMER.customer_loyalty (222.5K)"]
        SEED["Seed: truck_brand_category (15 brands)"]
    end

    subgraph STG["Staging (Views)"]
        V1["stg_orders"]
        V2["stg_order_items"]
        V3["stg_menu"]
        V4["stg_trucks"]
        V5["stg_locations"]
        V6["stg_customers"]
    end

    subgraph PREP["Prep & History"]
        INT["int_order_items_priced (Ephemeral + margin_pct)"]
        SNAP["customers_snapshot (SCD Type 2)"]
    end

    subgraph MARTS["Analytics Marts (TASTY_DBT.PROD + ANALYST_ROLE)"]
        D1["dim_customer (222.5K • SCD2 + Demo)"]
        D2["dim_truck (450)"]
        D3["dim_menu (100)"]
        D4["dim_date (1,461)"]
        D5["dim_location (13.1K)"]
        F1["fct_orders (126.3M • Incr + Clustered)"]
        F2["fct_order_items (343.1M • Incr + Clustered)"]
        F3["fct_daily_truck_sales (129.5K)"]
        M1["mart_customer_rfm (222.5K)"]
        M2["mart_fleet_unit_economics"]
    end

    S1 --> V1
    S2 --> V2
    V1 --> V2
    S3 --> V3
    S4 --> V4
    S5 --> V5
    S6 --> V6
    S6 --> SNAP

    V2 --> INT
    V3 --> INT
    SNAP --> D1
    V6 --> D1
    V4 --> D2
    V3 --> D3
    SEED --> D3
    V5 --> D5

    V1 --> F1
    V2 --> F1
    D1 --> F1
    D2 --> F1
    D5 --> F1

    INT --> F2
    F1 --> F2
    D3 --> F2

    V1 --> F3
    V4 --> F3

    F1 --> M1
    D1 --> M1

    F1 --> M2
    F2 --> M2
    D2 --> M2
```

### Kimball Star Schema ERD

```mermaid
erDiagram
    DIM_DATE ||--o{ FCT_ORDERS : "order_date = date_day"
    DIM_TRUCK ||--o{ FCT_ORDERS : "truck_key"
    DIM_LOCATION ||--o{ FCT_ORDERS : "location_key"
    DIM_CUSTOMER ||--o{ FCT_ORDERS : "SCD2 point-in-time range join"
    FCT_ORDERS ||--|{ FCT_ORDER_ITEMS : "order_id"
    DIM_MENU ||--o{ FCT_ORDER_ITEMS : "menu_item_key"
    DIM_LOCATION ||--o{ FCT_ORDER_ITEMS : "location_key"
    DIM_TRUCK ||--o{ FCT_DAILY_TRUCK_SALES : "truck_id"
    DIM_DATE ||--o{ FCT_DAILY_TRUCK_SALES : "order_date"
    DIM_CUSTOMER ||--|| MART_CUSTOMER_RFM : "current profile"
    DIM_TRUCK ||--o{ MART_FLEET_UNIT_ECONOMICS : "monthly truck P&L"

    FCT_ORDERS {
        number order_id PK
        date order_date FK
        timestamp order_ts
        varchar truck_key FK
        varchar customer_key FK
        varchar location_key FK
        varchar order_channel
        varchar truck_city
        varchar order_location_city
        varchar order_location_region
        varchar customer_city_at_order
        number order_amount
        number order_total
        number discount_pct
        number item_count
        number total_quantity
    }

    FCT_ORDER_ITEMS {
        number order_detail_id PK
        number order_id FK
        date order_date
        varchar truck_key FK
        varchar customer_key FK
        varchar location_key FK
        varchar menu_item_key FK
        varchar brand_category
        number quantity
        number line_revenue
        number cost_of_goods
        number gross_profit
        number margin_pct
    }

    FCT_DAILY_TRUCK_SALES {
        date order_date PK
        number truck_id PK
        varchar primary_city
        number order_count
        number total_revenue
    }

    DIM_CUSTOMER {
        varchar customer_key PK
        number customer_id
        varchar full_name
        varchar gender
        date birthday_date
        varchar email
        varchar city
        varchar country
        varchar favourite_brand
        date sign_up_date
        timestamp valid_from
        timestamp valid_to
        boolean is_current
    }

    DIM_TRUCK {
        varchar truck_key PK
        number truck_id
        varchar primary_city
        varchar region
        varchar country
        number franchise_flag
        number ev_flag
        date truck_opening_date
    }

    DIM_LOCATION {
        varchar location_key PK
        number location_id
        varchar location_name
        varchar city
        varchar region
        varchar country
    }

    DIM_MENU {
        varchar menu_item_key PK
        number menu_item_id
        varchar menu_item_name
        varchar menu_type
        varchar truck_brand_name
        varchar brand_category
        varchar item_category
        varchar item_subcategory
        number sale_price_usd
    }

    DIM_DATE {
        date date_day PK
        number year
        number month
        varchar month_name
        number day_of_week
        varchar day_name
        boolean is_weekend
    }

    MART_CUSTOMER_RFM {
        number customer_id PK
        varchar customer_key FK
        date as_of_date
        number recency_days
        number lifetime_orders
        number lifetime_revenue
        varchar preferred_channel
        number rfm_score
        varchar customer_segment
    }

    MART_FLEET_UNIT_ECONOMICS {
        varchar truck_month_key PK
        date order_month
        varchar truck_key FK
        varchar fleet_powertrain
        varchar ownership_model
        number active_operating_days
        number distinct_locations_served
        number gross_order_revenue
        number total_gross_profit
        number gross_margin_pct
    }
```

### Complete Asset Inventory

| Layer | Model / Asset | Materialization | Verified Rows | Key Design Details |
| :--- | :--- | :--- | ---: | :--- |
| **Staging** | `stg_orders` | `view` | Scoped `>= 2022-01-01` | Filters `order_header` by `var('start_date')`; casts `location_id` to `NUMBER(38,0)`; derives `order_date`. |
| **Staging** | `stg_order_items` | `view` | Scoped to `stg_orders` | Filters `order_detail` to active orders; prevents orphan line items. |
| **Staging** | `stg_trucks` | `view` | 450 | Fleet attributes (`primary_city`, `franchise_flag`, `ev_flag`). |
| **Staging** | `stg_menu` | `view` | 100 | Menu catalog with `cost_of_goods_usd` and `sale_price_usd`. |
| **Staging** | `stg_customers` | `view` | 222,540 | Standardizes static loyalty demographics (`gender`, `birthday_date`, `e_mail -> email`) for `dim_customer`. |
| **Staging** | `stg_locations` | `view` | 13,093 | Geographic POS location hierarchy feeding `dim_location`. |
| **Seed** | `truck_brand_category` | `seed` (table) | 15 | Explicit `varchar` types; maps 15 truck brands to 10 culinary categories. |
| **Snapshot** | `customers_snapshot` | `snapshot` (SCD2) | 222,540 | `target_schema='snapshots'`, `strategy='check'` on `city`, `country`, `favourite_brand`. |
| **Intermediate** | `int_order_items_priced` | `ephemeral` | Inline CTE | Computes `cost_of_goods`, `gross_profit`, and `margin_pct()` macro with zero storage cost. |
| **Mart (Dim)** | `dim_customer` | `table` | 222,540 | SCD Type 2 versions enriched with `stg_customers` demographics (`gender`, `birthday_date`, `email`). |
| **Mart (Dim)** | `dim_date` | `table` | 1,461 | 2022–2025 calendar spine via `dbt_utils.date_spine` with `is_weekend`. |
| **Mart (Dim)** | `dim_truck` | `table` | 450 | Conformed truck dimension with MD5 `truck_key`, `ev_flag`, and `franchise_flag`. |
| **Mart (Dim)** | `dim_location` | `table` | 13,093 | Conformed POS location dimension (`location_key`, `location_name`, `city`, `region`, `country`). |
| **Mart (Dim)** | `dim_menu` | `table` | 100 | Conformed menu dimension enriched with `brand_category` seed. |
| **Mart (Fact)** | `fct_orders` | `incremental` | **126,317,743** | `merge` on `order_id`, 3-day lookback + item semi-join pushdown, `cluster_by=['order_date', 'truck_key']`, SCD2 + `dim_location` join, `discount_pct`, `tags=['daily']`. |
| **Mart (Fact)** | `fct_order_items` | `incremental` | **343,091,348** | `merge` on `order_detail_id`, 3-day lookback + pushdown, `cluster_by=['order_date', 'brand_category']`, COGS/profit/margin %, `tags=['daily']`. |
| **Mart (Fact)** | `fct_daily_truck_sales` | `table` | **129,538** | Pre-aggregated daily truck revenue and order counts by `primary_city`. |
| **Mart (Analytics)** | `mart_customer_rfm` | `table` | **222,540** | Loyalty RFM segmentation (`ntile(5)` scores, dataset-relative recency, preferred channel, LTV, 6 segments). |
| **Mart (Analytics)** | `mart_fleet_unit_economics` | `table` | **4,701** | Monthly EV vs. ICE and Franchise vs. Corporate truck profitability, margin %, operating days, and location coverage (`9.18s`). |

### Verified Snowflake Optimization Benchmarks (Before vs. After)

| Target / Pipeline | Before Optimization | After Optimization | Verified Gain |
| :--- | :--- | :--- | :--- |
| **`fct_order_items`** (`343.1M` total rows) | Full table rebuild: `343,091,348` rows in **`36.99s`** | Incremental 3-day `MERGE` + clustering: `4,789,142` rows in **`16.46s`** | **98.6% fewer rows**, **55.5% faster (2.25x)** |
| **`fct_orders`** (`126.3M` total rows) | Incremental merge without item pushdown: **`14.52s`** | Incremental merge + item semi-join pushdown + clustering + `dim_location`: **`10.18s`** | **29.9% faster** with richer schema |
| **Full `dbt build` DAG** | 45 nodes (`13` models, `30` tests) in **`83.29s`** | **74 nodes** (`16` models, `56` tests, +3 new marts) in **`74.27s`** (`PASS=74, ERROR=0`) | **+64% more coverage, 10.8% faster end-to-end** |

---

## ✅ Data Quality, Testing & Circuit Breaker

Every `dbt build` enforces **56 automated data quality assertions** inline with model execution, plus source freshness monitoring:

| Category | Count | Checks Enforced |
| :--- | :-: | :--- |
| **Uniqueness (`unique`)** | 15 | Primary & surrogate keys across `stg_orders`, `stg_order_items`, `stg_locations`, `stg_customers`, all 5 dimensions, `fct_orders`, `fct_order_items`, `mart_customer_rfm`, and `mart_fleet_unit_economics`. |
| **Completeness (`not_null`)** | 24 | All 15 unique keys plus 9 critical non-null fields (`valid_from`, `valid_to`, `order_date`, `truck_key`, `menu_item_key`, `customer_segment`, `fleet_powertrain`, `ownership_model`). |
| **Referential Integrity (`relationships`)** | 11 | Foreign-key integrity across staging, star schema, and executive marts (`stg_orders -> stg_trucks / stg_locations`, `stg_order_items -> stg_orders`, `fct_orders -> dim_date / dim_truck / dim_location / dim_customer`, `fct_order_items -> dim_menu / dim_location`, `mart_customer_rfm -> dim_customer`, `mart_fleet_unit_economics -> dim_truck`). |
| **Domain & Boundary Rules** | 5 | `accepted_values` on `order_channel` (`Mobile`, `POS`, `Online`), `customer_segment` (6 RFM tiers), `fleet_powertrain` (`EV`, `ICE`), `ownership_model` (`Franchise`, `Corporate`), and `dbt_utils.accepted_range` on line `quantity` (`1..50`). |
| **Financial Reconciliation (Singular)** | 1 | [`tests/assert_order_total_matches_items.sql`](tests/assert_order_total_matches_items.sql) verifies every order header total matches the sum of its line prices within `±$0.01`. |
| **Source Freshness SLA** | 1 | `order_header.order_ts` monitored via `dbt source freshness` (`warn_after: 24h`, `error_after: 48h`). |

### Model Contracts & dbt Native Unit Tests

To prevent silent breaking schema changes and test tricky SQL edge cases without scanning hundreds of millions of rows:

- **Enforced Model Contracts (`contract: {enforced: true}`)**: Enabled on `dim_customer`, `dim_location`, and `fct_orders` in [`models/marts/_marts.yml`](models/marts/_marts.yml) with explicit Snowflake data types (`number(38, 0)`, `number(38, 4)`, `float`, `varchar`, `date`, `timestamp_ntz`, `boolean`). Any unintended column drop, rename, or type drift fails at build time.
- **5 Native dbt Unit Tests** ([`models/marts/_unit_tests.yml`](models/marts/_unit_tests.yml)):
  1. `test_fct_orders_scd2_point_in_time_and_zero_discount` — verifies `valid_from <= order_ts < valid_to` boundary matching (zero duplicate fan-out), guest orders (`customer_id is null`), and `discount_pct` divide-by-zero protection.
  2. `test_fct_orders_incremental_3day_lookback` — runs with `is_incremental: true` and mocked `this` to prove only orders inside the 3-day lookback window are reprocessed.
  3. `test_fct_order_items_margin_and_zero_revenue` — verifies line profitability, `brand_category` join, and null-safe `margin_pct` when revenue is `0`.
  4. `test_mart_customer_rfm_no_orders_and_preferred_channel` — verifies dataset-relative `as_of_date` recency, `preferred_channel` ranking, and `No Orders` handling.
  5. `test_mart_fleet_unit_economics_powertrain_and_margin` — verifies `EV`/`ICE` and `Franchise`/`Corporate` classification, distinct locations served, `avg_daily_revenue`, and `margin_pct()` reuse.

### Persisted Failure Auditing & Fail-Fast Verification
- **Audit Tables**: `data_tests.tasty_dbt.+store_failures: true` materializes any failing records into Snowflake's `*_DBT_TEST__AUDIT` schema so engineers can query exact bad rows immediately without re-running expensive scans.
- **Verified Circuit-Breaker Behavior**: Tested end-to-end by temporarily removing `'POS'` from `stg_orders.order_channel` accepted values and triggering the Airflow DAG—`dbt_build` turned red, pinpointed the failing staging test in Airflow logs, and **stopped before rebuilding any downstream mart tables with corrupted data**. Restoring `'POS'` immediately returned the DAG to green (`PASS=45, WARN=0, ERROR=0`).

---

## ⏰ Production Scheduling with Apache Airflow (WSL)

The pipeline is orchestrated daily using **Apache Airflow 2.10.5** running natively on **WSL Ubuntu** (no Docker overhead), executing directly against the cloned repository configured via `TASTY_DBT_PROJECT_DIR`.

### Airflow Orchestration Flow

```mermaid
flowchart LR
    CRON["Daily Trigger • 06:00 IST (0 6 * * *) • catchup=False"] --> T1["Task 1: dbt_deps (Sync dbt_utils 1.4.2)"]
    T1 --> T2["Task 2: dbt_source_freshness (SLA Check • STRICT_FRESHNESS toggle)"]
    T2 --> T3["Task 3: dbt_snapshot (Capture SCD2 history first)"]
    T3 --> T4["Task 4: dbt_build (Seeds + 17 Models + Contracts + 56 Tests)"]
    T4 --> GATE{"All Upstream Tests Pass?"}
    GATE -- "Yes (74/74 PASS)" --> PROD["TASTY_DBT.PROD Updated + GRANT SELECT to ANALYST_ROLE"]
    GATE -- "No (Fail-Fast)" --> HALT["Task Fails • Downstream Marts Halted • Slack/Discord Webhook Alert"]
```

### Why This Architecture Works Cleanly in Production
1. **Dual Isolated Virtual Environments**: Apache Airflow (`~/airflow_venv`, installed with official Airflow `2.10.5` constraint files) and dbt (`~/dbt_venv`, `dbt-snowflake`) live in separate virtual environments so their Python dependencies never collide. Tasks invoke dbt by its absolute binary path (`~/dbt_venv/bin/dbt`) without shell activation.
2. **Strict Topological Ordering (`dbt_deps >> dbt_source_freshness >> dbt_snapshot >> dbt_build`)**: Source freshness SLAs are checked first (configurable via `STRICT_FRESHNESS=true` for live feeds or warn-only on static historical datasets), `dbt_snapshot` records SCD Type 2 changes **before** `dim_customer` and `fct_orders` build, and `dbt_build` enforces contracts and all 56 data tests inline.
3. **Production Resilience & Alerting**: Configured with `retries=2`, `retry_delay=5m`, `execution_timeout=30m`, `sla=20m`, `max_active_runs=1`, and a zero-dependency stdlib `on_failure_callback` posting structured alerts to Slack or Discord when `AIRFLOW_ALERT_WEBHOOK_URL` is set.
4. **Timezone-Aware Scheduling & Shared Filesystem**: Uses `pendulum.datetime(2026, 1, 1, tz="Asia/Kolkata")` (`06:00 IST`, `catchup=False`) and `TASTY_DBT_PROJECT_DIR` so local edits sync cleanly into WSL Ubuntu without hardcoded paths.

### Production Airflow DAG ([`airflow/dags/tasty_dbt_daily.py`](airflow/dags/tasty_dbt_daily.py))

```python
from datetime import timedelta
import os
import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator

DBT_BIN = os.environ.get("DBT_BIN", os.path.expanduser("~/dbt_venv/bin/dbt"))
PROJECT_DIR = os.environ.get("TASTY_DBT_PROJECT_DIR", "/opt/tasty_dbt")
STRICT_FRESHNESS = os.environ.get("STRICT_FRESHNESS", "false").lower() == "true"

# Full DAG (including stdlib Slack/Discord `notify_on_failure` webhook callback)
# lives in airflow/dags/tasty_dbt_daily.py
default_args = {
    "owner": "analytics_engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
    "sla": timedelta(minutes=20),
    "on_failure_callback": notify_on_failure,
}

with DAG(
    dag_id="tasty_dbt_daily",
    default_args=default_args,
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Kolkata"),
    schedule="0 6 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["dbt", "snowflake", "production"],
) as dag:
    # dbt_deps >> dbt_source_freshness >> dbt_snapshot >> dbt_build
```

<details>
<summary><strong>📋 Complete WSL Ubuntu Airflow + dbt Setup Runbook (No Docker)</strong></summary>

```bash
# 1. Install Python venv tools in WSL Ubuntu
sudo apt update && sudo apt install -y python3-venv python3-pip

# 2. Create isolated dbt environment
python3 -m venv ~/dbt_venv
~/dbt_venv/bin/pip install --upgrade pip
~/dbt_venv/bin/pip install dbt-snowflake

# 3. Export Snowflake credentials & project path (never committed to Git)
echo 'export DBT_SNOWFLAKE_ACCOUNT="<your_account_identifier>"' >> ~/.bashrc
echo 'export DBT_SNOWFLAKE_PASSWORD="<your_password>"' >> ~/.bashrc
echo 'export TASTY_DBT_PROJECT_DIR="<WSL_PROJECT_PATH>"' >> ~/.bashrc
source ~/.bashrc

# 4. Configure production profile at ~/.dbt/profiles.yml (target: prod)
mkdir -p ~/.dbt
cat <<'EOF' > ~/.dbt/profiles.yml
tasty_dbt:
  target: prod
  outputs:
    prod:
      type: snowflake
      account: "{{ env_var('DBT_SNOWFLAKE_ACCOUNT') }}"
      user: DBT_USER
      password: "{{ env_var('DBT_SNOWFLAKE_PASSWORD') }}"
      role: DBT_ROLE
      warehouse: DBT_WH
      database: TASTY_DBT
      schema: PROD
      threads: 4
EOF

# 5. Validate dbt end-to-end before wiring Airflow
cd "<WSL_PROJECT_PATH>"
~/dbt_venv/bin/dbt debug
~/dbt_venv/bin/dbt parse
~/dbt_venv/bin/dbt snapshot
~/dbt_venv/bin/dbt build

# 6. Install Apache Airflow 2.10.5 in its own constrained environment
python3 -m venv ~/airflow_venv
source ~/airflow_venv/bin/activate
AIRFLOW_VERSION=2.10.5
PYTHON_VERSION="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
pip install "apache-airflow==${AIRFLOW_VERSION}" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

echo 'export AIRFLOW_HOME=~/airflow' >> ~/.bashrc
echo 'export AIRFLOW__CORE__LOAD_EXAMPLES=False' >> ~/.bashrc
source ~/.bashrc
mkdir -p ~/airflow/dags

# 7. Copy repo DAG into Airflow, validate syntax & start UI (http://localhost:8080)
cp "$TASTY_DBT_PROJECT_DIR/airflow/dags/tasty_dbt_daily.py" ~/airflow/dags/
python ~/airflow/dags/tasty_dbt_daily.py
airflow standalone
```

</details>

---

## 🚀 Taking It to Production

Moving from local prototypes to a production analytics platform required separating development and production concerns across security, CI/CD, compute, and observability:

| Production Pillar | Local Development (`dev`) | Production (`prod`) |
| :--- | :--- | :--- |
| **Snowflake Target Schema** | `TASTY_DBT.DEV_<USER>` (isolated developer sandbox) | `TASTY_DBT.PROD` + `TASTY_DBT.SNAPSHOTS` |
| **Service Identity & RBAC** | Developer credentials | Dedicated `DBT_USER` / `DBT_ROLE` on `DBT_WH` (4 threads); automated `+post-hook` grants `SELECT` on all marts to read-only `ANALYST_ROLE` |
| **Secrets Management** | Local `~/.dbt/profiles.yml` (outside repo) | Externalized via `env_var('DBT_SNOWFLAKE_ACCOUNT')` & `env_var('DBT_SNOWFLAKE_PASSWORD')`; `.env`, `.user.yml`, `target/` excluded via `.gitignore` |
| **Code Quality & CI/CD** | Local `sqlfluff lint models` + `dbt test --select test_type:unit` | **3-Stage GitHub Actions CI** ([`dbt_ci.yml`](.github/workflows/dbt_ci.yml)): SQLFluff + DAG lint → offline `dbt parse` → ephemeral `CI_PR_<N>` Snowflake unit tests, `--empty` contract check & `drop_pr_schema` teardown |
| **Change Management** | Feature branches + model contracts | Reviewed Pull Requests merged to `main`; breaking schema drifts blocked by `contract: {enforced: true}` |
| **Orchestration** | Manual `dbt build` runs | Daily automated **Airflow 2.10.5** DAG (`06:00 IST`) with `dbt_deps >> dbt_source_freshness >> dbt_snapshot >> dbt_build`, retries, 20m SLA & Slack/Discord webhooks |
| **Failure Recovery & Audit** | Console output inspection | Persisted failure rows in `*_DBT_TEST__AUDIT`, Airflow task logs, and one-click task clearing/re-runs |
| **Documentation & Lineage** | Inline YAML & `models/docs.md` blocks | `dbt docs generate` + `dbt docs serve` interactive catalog & column-level lineage |

---

## 📁 Repository Structure

```text
tasty_dbt/
├── .github/
│   └── workflows/
│       └── dbt_ci.yml                      # 3-stage CI: SQLFluff/DAG lint, offline dbt parse, ephemeral Snowflake PR CI
├── airflow/
│   └── dags/
│       └── tasty_dbt_daily.py              # Hardened 06:00 IST Airflow DAG (freshness, retries, SLA, webhook alerts)
├── dashboard/
│   ├── .streamlit/
│   │   ├── config.toml                     # Geist + hairline #194AFB light/dark BI theme (unslop-dashboard tokens)
│   │   └── secrets.toml.example            # Read-only ANALYST_ROLE Snowflake secrets template
│   ├── charts.py                           # Apache ECharts builders with restrained semantic palette & alt takeaways
│   ├── data.py                             # st.connection('snowflake') cached queries + verified snapshot fallback
│   ├── requirements.txt                    # Streamlit 1.60+ & streamlit-shadcn-ui dependencies
│   └── streamlit_app.py                    # 4-view executive BI app (Fleet, Loyalty RFM, Pipeline Health)
├── docs/
│   ├── architecture.png                    # High-resolution Excalidraw-style architecture diagram
│   ├── architecture.excalidraw             # Editable Excalidraw v2 diagram source
│   ├── dashboard_overview.png              # Live Streamlit BI screenshot — Executive Overview
│   └── dashboard_pipeline.png              # Live Streamlit BI screenshot — Pipeline Health & Benchmarks
├── macros/
│   ├── drop_pr_schema.sql                  # Safe CI schema cleanup macro (restricted to CI_PR_* prefix)
│   └── margin_pct.sql                      # Null-safe gross margin % Jinja macro
├── models/
│   ├── docs.md                             # Reusable dbt doc blocks (order_channel definitions)
│   ├── sources.yml                         # Snowflake raw sources & order_header freshness SLAs
│   ├── staging/
│   │   ├── _staging.yml                    # Staging schema tests (13 generic tests)
│   │   ├── stg_orders.sql                  # Date-scoped order headers with integer location_id (view)
│   │   ├── stg_order_items.sql             # Scoped order line items (view)
│   │   ├── stg_trucks.sql                  # Fleet master attributes (view)
│   │   ├── stg_menu.sql                    # Menu items & COGS/sale prices (view)
│   │   ├── stg_customers.sql               # Static loyalty demographics feeding dim_customer (view)
│   │   └── stg_locations.sql               # Geographic POS locations feeding dim_location (view)
│   ├── intermediate/
│   │   └── int_order_items_priced.sql      # Ephemeral line-item COGS, profit & margin CTE
│   └── marts/
│       ├── _marts.yml                      # Mart documentation, 3 enforced contracts & 42 data quality tests
│       ├── _unit_tests.yml                 # 5 dbt native unit tests (SCD2, 3-day lookback, margin, RFM, fleet)
│       ├── dim_customer.sql                # SCD Type 2 + demographic customer dimension
│       ├── dim_date.sql                    # 2022–2025 calendar spine (dbt_utils)
│       ├── dim_location.sql                # Conformed POS location dimension (13.1K locations)
│       ├── dim_menu.sql                    # Menu dimension enriched with brand_category seed
│       ├── dim_truck.sql                   # Truck dimension with EV & franchise flags
│       ├── fct_orders.sql                  # Incremental & clustered order fact (3-day lookback, SCD2 + location join)
│       ├── fct_order_items.sql             # Incremental & clustered line-item profitability fact (343.1M rows)
│       ├── fct_daily_truck_sales.sql       # Daily truck revenue & order rollups
│       ├── mart_customer_rfm.sql           # Loyalty RFM segmentation & LTV mart (6 segments)
│       └── mart_fleet_unit_economics.sql   # Monthly EV vs. ICE & Franchise vs. Corporate truck P&L mart
├── seeds/
│   └── truck_brand_category.csv            # 15 truck brands -> 10 culinary categories
├── snapshots/
│   └── customers_snapshot.sql              # SCD Type 2 snapshot (strategy='check')
├── tests/
│   └── assert_order_total_matches_items.sql# Singular financial reconciliation test (±$0.01)
├── .sqlfluff                               # Snowflake + Jinja SQLFluff formatting policy
├── .sqlfluffignore                         # Excluded generated artifacts & date spine
├── dbt_project.yml                         # Materializations, vars, seed types, post-hooks & audit config
├── packages.yml                            # dbt-labs/dbt_utils dependency declaration
└── package-lock.yml                        # Pinned package version (dbt_utils 1.4.2)
```

---

## ⚡ Quickstart

### Prerequisites
- Snowflake account with access to `TASTY_BYTES_SAMPLE_DATA` (`RAW_POS`, `RAW_CUSTOMER`) and target database `TASTY_DBT`
- Python 3.11+ with `dbt-snowflake` and `sqlfluff`

### Run Locally

```bash
# 1. Clone the repository
git clone https://github.com/PrashantDes/tasty_dbt.git
cd tasty_dbt

# 2. Install locked dbt packages (dbt_utils 1.4.2)
dbt deps

# 3. Verify Snowflake connectivity & profile configuration
dbt debug

# 4. Run source freshness checks on order_header
dbt source freshness

# 5. Run fast dbt native unit tests (no full table scans)
dbt test --select test_type:unit

# 6. Execute SCD Type 2 snapshot, then build & test all models + contracts
dbt snapshot
dbt build

# 7. Optional: run only daily-tagged core fact models
dbt build --select tag:daily

# 8. Run SQLFluff linter & Airflow DAG syntax check locally (mirrors GitHub Actions CI)
sqlfluff lint models
python -m py_compile airflow/dags/*.py

# 9. Generate and serve interactive dbt Docs & lineage graph
dbt docs generate
dbt docs serve

# 10. Launch the interactive Streamlit BI dashboard (uses verified snapshot or live ANALYST_ROLE)
cd dashboard
pip install -r requirements.txt
streamlit run streamlit_app.py
```

---

## 💡 Key Business Insights Discovered

Querying the modeled `mart_fleet_unit_economics` and `mart_customer_rfm` tables across **126.3M orders (450 trucks, \$5.08B revenue, \$2.66B gross profit)** and **222,540 loyalty members (\$207.9M loyalty LTV)** surfaces concrete strategic findings:

- **Corporate EV trucks lead the fleet in unit economics**: Corporate EV trucks generate **+41.0% higher average daily revenue** (**\$44,890/day** vs. **\$31,833/day** for Corporate ICE) and deliver the highest gross margin across the entire fleet (**53.68%**).
- **Corporate trucks outperform Franchise on margin (+1.34 pp)**: Corporate trucks achieve a **53.55%** blended gross margin vs. **52.22%** for Franchise trucks, while EV trucks beat ICE on daily revenue across **both** ownership models.
- **\$51.0M in high-frequency loyalty LTV is immediately at risk**: `49,477` **`At Risk`** customers (22.2% of the loyalty base, 24.5% of loyalty LTV) historically ordered **25.6 times** at **\$40.25 AOV**—matching `Loyal` behavior—but have lapsed to **20.4 days** recency, making them the #1 target for automated win-back campaigns.
- **Champions generate +64.5% higher LTV per customer than Hibernating members**: `31,431` **`Champions`** (14.1% of members) average **\$1,207 LTV/customer**, **28.7 orders**, **\$42.22 AOV**, and **2.2-day recency**.

### Fleet Unit Economics (`mart_fleet_unit_economics` — 450 Trucks, 126.3M Orders)

| Powertrain | Ownership | Trucks | Total Orders | Revenue (USD) | Gross Profit (USD) | Blended Margin | Avg Daily Rev (USD) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **ICE** | Franchise | 253 | 72,064,869 | \$2,995.56M | \$1,563.25M | 52.19% | \$39,017.81 |
| **EV** | Franchise | 157 | 43,333,279 | \$1,655.32M | \$865.34M | 52.28% | \$39,926.54 |
| **ICE** | Corporate | 24 | 5,927,237 | \$233.43M | \$124.77M | 53.45% | \$31,832.89 |
| **EV** | Corporate | 16 | 4,992,358 | \$195.31M | \$104.84M | **53.68%** | **\$44,890.00** |
| **Total / Blended** | **All Fleet** | **450** | **126,317,743** | **\$5,079.61M** | **\$2,658.20M** | **52.33%** | — |

### Loyalty RFM Segmentation (`mart_customer_rfm` — 222,540 Members)

| Customer Segment | Customers | Share | Avg Recency | Avg Orders | Avg AOV (USD) | Total LTV (USD) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Loyal** | 52,616 | 23.64% | 5.2 days | 25.5 | \$39.19 | \$52.41M |
| **At Risk** | 49,477 | 22.23% | 20.4 days | 25.6 | \$40.25 | \$51.03M |
| **Hibernating** | 56,362 | 25.33% | 19.7 days | 18.2 | \$40.21 | \$41.35M |
| **Champions** | 31,431 | 14.12% | 2.2 days | 28.7 | \$42.22 | \$37.93M |
| **Potential Loyalist** | 32,654 | 14.67% | 2.3 days | 19.2 | \$40.26 | \$25.21M |
| **Total** | **222,540** | **100.00%** | — | — | — | **\$207.94M** |

---

## 📊 Sample Business Queries Enabled

Once deployed to `TASTY_DBT.PROD`, analysts connecting with read-only `ANALYST_ROLE` can immediately answer executive questions without touching raw tables:

```sql
-- 1. Gross Profit & Margin % by Culinary Brand Category (343M+ line items)
select
    brand_category,
    sum(quantity) as units_sold,
    round(sum(line_revenue), 2) as total_revenue_usd,
    round(sum(gross_profit), 2) as total_gross_profit_usd,
    round(100.0 * sum(gross_profit) / nullif(sum(line_revenue), 0), 2) as blended_margin_pct
from tasty_dbt.prod.fct_order_items
group by brand_category
order by total_gross_profit_usd desc;
```

```sql
-- 2. EV vs. ICE & Franchise vs. Corporate Unit Economics (mart_fleet_unit_economics)
select
    fleet_powertrain,
    ownership_model,
    count(distinct truck_id) as active_trucks,
    sum(order_count) as total_orders,
    round(sum(total_gross_profit), 2) as total_gross_profit_usd,
    round(avg(gross_margin_pct), 2) as avg_gross_margin_pct,
    round(avg(avg_daily_revenue), 2) as avg_daily_revenue_usd
from tasty_dbt.prod.mart_fleet_unit_economics
group by 1, 2
order by total_gross_profit_usd desc;
```

```sql
-- 3. Loyalty Retention & Churn-Risk Summary (mart_customer_rfm)
select
    customer_segment,
    count(*) as customers,
    round(avg(recency_days), 1) as avg_recency_days,
    round(avg(lifetime_orders), 1) as avg_orders,
    round(sum(lifetime_revenue), 2) as segment_ltv_usd
from tasty_dbt.prod.mart_customer_rfm
group by customer_segment
order by segment_ltv_usd desc;
```

---

## 🔭 Production Roadmap

Natural next upgrades to evolve this architecture even further:
- **Upstream External API Ingestion**: Add an upstream Airflow Python task ingesting historical/daily city weather (e.g., Open-Meteo API) into Snowflake `RAW.CITY_WEATHER` to analyze rainfall and temperature impact on food-truck revenue.
- **Snowflake Key-Pair Auth & Cloud Orchestration**: Migrate `DBT_USER` to RSA key-pair authentication and deploy Airflow via Docker / Astronomer Cosmos for per-model task granularity in the Airflow Graph View.
- **Public Dashboard Hosting**: Deploy `dashboard/streamlit_app.py` to Streamlit Community Cloud or Streamlit in Snowflake with read-only `ANALYST_ROLE` secrets for one-click recruiter access.

---

<div align="center">
  <sub>Built with ❄️ Snowflake, 🧱 dbt Core, and 🌬️ Apache Airflow • Crafted for production reliability and analytical clarity.</sub>
</div>
