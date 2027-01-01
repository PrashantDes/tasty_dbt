"""Daily production dbt orchestration DAG for Tasty Bytes Analytics Platform.

Runs at 06:00 IST (Asia/Kolkata) in strict topological order:
    dbt_deps -> dbt_source_freshness -> dbt_snapshot -> dbt_build

Production safeguards:
- `dbt_source_freshness`: checks source SLAs (24h warn / 48h error). Set
  `STRICT_FRESHNESS=true` in live streaming/CDC environments to fail fast on
  stale upstream loads; defaults to warn-only (`false`) for historical backfill
  or sample datasets.
- `dbt_snapshot`: captures SCD Type 2 customer changes BEFORE `dim_customer`
  and `fct_orders` materialize.
- `dbt_build`: executes seeds, models, enforced contracts, and all 56 data
  quality tests inline as a fail-fast circuit breaker.
- `notify_on_failure`: posts structured failure alerts to Slack or Discord when
  `AIRFLOW_ALERT_WEBHOOK_URL` is configured (stdlib-only, zero extra deps).
"""

from datetime import timedelta
import json
import logging
import os
import urllib.request
import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator

logger = logging.getLogger(__name__)

DBT_BIN = os.environ.get("DBT_BIN", os.path.expanduser("~/dbt_venv/bin/dbt"))
PROJECT_DIR = os.environ.get("TASTY_DBT_PROJECT_DIR", "/opt/tasty_dbt")
STRICT_FRESHNESS = os.environ.get("STRICT_FRESHNESS", "false").lower() == "true"
ALERT_WEBHOOK_URL = os.environ.get("AIRFLOW_ALERT_WEBHOOK_URL", "").strip()


def notify_on_failure(context: dict) -> None:
    """Send a structured Slack/Discord webhook alert if any task fails."""
    if not ALERT_WEBHOOK_URL:
        logger.warning("AIRFLOW_ALERT_WEBHOOK_URL not set; skipping webhook alert.")
        return

    ti = context.get("task_instance")
    dag_id = ti.dag_id if ti else "tasty_dbt_daily"
    task_id = ti.task_id if ti else "unknown_task"
    run_id = context.get("run_id", "unknown_run")
    log_url = ti.log_url if ti else ""
    exception = str(context.get("exception", "Task failed"))[:300]

    message = (
        f":rotating_light: *Airflow Pipeline Failure*\n"
        f"- *DAG*: `{dag_id}`\n"
        f"- *Task*: `{task_id}`\n"
        f"- *Run ID*: `{run_id}`\n"
        f"- *Error*: `{exception}`\n"
        f"- *Logs*: {log_url}"
    )

    # Compatible with both Slack (`text`) and Discord (`content`) incoming webhooks
    payload = json.dumps({"text": message, "content": message}).encode("utf-8")
    req = urllib.request.Request(
        ALERT_WEBHOOK_URL,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "tasty-dbt-airflow"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            logger.info("Failure alert delivered (HTTP %s).", resp.status)
    except Exception as exc:  # pragma: no cover - best-effort alerting
        logger.error("Failed to deliver webhook alert: %s", exc)


default_args = {
    "owner": "analytics_engineering",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
    "sla": timedelta(minutes=20),
    "on_failure_callback": notify_on_failure,
}

freshness_cmd = (
    f'cd "{PROJECT_DIR}" && "{DBT_BIN}" source freshness'
    if STRICT_FRESHNESS
    else (
        f'cd "{PROJECT_DIR}" && "{DBT_BIN}" source freshness '
        '|| echo "WARN: Source freshness SLA exceeded (STRICT_FRESHNESS=false, continuing)"'
    )
)

with DAG(
    dag_id="tasty_dbt_daily",
    description=(
        "Daily production Snowflake pipeline: package sync, source freshness SLA check, "
        "SCD2 snapshot, incremental clustered marts, contracts, and 56-test quality gate"
    ),
    doc_md=__doc__,
    default_args=default_args,
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Kolkata"),
    schedule="0 6 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["dbt", "snowflake", "production"],
) as dag:
    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f'cd "{PROJECT_DIR}" && "{DBT_BIN}" deps',
    )

    dbt_source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=freshness_cmd,
    )

    dbt_snapshot = BashOperator(
        task_id="dbt_snapshot",
        bash_command=f'cd "{PROJECT_DIR}" && "{DBT_BIN}" snapshot',
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f'cd "{PROJECT_DIR}" && "{DBT_BIN}" build',
    )

    dbt_deps >> dbt_source_freshness >> dbt_snapshot >> dbt_build
