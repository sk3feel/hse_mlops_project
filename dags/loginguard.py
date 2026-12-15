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


@dag(schedule=None, start_date=datetime(2026, 1, 1), catchup=False, max_active_runs=1)
def training():
    @task
    def train():
        from pathlib import Path
        import joblib
        import pandas as pd
        from scripts.train import fit

        frame = pd.read_csv('/opt/airflow/data/training.csv').sort_values('id')
        bundle = fit(frame)
        version = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
        temp = Path('/published/new.joblib')
        joblib.dump((version, bundle), temp, compress=3)
        temp.replace('/published/model.joblib')
        return version

    train()


training()
