import numpy as np

from app.features import make_features


THRESHOLD = 0.95
BLOCK = 0.999


def scores(bundle, rows):
    model, reference = bundle
    values = -model.score_samples(rows)
    return np.searchsorted(reference, values, side='left') / len(reference)


def predict(bundle, scenario):
    features = make_features(scenario)
    score = float(scores(bundle, [list(features.values())])[0])
    features['changed_country'] = scenario.login.country != scenario.history[-1].country
    action = 'allow'
    if features['changed_country'] and score >= BLOCK:
        action = 'block'
    elif features['changed_country'] and score >= THRESHOLD:
        action = 'code'
    return dict(
        action=action,
        score=score,
        verify=action != 'allow',
        threshold=THRESHOLD,
        features=features,
    )
