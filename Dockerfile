# Airflow + dbt-duckdb in one image, for local use (not production).
FROM apache/airflow:3.4.1
USER airflow
RUN pip install --no-cache-dir duckdb pyyaml dbt-core dbt-duckdb
