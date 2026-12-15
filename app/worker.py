from pathlib import Path
import joblib
import json
import logging
import os
import signal
import time

from confluent_kafka import Consumer
from psycopg2.extras import Json

from app.db import connection, setup_logging
from app.features import Scenario
from app.model import predict


def process(request_id, bundle, version):
    with connection() as conn, conn.cursor() as cursor:
        cursor.execute(
            'SELECT status, scenario FROM predictions WHERE id=%s FOR UPDATE',
            (request_id,),
        )
        row = cursor.fetchone()
        if row['status'] == 'done':
            return
        started = time.perf_counter()
        try:
            result = predict(bundle, Scenario.model_validate(row['scenario']))
            elapsed = (time.perf_counter() - started) * 1000
            cursor.execute(
                '''UPDATE predictions SET status='done', score=%s, verify=%s,
                              action=%s,model_version=%s,threshold=%s, features=%s, latency_ms=%s,
                              finished_at=now(), error=NULL WHERE id=%s''',
                (
                    result['score'],
                    result['verify'],
                    result['action'],
                    version,
                    result['threshold'],
                    Json(result['features']),
                    elapsed,
                    request_id,
                ),
            )
            logging.info(
                'обработали %s, score=%.3f, verify=%s',
                request_id,
                result['score'],
                result['verify'],
            )
        except Exception as exc:
            logging.exception('ошибка обработки %s', request_id)
            cursor.execute(
                "UPDATE predictions SET status='error', error=%s, finished_at=now() WHERE id=%s",
                (str(exc), request_id),
            )


def main():
    setup_logging('worker')
    consumer = Consumer(
        {
            'bootstrap.servers': os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092'),
            'group.id': 'loginguard-worker',
            'auto.offset.reset': 'earliest',
            'enable.auto.commit': False,
            'session.timeout.ms': 10000,
        }
    )
    consumer.subscribe(['score_requests'])
    bundle = joblib.load('models/isolation.joblib')

    version = 'initial'
    path = Path('/published/model.joblib')
    modified = None

    def stop(signum, frame):
        raise SystemExit

    signal.signal(signal.SIGTERM, stop)
    try:
        while True:
            message = consumer.poll(1)
            if message is None:
                continue
            if message.error():
                logging.error('Kafka: %s', message.error())
                continue
            if path.exists() and path.stat().st_mtime_ns != modified:
                modified = path.stat().st_mtime_ns
                version, bundle = joblib.load(path)
                logging.info('загрузили модель %s', version)
            process(json.loads(message.value())['request_id'], bundle, version)
            consumer.commit(message=message, asynchronous=False)
    finally:
        consumer.close()


if __name__ == '__main__':
    main()
