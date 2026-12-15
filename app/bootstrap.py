import json
import os
from datetime import datetime, timezone
from pathlib import Path

from confluent_kafka.admin import AdminClient, NewTopic
from psycopg2.extras import Json, execute_values

from app.db import SCHEMA, connection


def main():
    os.chown("/published", 50000, 0)
    data = Path(os.getenv('DATA_DIR', 'data'))
    with connection() as conn, conn.cursor() as cursor:
        cursor.execute(SCHEMA)
        cursor.execute('TRUNCATE examples')
        examples = json.loads((data / 'examples.json').read_text())
        rows = []
        for item in examples:
            rows.append(
                (
                    item['id'],
                    item['account'],
                    datetime.fromtimestamp(
                        item['scenario']['login']['time'] / 1000, tz=timezone.utc
                    ),
                    item['target'],
                    Json(item['scenario']),
                )
            )
        execute_values(
            cursor, 'INSERT INTO examples VALUES %s ON CONFLICT DO NOTHING', rows
        )
    client = AdminClient(
        {'bootstrap.servers': os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')}
    )
    if 'score_requests' not in client.list_topics(timeout=10).topics:
        topic = NewTopic('score_requests', num_partitions=1, replication_factor=1)
        for future in client.create_topics([topic]).values():
            future.result()
    print(f'загрузили {len(examples)} примеров')


if __name__ == '__main__':
    main()
