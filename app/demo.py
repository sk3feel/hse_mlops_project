import os
import json
import time
from uuid import NAMESPACE_URL, uuid5

import requests

from app.db import refresh_metrics


def main():
    url = os.getenv('API_URL', 'http://localhost:8000')
    response = requests.get(f'{url}/examples', timeout=10)
    response.raise_for_status()
    ids = []
    for example in response.json():
        key = example['id'] + json.dumps(example['scenario'], sort_keys=True)
        response = requests.post(
            f'{url}/predict',
            json={
                'scenario': example['scenario'],
                'example_id': example['id'],
                'request_id': str(uuid5(NAMESPACE_URL, 'loginguard-v2:' + key)),
            },
            timeout=15,
        )
        response.raise_for_status()
        ids.append(response.json()['request_id'])
    for _ in range(60):
        states = [
            requests.get(f'{url}/predictions/{key}', timeout=5).json()['status']
            for key in ids
        ]
        if all(state == 'done' for state in states):
            refresh_metrics()
            print(f'обработали {len(ids)} исторических примеров')
            return
        if 'error' in states:
            raise RuntimeError('ошибка в демонстрационных запросах')
        time.sleep(1)
    raise TimeoutError('обработчик не успел завершить демо')


if __name__ == '__main__':
    main()
