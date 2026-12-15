import logging
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor


def setup_logging(name):
    folder = Path(os.getenv('LOG_DIR', 'runtime/logs'))
    folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s %(levelname)s %(message)s',
        handlers=[logging.StreamHandler(), logging.FileHandler(folder / f'{name}.log')],
    )


@contextmanager
def connection():
    conn = psycopg2.connect(
        os.getenv('DATABASE_URL', 'postgresql://game:game@localhost:5432/loginguard'),
        cursor_factory=RealDictCursor,
    )
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def query(sql, params=(), fetch=False):
    with connection() as conn, conn.cursor() as cursor:
        cursor.execute(sql, params)
        if fetch:
            return [dict(row) for row in cursor.fetchall()]


def refresh_metrics():
    with connection() as conn, conn.cursor() as cursor:
        cursor.execute('TRUNCATE daily_summary')
        cursor.execute(
            '''
            INSERT INTO daily_summary
            SELECT (created_at AT TIME ZONE 'UTC')::date,
                   count(*), avg(score), count(*) FILTER (WHERE verify), avg(latency_ms),
                   count(true_label), avg(true_label::float),
                   count(*) FILTER (WHERE verify AND true_label = 1)::float
                     / NULLIF(count(*) FILTER (WHERE verify AND true_label IS NOT NULL), 0)
            FROM predictions WHERE status = 'done'
            GROUP BY 1
        '''
        )


SCHEMA = '''
CREATE TABLE IF NOT EXISTS examples (
    id text PRIMARY KEY, account text NOT NULL, login_at timestamptz NOT NULL,
    target smallint NOT NULL, scenario jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS predictions (
    id uuid PRIMARY KEY, status text NOT NULL,
    scenario jsonb NOT NULL, source text NOT NULL, true_label smallint, features jsonb,
    score double precision, verify boolean,
    threshold double precision, latency_ms double precision, error text,
    created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz
);
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS action text;
ALTER TABLE predictions ADD COLUMN IF NOT EXISTS model_version text;
CREATE TABLE IF NOT EXISTS daily_summary (
    day date, predictions bigint, avg_score double precision,
    checks bigint, avg_latency_ms double precision, labeled bigint,
    takeover_share double precision, precision double precision,
    PRIMARY KEY (day)
);
'''
