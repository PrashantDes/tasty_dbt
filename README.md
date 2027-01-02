# Tasty Bytes Analytics Platform

This project builds an end-to-end analytics pipeline on Snowflake's 922M-row Tasty Bytes sample dataset with dbt Core, Apache Airflow, SQLFluff, GitHub Actions, and Streamlit. It transforms ~5.2 GB of raw POS and loyalty data into a tested Kimball star schema with incremental facts, SCD Type 2 customer history, enforced model contracts, and automated read-only `ANALYST_ROLE` grants.

**Live Dashboard:** [tastydbt-dashboard.streamlit.app](https://tastydbt-dashboard.streamlit.app/) *(runs on verified Snowflake outputs with zero login required)*

[![Live Dashboard](https://img.shields.io/badge/Live%20Dashboard-Streamlit%20App-187A33?style=flat-square&logo=streamlit&logoColor=white)](https://tastydbt-dashboard.streamlit.app/)
[![Snowflake](https://img.shields.io/badge/Snowflake-Warehouse-29B5E8?style=flat-square&logo=snowflake&logoColor=white)](https://www.snowflake.com/)
[![dbt Core](https://img.shields.io/badge/dbt%20Core-1.13-FF694B?style=flat-square&logo=dbt&logoColor=white)](https://docs.getdbt.com/)
[![Apache Airflow](https://img.shields.io/badge/Apache%20Airflow-2.10.5-017CEE?style=flat-square&logo=apacheairflow&logoColor=white)](airflow/dags/tasty_dbt_daily.py)
[![GitHub Actions CI](https://img.shields.io/badge/GitHub%20Actions-3--Stage%20CI-2088FF?style=flat-square&logo=githubactions&logoColor=white)](.github/workflows/dbt_ci.yml)

[Architecture](#architecture) · [Live Dashboard](#interactive-bi-dashboard) · [Benchmarks](#snowflake-benchmarks) · [Problems Solved](#engineering-problems-solved) · [Data Model](#data-model-and-lineage) · [Testing & CI](#testing-contracts-and-ci) · [Orchestration](#daily-orchestration-airflow) · [Findings](#business-findings) · [Quickstart](#quickstart)

---

## Architecture

![Tasty Bytes Architecture Diagram](docs/architecture.png)

Editable Excalidraw source: [`docs/architecture.excalidraw`](docs/architecture.excalidraw)

| Area | Summary |
| :--- | :--- |
| **Raw source volume** | 922.1M rows across 6 Snowflake tables (`ORDER_HEADER`: 248.2M, `ORDER_DETAIL`: 673.7M, `CUSTOMER_LOYALTY`: 222.5K, `LOCATION`: 13.1K, `TRUCK`: 450, `MENU`: 100) |
| **Modeled warehouse** | 469.5M fact rows (`fct_orders`: 126.3M, `fct_order_items`: 343.1M, `fct_daily_truck_sales`: 129.5K), 5 conformed dimensions, and 2 executive marts (`mart_customer_rfm`, `mart_fleet_unit_economics`) |
| **End-to-end build** | 74 / 74 `dbt build` nodes passing in 74.27s on `DBT_WH` (4 threads), down from 83.29s on the earlier 45-node version |
| **Incremental tuning** | `fct_order_items` dropped from 36.99s (343.1M rows) to 16.46s (4.79M rows): 2.25x faster and 98.6% fewer rows scanned |
| **Data quality** | 56 data tests (`+store_failures: true`), 5 dbt native unit tests, 3 enforced model contracts (`dim_customer`, `dim_location`, `fct_orders`), and `order_header` freshness SLA |
| **Orchestration & CI** | Daily 06:00 IST Airflow DAG (`dbt_deps` → `freshness` → `snapshot` → `build`) + 3-stage GitHub Actions CI + automated `ANALYST_ROLE` grants |

---

## Interactive BI Dashboard

Open the hosted app at **[tastydbt-dashboard.streamlit.app](https://tastydbt-dashboard.streamlit.app/)**.

The dashboard in [`dashboard/streamlit_app.py`](dashboard/streamlit_app.py) uses Streamlit, `streamlit-shadcn-ui`, and Apache ECharts across four views: **Overview**, **Fleet economics**, **Loyalty RFM**, and **Pipeline health**. It connects to `TASTY_DBT.PROD` through `st.connection("snowflake")` with read-only `ANALYST_ROLE` credentials (15-minute cache) and falls back to verified Snowflake query outputs when no local secrets file is present. Filters bind to URL query parameters, charts expose the underlying Snowflake SQL in inline popovers, and a side drawer documents each metric's grain and formula.

### Executive Overview

[![Tasty Bytes Streamlit Dashboard — Executive Overview](docs/dashboard_overview.png)](https://tastydbt-dashboard.streamlit.app/)

### Pipeline Health

[![Tasty Bytes Streamlit Dashboard — Pipeline Health](docs/dashboard_pipeline.png)](https://tastydbt-dashboard.streamlit.app/)

---

## Snowflake Benchmarks

All timings were measured on Snowflake (`DBT_WH`, 4 threads) before and after switching both large fact tables to incremental `MERGE` with 3-day lookbacks, semi-join pushdown on line items, and Snowflake `cluster_by` keys.

| Target | Before | After | Change |
| :--- | :--- | :--- | :--- |
| **`fct_order_items`** (`343.1M` total rows) | Full table rebuild (`343,091,348` rows): **36.99s** | 3-day incremental `MERGE` + clustering (`4,789,142` rows): **16.46s** | **55.5% faster (2.25x)**, 98.6% fewer rows |
| **`fct_orders`** (`126.3M` total rows) | Incremental merge without item pushdown: **14.52s** | Incremental merge + item semi-join pushdown + clustering + `dim_location`: **10.18s** | **29.9% faster** with richer schema |
| **Full `dbt build` DAG** | 45 nodes (13 models, 30 tests): **83.29s** | 74 nodes (16 materialized models, 56 tests): **74.27s** | **10.8% faster** with +64% more coverage |

---

## Engineering Problems Solved

| Problem | Solution | Result |
| :--- | :--- | :--- |
| **Full rebuilds on 248M order headers and 673M line items** | Scoped staging with `var('start_date')` (`2022-01-01`). Converted `fct_orders` (`cluster_by=['order_date', 'truck_key']`) and `fct_order_items` (`cluster_by=['order_date', 'brand_category']`) to incremental `MERGE` with 3-day sliding lookbacks, semi-join pushdown on `stg_order_items`, and `on_schema_change='sync_all_columns'`. | `fct_order_items` fell from 36.99s to 16.46s; `fct_orders` fell from 14.52s to 10.18s while handling late-arriving orders. |
| **Customer city changes distorting historical orders** | Added an SCD Type 2 snapshot ([`customers_snapshot.sql`](snapshots/customers_snapshot.sql), `strategy='check'` on `city`, `country`, `favourite_brand`), joined static demographics from `stg_customers` into `dim_customer`, built `dim_location` from `stg_locations`, and joined `fct_orders` via a point-in-time range (`order_ts >= valid_from and order_ts < valid_to`). | Preserves `customer_city_at_order`, uses all six staging views, and ties every order to one of 13.1K POS locations. |
| **Bad upstream POS data reaching BI tables** | Added 56 dbt data tests including a singular reconciliation check ([`assert_order_total_matches_items.sql`](tests/assert_order_total_matches_items.sql), `±$0.01` tolerance), turned on `+store_failures: true` into `*_DBT_TEST__AUDIT`, and ran `dbt build` inside Airflow. | Verified with a deliberate negative test: breaking a staging accepted-values check stops `dbt_build` before any mart rebuilds and saves the bad rows to an audit table. |
| **Duplicate margin SQL and storage bloat from staging joins** | Materialized [`int_order_items_priced.sql`](models/intermediate/int_order_items_priced.sql) as `ephemeral` (inlined as a CTE) and moved gross margin math into [`macros/margin_pct.sql`](macros/margin_pct.sql) with a `nullif(revenue, 0)` guard. | Zero extra tables in Snowflake and consistent divide-by-zero-safe margin math across fact and fleet marts. |
| **Manual RBAC resets after mart rebuilds** | Added a mart-level `+post-hook` in [`dbt_project.yml`](dbt_project.yml) to execute `grant select on {{ this }} to role ANALYST_ROLE` on every run, with separate `DEV_<USER>` and `PROD` schemas. | BI tools and analysts keep read-only access to `TASTY_DBT.PROD` without write privileges or raw table access. |
| **Schema breaks and SQL drift on pull requests** | Built a 3-stage GitHub Actions workflow ([`dbt_ci.yml`](.github/workflows/dbt_ci.yml)): SQLFluff + Python syntax checks, offline `dbt parse`, and optional ephemeral `CI_PR_<N>` Snowflake runs testing contracts and unit tests before calling [`drop_pr_schema.sql`](macros/drop_pr_schema.sql). | Catches style errors, breaking column/type changes (`contract: {enforced: true}`), and SQL edge cases before merge. |
| **Airflow and dbt dependency clashes on Windows/WSL** | Installed Airflow 2.10.5 (`~/airflow_venv`, official constraints) and `dbt-snowflake` (`~/dbt_venv`) in separate virtual environments on WSL Ubuntu. Tasks call `~/dbt_venv/bin/dbt` directly, read the repo via `TASTY_DBT_PROJECT_DIR`, and pull secrets through `env_var()`. | Avoids Python dependency conflicts and local Docker overhead, and keeps credentials and machine-specific paths out of Git. |

### Bugs Hit and Fixed Along the Way

1. **Source freshness error (`invalid identifier 'ORDER_TS'`):** Putting `loaded_at_field: order_ts` at the source block level failed on static dimension tables (`menu`, `truck`, `location`, `order_detail`). I moved the freshness config onto `order_header` only (`warn_after: 24h`, `error_after: 48h`).
2. **Ambiguous join column (`002028`):** Joining `stg_menu` with the `truck_brand_category` seed failed in Snowflake on `TRUCK_BRAND_NAME`. I qualified every joined column with explicit table aliases (`m.truck_brand_name`).
3. **dbt config deprecation:** Placing `start_date` at the top level of `dbt_project.yml` raised `CustomTopLevelKeyDeprecation`. Moving it under `vars:` cleared the error.
4. **Airflow running at 11:30 IST instead of 06:00 IST:** Default cron schedules evaluate in UTC. Constructing `start_date` with `pendulum.datetime(2026, 1, 1, tz="Asia/Kolkata")` fixed the schedule to run at 06:00 IST.

---

## Data Model and Lineage

```mermaid
flowchart LR
    subgraph SRC["Snowflake Raw Sources"]
        S1["RAW_POS.order_header (248.2M)"]
        S2["RAW_POS.order_detail (673.7M)"]
        S3["RAW_POS.menu (100)"]
        S4["RAW_POS.truck (450)"]
        S5["RAW_POS.location (13.1K)"]
        S6["RAW_CUSTOMER.customer_loyalty (222.5K)"]
        SEED["Seed: truck_brand_category (15)"]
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
        INT["int_order_items_priced (Ephemeral)"]
        SNAP["customers_snapshot (SCD2)"]
    end

    subgraph MARTS["Marts (TASTY_DBT.PROD + ANALYST_ROLE)"]
        D1["dim_customer (222.5K)"]
        D2["dim_truck (450)"]
        D3["dim_menu (100)"]
        D4["dim_date (1,461)"]
        D5["dim_location (13.1K)"]
        F1["fct_orders (126.3M • Incr)"]
        F2["fct_order_items (343.1M • Incr)"]
        F3["fct_daily_truck_sales (129.5K)"]
        M1["mart_customer_rfm (222.5K)"]
        M2["mart_fleet_unit_economics (4.7K)"]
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

### Warehouse Asset Inventory

| Layer | Asset | Materialization | Verified Rows | Key Details |
| :--- | :--- | :--- | ---: | :--- |
| Staging | `stg_orders` | `view` | Scoped `>= 2022-01-01` | Filters `order_header` by `var('start_date')`, casts `location_id` to `NUMBER(38,0)`, derives `order_date` |
| Staging | `stg_order_items` | `view` | Scoped to `stg_orders` | Filters `order_detail` to scoped orders to prevent orphan line items |
| Staging | `stg_trucks` | `view` | 450 | Fleet attributes (`primary_city`, `franchise_flag`, `ev_flag`) |
| Staging | `stg_menu` | `view` | 100 | Menu catalog with `cost_of_goods_usd` and `sale_price_usd` |
| Staging | `stg_customers` | `view` | 222,540 | Standardizes `e_mail -> email` and static demographics (`gender`, `birthday_date`) |
| Staging | `stg_locations` | `view` | 13,093 | POS geographic hierarchy feeding `dim_location` |
| Seed | `truck_brand_category` | `seed` | 15 | Explicit `varchar` types in `dbt_project.yml`; maps 15 truck brands to 10 culinary categories |
| Snapshot | `customers_snapshot` | `snapshot` (SCD2) | 222,540 | Written to `TASTY_DBT.SNAPSHOTS`; tracks `city`, `country`, `favourite_brand` |
| Intermediate | `int_order_items_priced` | `ephemeral` | Inline CTE | Computes `cost_of_goods`, `gross_profit`, and `margin_pct()` |
| Mart (Dim) | `dim_customer` | `table` | 222,540 | SCD Type 2 versions + `stg_customers` demographics; enforced contract |
| Mart (Dim) | `dim_date` | `table` | 1,461 | 2022–2025 calendar spine via `dbt_utils.date_spine` with `is_weekend` |
| Mart (Dim) | `dim_truck` | `table` | 450 | MD5 `truck_key`, `ev_flag`, `franchise_flag` |
| Mart (Dim) | `dim_location` | `table` | 13,093 | Conformed POS location dimension; enforced contract |
| Mart (Dim) | `dim_menu` | `table` | 100 | Menu dimension enriched with `brand_category` seed |
| Mart (Fact) | `fct_orders` | `incremental` | **126,317,743** | `merge` on `order_id`, 3-day lookback, clustered, SCD2 + location join, `discount_pct`, enforced contract, `tags=['daily']` |
| Mart (Fact) | `fct_order_items` | `incremental` | **343,091,348** | `merge` on `order_detail_id`, 3-day lookback, clustered, COGS/profit/margin %, `tags=['daily']` |
| Mart (Fact) | `fct_daily_truck_sales` | `table` | **129,538** | Daily truck revenue and order counts by `primary_city` |
| Mart (Analytics) | `mart_customer_rfm` | `table` | **222,540** | Dataset-relative recency, `ntile(5)` RFM scoring, preferred channel, 6 segments |
| Mart (Analytics) | `mart_fleet_unit_economics` | `table` | **4,701** | Monthly EV vs. ICE and Franchise vs. Corporate truck P&L (`9.18s`) |

<details>
<summary>Kimball Star Schema ERD (column-level keys and relationships)</summary>

```mermaid
erDiagram
    DIM_DATE ||--o{ FCT_ORDERS : "order_date = date_day"
    DIM_TRUCK ||--o{ FCT_ORDERS : "truck_key"
    DIM_LOCATION ||--o{ FCT_ORDERS : "location_key"
    DIM_CUSTOMER ||--o{ FCT_ORDERS : "SCD2 point-in-time join"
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
        varchar customer_city_at_order
        number order_total
        number discount_pct
    }

    FCT_ORDER_ITEMS {
        number order_detail_id PK
        number order_id FK
        date order_date
        varchar truck_key FK
        varchar menu_item_key FK
        varchar brand_category
        number line_revenue
        number cost_of_goods
        number gross_profit
        number margin_pct
    }

    DIM_CUSTOMER {
        varchar customer_key PK
        number customer_id
        varchar full_name
        varchar city
        varchar country
        varchar favourite_brand
        timestamp valid_from
        timestamp valid_to
        boolean is_current
    }

    DIM_TRUCK {
        varchar truck_key PK
        number truck_id
        varchar primary_city
        number franchise_flag
        number ev_flag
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
        varchar truck_brand_name
        varchar brand_category
        number sale_price_usd
    }

    DIM_DATE {
        date date_day PK
        number year
        number month
        boolean is_weekend
    }

    MART_CUSTOMER_RFM {
        number customer_id PK
        date as_of_date
        number recency_days
        number lifetime_orders
        number lifetime_revenue
        varchar preferred_channel
        varchar customer_segment
    }

    MART_FLEET_UNIT_ECONOMICS {
        varchar truck_month_key PK
        date order_month
        varchar fleet_powertrain
        varchar ownership_model
        number active_operating_days
        number gross_order_revenue
        number total_gross_profit
        number gross_margin_pct
    }
```

</details>

---

## Testing, Contracts, and CI

Every `dbt build` runs 56 data quality assertions inline with model execution, alongside source freshness checks, enforced contracts, and unit tests.

| Check Type | Count | What It Covers |
| :--- | :-: | :--- |
| **Uniqueness (`unique`)** | 15 | Primary and surrogate keys across staging (`stg_orders`, `stg_order_items`, `stg_locations`, `stg_customers`), all 5 dimensions, both core facts, and both executive marts |
| **Completeness (`not_null`)** | 24 | All 15 unique keys plus required attributes (`valid_from`, `valid_to`, `order_date`, `truck_key`, `menu_item_key`, `customer_segment`, `fleet_powertrain`, `ownership_model`) |
| **Referential integrity (`relationships`)** | 11 | Foreign keys across staging (`stg_orders` → `stg_trucks` / `stg_locations`, `stg_order_items` → `stg_orders`), star schema (`fct_orders` → `dim_date` / `dim_truck` / `dim_location` / `dim_customer`, `fct_order_items` → `dim_menu` / `dim_location`), and analytics marts |
| **Domain & range checks** | 5 | `accepted_values` on `order_channel` (`Mobile`, `POS`, `Online`), `customer_segment`, `fleet_powertrain` (`EV`, `ICE`), `ownership_model` (`Franchise`, `Corporate`), and `dbt_utils.accepted_range` on line `quantity` (`1..50`) |
| **Financial reconciliation (singular)** | 1 | [`tests/assert_order_total_matches_items.sql`](tests/assert_order_total_matches_items.sql) verifies each order header total matches the sum of its line prices within `±$0.01` |
| **Source freshness SLA** | 1 | `order_header.order_ts` monitored via `dbt source freshness` (`warn_after: 24h`, `error_after: 48h`) |

### Model Contracts and Native Unit Tests

- **Enforced contracts (`contract: {enforced: true}`):** Configured on `dim_customer`, `dim_location`, and `fct_orders` in [`models/marts/_marts.yml`](models/marts/_marts.yml) with explicit Snowflake column types (`number(38, 0)`, `number(38, 4)`, `float`, `varchar`, `date`, `timestamp_ntz`, `boolean`). Unintended column renames, drops, or type changes fail the build immediately.
- **5 native dbt unit tests ([`models/marts/_unit_tests.yml`](models/marts/_unit_tests.yml)):**
  1. `test_fct_orders_scd2_point_in_time_and_zero_discount`: tests `valid_from <= order_ts < valid_to` boundary matching (zero fan-out), guest orders (`customer_id is null`), and divide-by-zero protection on `discount_pct`.
  2. `test_fct_orders_incremental_3day_lookback`: mocks `this` with `is_incremental: true` to confirm only orders inside the 3-day window are reprocessed.
  3. `test_fct_order_items_margin_and_zero_revenue`: tests line profitability, `brand_category` join, and null-safe `margin_pct()` when revenue is `0`.
  4. `test_mart_customer_rfm_no_orders_and_preferred_channel`: tests dataset-relative `as_of_date` recency, `preferred_channel` tie-breaking, and `No Orders` accounts.
  5. `test_mart_fleet_unit_economics_powertrain_and_margin`: tests `EV`/`ICE` and `Franchise`/`Corporate` flags, distinct locations served, `avg_daily_revenue`, and `margin_pct()` reuse.
- **Persisted failure audit + circuit breaker:** Global `+store_failures: true` writes failing test rows into `*_DBT_TEST__AUDIT`. To verify fail-fast behavior end to end, I temporarily removed `'POS'` from `stg_orders.order_channel` accepted values and triggered the Airflow DAG. `dbt_build` failed on the staging test and stopped before rebuilding downstream marts; restoring `'POS'` returned the DAG to green.

### 3-Stage GitHub Actions CI ([`.github/workflows/dbt_ci.yml`](.github/workflows/dbt_ci.yml))

1. **`lint`:** Runs `sqlfluff lint models` (Snowflake + Jinja rules in [`.sqlfluff`](.sqlfluff)) and `python -m py_compile` on Airflow DAG and dashboard code.
2. **`dbt-parse`:** Installs locked packages (`dbt_utils 1.4.2`) and runs offline `dbt parse` to verify DAG references, contracts, and unit test definitions on every PR.
3. **`snowflake-pr-ci`:** When enabled on a PR (`ENABLE_SNOWFLAKE_CI == 'true'`), creates an ephemeral `CI_PR_<N>` schema, runs `dbt test --select test_type:unit`, runs a zero-row contract dry build (`dbt build --empty --exclude test_type:data`), and drops the schema in an `if: always()` step via [`macros/drop_pr_schema.sql`](macros/drop_pr_schema.sql) (restricted to `CI_PR_*` names).

---

## Daily Orchestration (Airflow)

[`airflow/dags/tasty_dbt_daily.py`](airflow/dags/tasty_dbt_daily.py) schedules the pipeline daily at **06:00 IST** (`0 6 * * *`, `Asia/Kolkata`, `catchup=False`, `max_active_runs=1`):

```text
dbt_deps  ──▶  dbt_source_freshness  ──▶  dbt_snapshot  ──▶  dbt_build
```

- **Why this task order:** `dbt_source_freshness` checks `order_header` first (`STRICT_FRESHNESS=true` fails on stale feeds; `false` warns on static sample snapshots). `dbt_snapshot` runs before `dbt_build` so SCD Type 2 customer changes exist before `dim_customer` and `fct_orders` refresh. `dbt_build` then runs seeds, models, contracts, and all 56 data tests in topological order.
- **Retries, SLA, and alerting:** Configured with `retries=2`, 5-minute retry delay, 30-minute execution timeout, 20-minute SLA, and a stdlib `on_failure_callback` that posts task failure details to Slack or Discord when `AIRFLOW_ALERT_WEBHOOK_URL` is set.
- **Isolated local setup (WSL Ubuntu):** Airflow (`~/airflow_venv`) and dbt (`~/dbt_venv`) live in separate virtual environments, with `TASTY_DBT_PROJECT_DIR` and `env_var()` keeping paths and Snowflake credentials out of Git.

| Setting | Local Dev (`dev`) | Scheduled Target (`prod`) |
| :--- | :--- | :--- |
| **Snowflake schema** | `TASTY_DBT.DEV_<USER>` | `TASTY_DBT.PROD` + `TASTY_DBT.SNAPSHOTS` |
| **Service role & grants** | Developer role | `DBT_USER` / `DBT_ROLE` on `DBT_WH` (4 threads); `+post-hook` grants `SELECT` to `ANALYST_ROLE` |
| **Credentials** | Local `~/.dbt/profiles.yml` | `env_var('DBT_SNOWFLAKE_ACCOUNT')` and `env_var('DBT_SNOWFLAKE_PASSWORD')` |
| **Execution** | Manual `dbt build` & unit tests | Daily Airflow 2.10.5 DAG (06:00 IST) + 3-stage GitHub Actions CI |

Full WSL Ubuntu dual-venv installation commands are in [`docs/airflow_wsl_setup.md`](docs/airflow_wsl_setup.md).

---

## Business Findings

From `mart_fleet_unit_economics` (450 trucks, 126.3M orders, `$5.08B` revenue, `$2.66B` gross profit) and `mart_customer_rfm` (222,540 loyalty members, `$207.94M` LTV):

- Corporate EV trucks average `$44,890/day` (+41.0% over Corporate ICE at `$31,833/day`) and hold the highest blended gross margin in the fleet (**53.68%**).
- Corporate trucks average 53.55% blended gross margin compared to 52.22% for Franchise (+1.34 pp). EV trucks out-earn ICE on daily revenue under both ownership models.
- `$51.03M` in loyalty LTV (24.5% of the total) sits in the `At Risk` segment: 49,477 members (22.2% of the base) averaged 25.6 orders at `$40.25` AOV, matching `Loyal` buyers, but have lapsed to 20.4 days since their last order.
- The 31,431 `Champions` average `$1,207` LTV per customer (+64.5% over `Hibernating`), with 28.7 orders, `$42.22` AOV, and 2.2-day recency.

### Fleet Unit Economics (`mart_fleet_unit_economics`)

| Powertrain | Ownership | Trucks | Total Orders | Revenue (USD) | Gross Profit (USD) | Blended Margin | Avg Daily Rev |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| ICE | Franchise | 253 | 72,064,869 | \$2,995.56M | \$1,563.25M | 52.19% | \$39,017.81 |
| EV | Franchise | 157 | 43,333,279 | \$1,655.32M | \$865.34M | 52.28% | \$39,926.54 |
| ICE | Corporate | 24 | 5,927,237 | \$233.43M | \$124.77M | 53.45% | \$31,832.89 |
| EV | Corporate | 16 | 4,992,358 | \$195.31M | \$104.84M | **53.68%** | **\$44,890.00** |
| **Total / Blended** | **All Fleet** | **450** | **126,317,743** | **\$5,079.61M** | **\$2,658.20M** | **52.33%** | — |

### Loyalty RFM Segmentation (`mart_customer_rfm`)

| Segment | Customers | Share | Avg Recency | Avg Orders | Avg AOV | Total LTV |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Loyal | 52,616 | 23.64% | 5.2 d | 25.5 | \$39.19 | \$52.41M |
| At Risk | 49,477 | 22.23% | 20.4 d | 25.6 | \$40.25 | \$51.03M |
| Hibernating | 56,362 | 25.33% | 19.7 d | 18.2 | \$40.21 | \$41.35M |
| Champions | 31,431 | 14.12% | 2.2 d | 28.7 | \$42.22 | \$37.93M |
| Potential Loyalist | 32,654 | 14.67% | 2.3 d | 19.2 | \$40.26 | \$25.21M |
| **Total** | **222,540** | **100.00%** | — | — | — | **\$207.94M** |

<details>
<summary>Sample Analyst SQL Queries (<code>ANALYST_ROLE</code>)</summary>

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
-- 2. EV vs. ICE & Franchise vs. Corporate Unit Economics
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
-- 3. Loyalty Retention & Churn-Risk Summary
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

</details>

---

## Repository Structure

```text
tasty_dbt/
├── .github/workflows/dbt_ci.yml            # 3-stage CI: SQLFluff/syntax lint, offline dbt parse, ephemeral PR CI
├── airflow/dags/tasty_dbt_daily.py         # Daily 06:00 IST Airflow DAG (freshness, retries, SLA, webhooks)
├── dashboard/
│   ├── .streamlit/
│   │   ├── config.toml                     # Light/dark Geist theme
│   │   └── secrets.toml.example            # Read-only ANALYST_ROLE Snowflake template
│   ├── charts.py                           # Apache ECharts builders
│   ├── data.py                             # st.connection("snowflake") cached queries + snapshot fallback
│   ├── requirements.txt                    # Dashboard dependencies
│   └── streamlit_app.py                    # 4-view Streamlit app (hosted at tastydbt-dashboard.streamlit.app)
├── docs/
│   ├── airflow_wsl_setup.md                # WSL Ubuntu dual-venv Airflow setup runbook
│   ├── architecture.excalidraw             # Editable Excalidraw architecture source
│   ├── architecture.png                    # Architecture diagram
│   ├── dashboard_overview.png              # Executive Overview screenshot
│   └── dashboard_pipeline.png              # Pipeline Health screenshot
├── macros/
│   ├── drop_pr_schema.sql                  # Safe CI schema cleanup (CI_PR_* prefix guard)
│   └── margin_pct.sql                      # Null-safe gross margin % macro
├── models/
│   ├── staging/                            # 6 staging views + 13 staging tests
│   ├── intermediate/                       # int_order_items_priced (ephemeral CTE)
│   ├── marts/                              # 5 dims, 3 facts, 2 analytics marts, 3 contracts, 5 unit tests, 42 tests
│   ├── docs.md                             # Reusable dbt doc blocks
│   └── sources.yml                         # Snowflake raw sources & order_header freshness SLA
├── seeds/truck_brand_category.csv          # 15 truck brands -> 10 culinary categories
├── snapshots/customers_snapshot.sql        # SCD Type 2 customer loyalty snapshot
├── tests/assert_order_total_matches_items.sql
├── .sqlfluff / .sqlfluffignore             # Snowflake + Jinja SQLFluff config
├── dbt_project.yml                         # Materializations, vars, seed types, post-hooks, store_failures
└── packages.yml / package-lock.yml         # Pinned dbt_utils 1.4.2
```

---

## Quickstart

### Run the dbt Pipeline

Requires Python 3.11+, `dbt-snowflake`, `sqlfluff`, and Snowflake access to `TASTY_BYTES_SAMPLE_DATA` and `TASTY_DBT`.

```bash
git clone https://github.com/PrashantDes/tasty_dbt.git
cd tasty_dbt

dbt deps                                # Install locked dbt_utils 1.4.2
dbt debug                               # Verify Snowflake profile
dbt source freshness                    # Check order_header freshness SLA
dbt test --select test_type:unit        # Run 5 fast native unit tests
dbt snapshot && dbt build               # Capture SCD2 history, build models, enforce contracts & 56 tests

# Optional: rebuild only daily-tagged core fact models
dbt build --select tag:daily

# Local checks matching GitHub Actions CI
sqlfluff lint models
python -m py_compile airflow/dags/*.py dashboard/*.py

# Browse interactive dbt lineage & docs
dbt docs generate && dbt docs serve
```

### Run the Streamlit Dashboard Locally

You can open the hosted version directly at **[tastydbt-dashboard.streamlit.app](https://tastydbt-dashboard.streamlit.app/)**, or run it locally in Verified Snapshot mode without Snowflake credentials. To query Snowflake live, copy `dashboard/.streamlit/secrets.toml.example` to `dashboard/.streamlit/secrets.toml` and fill in read-only `ANALYST_ROLE` credentials.

```bash
cd dashboard
pip install -r requirements.txt
streamlit run streamlit_app.py
```

---

## What I'd Build Next

- **External weather ingestion:** Add an upstream Airflow Python task loading daily city weather from the Open-Meteo API into Snowflake (`RAW.CITY_WEATHER`) to measure how rain and temperature shift truck demand.
- **Key-pair auth and containerized Airflow:** Switch `DBT_USER` to RSA key-pair authentication and run Airflow via Docker + Astronomer Cosmos for per-model task visibility in the Airflow Graph View.
