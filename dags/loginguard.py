from datetime import datetime

from airflow.decorators import dag, task

from app.db import refresh_metrics


@dag(
    schedule='* * * * *',
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=['loginguard'],
)
def metrics():
    task(refresh_metrics)()


metrics()
