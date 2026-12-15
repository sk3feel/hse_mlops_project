import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score

from app.features import FEATURES
from app.model import BLOCK, THRESHOLD, scores


def fit(frame):
    train = frame[frame.split == 'train'][FEATURES].to_numpy()
    validation = frame[frame.split == 'validation'][FEATURES].to_numpy()
    model = IsolationForest(n_estimators=80, random_state=42)
    model.fit(train)
    reference = np.sort(-model.score_samples(validation))
    return model, reference


def evaluate(bundle, path):
    test = pd.read_csv(path)
    score = scores(bundle, test[FEATURES].to_numpy())
    y = test.taken
    changed = test.changed == 1
    report = dict(rows=len(y), positives=int(y.sum()), roc_auc=roc_auc_score(y, score))
    for name, flag in [
        ('changed', changed),
        ('new_country', test.country == 1),
        ('block', changed & (score >= BLOCK)),
        ('service', changed & (score >= THRESHOLD)),
    ]:
        report[name] = dict(checks=int(flag.sum()), hits=int(y[flag].sum()))
    Path('data/model_report.json').write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == '__main__':
    frame = pd.read_csv('data/training.csv').sort_values('id')
    bundle = fit(frame)
    joblib.dump(bundle, 'models/isolation.joblib', compress=3)
    if len(sys.argv) > 1:
        evaluate(bundle, sys.argv[1])
