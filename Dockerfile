FROM grafana/grafana:11.6.1 AS dashboard
COPY grafana/provisioning /etc/grafana/provisioning
COPY grafana/dashboards /etc/grafana/dashboards

FROM python:3.11-slim AS app
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
COPY requirements.txt requirements-ml.txt ./
RUN pip install --timeout 20 --retries 3 --no-cache-dir -r requirements.txt
COPY app app
COPY data/examples.json data/examples.json
COPY models models
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]
