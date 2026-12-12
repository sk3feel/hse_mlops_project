import numpy as np

from app.features import make_features


THRESHOLD = 0.95


def scores(bundle, rows):
    model, reference = bundle
    values = -model.score_samples(rows)
    return np.searchsorted(reference, values, side='left') / len(reference)


def predict(bundle, scenario):
    features = make_features(scenario)
    score = float(scores(bundle, [list(features.values())])[0])
    features['changed_country'] = scenario.login.country != scenario.history[-1].country
    return dict(
        score=score,
        verify=score >= THRESHOLD and features['changed_country'],
        threshold=THRESHOLD,
        features=features,
    )
