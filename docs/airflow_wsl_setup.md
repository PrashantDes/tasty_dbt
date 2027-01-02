# Apache Airflow (WSL Ubuntu) & Environment Setup

This setup separates local dbt development from daily scheduled Airflow runs on WSL Ubuntu using two isolated Python virtual environments, avoiding Docker overhead locally.

## Dev vs. Prod Configuration

| Area | Local Development (`dev`) | Scheduled Target (`prod`) |
| :--- | :--- | :--- |
| **Snowflake schema** | `TASTY_DBT.DEV_<USER>` | `TASTY_DBT.PROD` + `TASTY_DBT.SNAPSHOTS` |
| **Role & warehouse** | Developer role | `DBT_USER` / `DBT_ROLE` on `DBT_WH` (4 threads); mart `+post-hook` grants `SELECT` to `ANALYST_ROLE` |
| **Secrets** | Local `~/.dbt/profiles.yml` (outside repo) | `env_var('DBT_SNOWFLAKE_ACCOUNT')` and `env_var('DBT_SNOWFLAKE_PASSWORD')` |
| **Validation** | Local `sqlfluff lint models` and `dbt test --select test_type:unit` | 3-stage GitHub Actions CI ([`.github/workflows/dbt_ci.yml`](../.github/workflows/dbt_ci.yml)) |
| **Execution** | Manual `dbt build` | Daily Airflow 2.10.5 DAG (`06:00 IST`) with retries, 20m SLA, and webhook alerts |
| **Failure audit** | Console output | Persisted rows in `*_DBT_TEST__AUDIT` + Airflow task logs |

## Dual-Venv Setup on WSL Ubuntu

Keeping Airflow (`~/airflow_venv`) and dbt (`~/dbt_venv`) in separate virtual environments avoids transitive dependency conflicts. The DAG calls dbt directly via `~/dbt_venv/bin/dbt` (configurable via `DBT_BIN`).

```bash
# 1. Install Python venv tools in WSL Ubuntu
sudo apt update && sudo apt install -y python3-venv python3-pip

# 2. Create isolated dbt environment
python3 -m venv ~/dbt_venv
~/dbt_venv/bin/pip install --upgrade pip
~/dbt_venv/bin/pip install dbt-snowflake

# 3. Export Snowflake credentials and project path (keep out of Git)
echo 'export DBT_SNOWFLAKE_ACCOUNT="<your_account_identifier>"' >> ~/.bashrc
echo 'export DBT_SNOWFLAKE_PASSWORD="<your_password>"' >> ~/.bashrc
echo 'export TASTY_DBT_PROJECT_DIR="<WSL_PROJECT_PATH>"' >> ~/.bashrc
source ~/.bashrc

# 4. Configure production profile at ~/.dbt/profiles.yml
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
cd "$TASTY_DBT_PROJECT_DIR"
~/dbt_venv/bin/dbt debug
~/dbt_venv/bin/dbt parse
~/dbt_venv/bin/dbt snapshot
~/dbt_venv/bin/dbt build

# 6. Install Apache Airflow 2.10.5 with official constraints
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

# 7. Copy DAG, verify syntax, and start Airflow UI (http://localhost:8080)
cp "$TASTY_DBT_PROJECT_DIR/airflow/dags/tasty_dbt_daily.py" ~/airflow/dags/
python ~/airflow/dags/tasty_dbt_daily.py
airflow standalone
```

## Optional Environment Variables

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `DBT_BIN` | `~/dbt_venv/bin/dbt` | Path to the dbt executable invoked by Airflow `BashOperator` tasks |
| `TASTY_DBT_PROJECT_DIR` | `/opt/tasty_dbt` | Path to the dbt project root inside WSL |
| `STRICT_FRESHNESS` | `false` | Set `true` to fail the DAG on stale `order_header` data; `false` logs freshness warnings on static sample snapshots |
| `AIRFLOW_ALERT_WEBHOOK_URL` | *(unset)* | Slack or Discord webhook URL for `on_failure_callback` alerts |
