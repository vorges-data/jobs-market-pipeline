"""Daily ELT: extract career-page snapshots -> dbt build (seeds, models, tests) -> freshness -> shortlist.

Works on Airflow 2.x and 3.x. dbt tests act as a quality gate: if they fail, the DAG fails and
downstream tasks do not run, so a bad snapshot never reaches the marts silently.
"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

try:  # Airflow 3
    from airflow.sdk import dag, task
except ImportError:  # Airflow 2
    from airflow.decorators import dag, task

PROJECT = Path(os.environ.get("JOBS_PROJECT_DIR", Path(__file__).resolve().parent.parent))
DB = os.environ.get("JOBS_DB", str(PROJECT / "data" / "jobs.duckdb"))
ENV = {**os.environ, "JOBS_DB": DB}


def run(cmd: list[str], cwd: Path) -> str:
    result = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True, check=False)
    print(result.stdout[-4000:])
    if result.returncode != 0:
        print(result.stderr[-4000:])
        raise RuntimeError(f"{' '.join(cmd)} failed with exit code {result.returncode}")
    return result.stdout


@dag(
    dag_id="jobs_market_daily",
    schedule="0 6 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["elt", "dbt", "duckdb"],
    doc_md=__doc__,
)
def jobs_market_daily():
    @task
    def extract(ds: str | None = None) -> str:
        """Load today's snapshot. Re-running the same date replaces it (idempotent)."""
        run(["python", "ingestion/extract.py", "--db", DB, "--snapshot-date", ds or datetime.now().date().isoformat()], PROJECT)
        return DB

    @task
    def dbt_build(_db: str) -> None:
        run(["dbt", "deps"], PROJECT / "dbt")
        run(["dbt", "build"], PROJECT / "dbt")  # seeds + models + tests, fails on any test failure

    @task
    def source_freshness(_: None = None) -> None:
        run(["dbt", "source", "freshness"], PROJECT / "dbt")

    @task
    def log_shortlist(_: None = None) -> None:
        import duckdb

        with duckdb.connect(DB, read_only=True) as con:
            rows = con.sql("select company, title, country, fit_score, url from mart_shortlist limit 20").fetchall()
        print(f"{len(rows)} shortlist rows (top 20):")
        for r in rows:
            print(r)

    built = dbt_build(extract())
    source_freshness(built) >> log_shortlist()


jobs_market_daily()
