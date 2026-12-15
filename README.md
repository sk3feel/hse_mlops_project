# LoginGuard

## Бизнес-задача

LoginGuard выявляет подозрительные входы, чтобы реже запрашивать подтверждение у обычных пользователей. Isolation Forest оценивает, насколько новый вход отличается от последних 10 успешных входов в аккаунт.

При смене страны сервис рекомендует запросить код при оценке от 95 баллов. Если оценка достигает 99,9 балла, сервис предлагает временно заблокировать аккаунт до подтверждения личности.

## Запуск

Для запуска нужен Docker Compose. Данные и модель входят в репозиторий.

```bash
docker compose up --build -d
```

[Streamlit](http://localhost:8501) · [Swagger](http://localhost:8000/docs) · [Grafana](http://localhost:3000/d/loginguard) · [Airflow](http://localhost:8080)

Логин и пароль для Grafana и Airflow совпадают (`admin`). Контейнеры `init` и `demo` завершаются после обработки 167 примеров.

## Архитектура

```mermaid
flowchart LR
    Streamlit --- FastAPI
    FastAPI --- PostgreSQL
    FastAPI ---|ID запроса| Kafka --- Worker
    Worker --- PostgreSQL
    PostgreSQL --- Grafana
    PostgreSQL --- Airflow
    Airflow ---|Файл модели| Worker
```

FastAPI сохраняет запрос в PostgreSQL. Worker получает ID через Kafka, рассчитывает признаки и записывает результат в базу. Streamlit получает результат по ID через API.

В Airflow задача `metrics` каждую минуту обновляет дневную статистику для Grafana. Для переобучения модели в разделе `training` есть кнопка `Trigger DAG`. Worker загружает новую версию при следующем запросе без перезапуска.

## Результаты

На 2 190 076 повторных входах ROC-AUC составил 0,913. Сервис предложил дополнительную проверку для 1,05% входов. Среди них оказались 23 из 30 входов, отмеченных в данных как подозрительные. Правило новой страны дало тот же результат при меньшем числе проверок.

[Датасет](https://zenodo.org/records/6782156) · [Отчёт](data/model_report.json) · [One-pager](docs/onepager.pdf)
