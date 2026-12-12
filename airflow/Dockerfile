FROM apache/airflow:2.10.5-python3.11
RUN mkdir -p /opt/airflow/state
COPY --chown=airflow:root app/db.py /opt/airflow/app/db.py
COPY --chown=airflow:root dags /opt/airflow/dags
COPY --chown=airflow:root airflow/start.sh /opt/airflow/start.sh
ENV PYTHONPATH=/opt/airflow
ENTRYPOINT ["bash", "/opt/airflow/start.sh"]
