import csv
import json
import sys
from pathlib import Path

from app.features import FEATURES, calculate


def sort_events(folder):
    import duckdb

    db = duckdb.connect()
    db.execute("set threads=5")
    db.execute("set memory_limit='3500MB'")
    db.execute("set preserve_insertion_order=false")
    db.execute(
        """copy (
select "User ID"::bigint u, epoch_ms("Login Timestamp"::timestamp) t,"index"::int i,
Country, ASN, "IP Address", "Device Type",split_part("Browser Name and Version",' ',1) browser,
"Login Successful"::bool ok, "Is Attack IP"::bool attack, "Is Account Takeover"::bool ato,
hash("User ID"::bigint)%100 bucket
from read_csv($input,header=true,all_varchar=true)
where "Login Timestamp"<'2020-11-24'
and "User ID"::bigint not in (6998943612473066845, -4324475583306591935)
order by u,t,i) to $output""",
        dict(input=str(folder / 'rba-dataset.csv'), output=str(folder / 'sorted.csv')),
    )
    db.close()


def prepare(folder):
    examples = []
    user = None
    with open(folder / 'sorted.csv') as source, open(
        'data/training.csv', 'w'
    ) as train, open(folder / 'test.csv', 'w') as test:
        reader = csv.reader(source)
        next(reader)
        training = csv.writer(train)
        testing = csv.writer(test)
        training.writerow(['id', 'split'] + FEATURES)
        testing.writerow(['id', 'attack', 'taken', 'changed'] + FEATURES)
        for uid, t, i, c, n, ip, d, b, ok, attack, taken, bucket in reader:
            if user != uid:
                history = []
                failed = []
                user = uid
            t = int(t)
            if ok != 'true':
                failed.append(t)
                continue
            login = dict(time=t, country=c, network=n, ip=ip, device=d, browser=b)
            if history and (bucket == '0' or t >= 1598918400000):
                failed = [x for x in failed if t - x <= 3600000]
                values = calculate(history, login, len(failed))
                if t < 1598918400000:
                    split = 'train'
                    if t >= 1596240000000:
                        split = 'validation'
                    training.writerow([i, split] + values)
                else:
                    changed = int(c != history[-1]['country'])
                    testing.writerow(
                        [i, int(attack == 'true'), int(taken == 'true'), changed]
                        + values
                    )
                    if taken == 'true' or int(i) % 15000 == 0:
                        scenario = dict(
                            history=history, login=login, failures=len(failed)
                        )
                        examples.append(
                            dict(
                                id=i,
                                account=uid[-8:],
                                target=int(taken == 'true'),
                                scenario=scenario,
                            )
                        )
            history = (history + [login])[-10:]
    Path('data/examples.json').write_text(json.dumps(examples))


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    sort_events(folder)
    prepare(folder)
