FROM apache/airflow:2.10.5-python3.11
COPY requirements-ml.txt /tmp/requirements-ml.txt
RUN pip install --no-cache-dir "apache-airflow==2.10.5" -r /tmp/requirements-ml.txt \
    && mkdir -p /opt/airflow/state
COPY --chown=airflow:root app /opt/airflow/app
COPY --chown=airflow:root scripts /opt/airflow/scripts
COPY --chown=airflow:root data/training.csv /opt/airflow/data/training.csv
COPY --chown=airflow:root dags /opt/airflow/dags
COPY --chown=airflow:root airflow/start.sh /opt/airflow/start.sh
ENV PYTHONPATH=/opt/airflow
ENTRYPOINT ["bash", "/opt/airflow/start.sh"]
