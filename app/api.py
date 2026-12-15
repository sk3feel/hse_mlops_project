import json
import logging
import os
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from confluent_kafka import Producer
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from psycopg2.extras import Json

from app.db import connection, query, setup_logging
from app.features import Scenario


class PredictionRequest(BaseModel):
    scenario: Scenario
    example_id: str | None = None
    request_id: UUID | None = None


@asynccontextmanager
async def lifespan(app):
    setup_logging('api')
    app.state.producer = Producer(
        {'bootstrap.servers': os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')}
    )
    yield
    app.state.producer.flush(5)


app = FastAPI(
    title='LoginGuard',
    description='Поиск необычных входов по истории аккаунта.',
    lifespan=lifespan,
)


@app.get('/health')
def health():
    query('SELECT 1', fetch=True)
    return {'status': 'ok'}


@app.get('/examples')
def examples():
    return query('SELECT * FROM examples ORDER BY login_at', fetch=True)


@app.get('/predictions')
def predictions(limit: int = Query(200, ge=1, le=1000)):
    return query(
        '''SELECT id, status, source, score, verify, action, model_version, true_label,
                   latency_ms, error, created_at, finished_at, features
                   FROM predictions ORDER BY created_at DESC LIMIT %s''',
        (limit,),
        fetch=True,
    )


@app.get('/predictions/{request_id}')
def prediction(request_id: UUID):
    rows = query(
        'SELECT * FROM predictions WHERE id=%s', (str(request_id),), fetch=True
    )
    if not rows:
        raise HTTPException(404, 'запрос не найден')
    return rows[0]


@app.post('/predict', status_code=202)
def predict(body: PredictionRequest):
    request_id = str(body.request_id or uuid4())
    scenario = body.scenario.model_dump()
    true_label = None
    source = 'manual'
    if body.example_id:
        rows = query(
            'SELECT scenario, target FROM examples WHERE id=%s',
            (body.example_id,),
            fetch=True,
        )
        if rows and rows[0]['scenario'] == scenario:
            true_label, source = rows[0]['target'], 'historical'
    with connection() as conn, conn.cursor() as cursor:
        cursor.execute(
            '''INSERT INTO predictions (id,status,scenario,source,true_label)
                          VALUES (%s,'queued',%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id''',
            (request_id, Json(scenario), source, true_label),
        )
        inserted = cursor.fetchone()
        if not inserted:
            cursor.execute(
                'SELECT scenario, status FROM predictions WHERE id=%s', (request_id,)
            )
            existing = cursor.fetchone()
            if existing['scenario'] != scenario:
                raise HTTPException(
                    409, 'этот request_id уже использован для другого запроса'
                )
            return {'request_id': request_id, 'status': existing['status']}
    errors = []

    def delivered(error, message):
        if error:
            errors.append(error)

    try:
        producer = app.state.producer
        producer.produce(
            'score_requests',
            key=request_id,
            value=json.dumps({'request_id': request_id}),
            on_delivery=delivered,
        )
        pending = producer.flush(10)
    except BufferError:
        logging.exception('ошибка отправки %s', request_id)
        pending = True
    if pending or errors:
        query(
            "UPDATE predictions SET status='error', error='Kafka недоступна' WHERE id=%s AND status='queued'",
            (request_id,),
        )
        raise HTTPException(503, 'не удалось отправить запрос в Kafka')
    logging.info('приняли запрос %s, источник %s', request_id, source)
    return {'request_id': request_id, 'status': 'queued'}
