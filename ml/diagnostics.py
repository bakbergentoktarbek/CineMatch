"""Train-only conditioning checks and prediction/shift diagnostics."""
import importlib.util
import sys
import joblib
import numpy as np
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from .config import ROOT
from .evaluate import raw_diagnostics, rating_metrics

def feature_diagnostics(X, names, scaler):
    variance = np.var(X.astype(np.float64), axis=0)
    active = variance > 1e-12
    Z = StandardScaler().fit_transform(X[:, active].astype(np.float64))
    with threadpool_limits(limits=4):
        singular = np.linalg.svd(Z, compute_uv=False)
        correlation = np.corrcoef(Z, rowvar=False)
    active_names = np.array(names)[active]
    pairs = [(int(i), int(j)) for i, j in zip(*np.where(np.triu(np.abs(correlation) > .98, 1)))]
    rank = int((singular > singular[0] * max(Z.shape) * np.finfo(float).eps).sum())
    return {'features': [{'name': name, 'variance': float(variance[i]),
             'nonzero_fraction': float(np.mean(X[:, i] != 0)), 'training_min': float(X[:, i].min()),
             'training_max': float(X[:, i].max()), 'retained': bool(scaler.support_[i]),
             'standard_std': float(np.sqrt(variance[i])), 'stable_scale': float(scaler.scale_[i])}
             for i, name in enumerate(names)],
            'zero_variance_features': [names[i] for i in np.flatnonzero(variance <= 1e-12)],
            'very_small_variance_features': [names[i] for i in np.flatnonzero((variance > 0) & (variance < 1e-4))],
            'standardized_rank': rank, 'active_columns': int(active.sum()),
            'condition_number': float(singular[0] / max(singular[-1], 1e-300)),
            'high_correlation_pairs': [{'a': active_names[i], 'b': active_names[j], 'correlation': float(correlation[i, j])} for i, j in pairs],
            'interpretation': 'Scale floor alone does not regularize OLS, which is invariant to invertible rescaling. Ridge penalizes coefficients.'}

def shift_diagnostics(X, training, scaler, names):
    low, high = training.min(axis=0), training.max(axis=0)
    outside = (X < low - 1e-6) | (X > high + 1e-6)
    z = np.abs(scaler.transform(X))
    maxima = z.max(axis=0)
    indices = np.argsort(maxima)[-10:][::-1]
    retained = np.array(names)[scaler.support_]
    return {'rows_outside_training_feature_ranges_fraction': float(outside.any(axis=1).mean()),
            'max_abs_standardized_value': float(maxima.max()),
            'largest_standardized_features': [{'name': retained[i], 'max_abs_z': float(maxima[i])} for i in indices],
            'note': 'Marginal support diagnostic; novel combinations can exist even inside all marginal ranges.'}

def original_predictions(tables, splits):
    """Execute archived feature code with archived weights to preserve v1 semantics."""
    path = ROOT / 'baseline_v1' / 'ml' / 'feature_engineering.py'
    spec = importlib.util.spec_from_file_location('cinematch_legacy_features', path)
    legacy = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = legacy
    spec.loader.exec_module(legacy)
    train_builder = legacy.FeatureBuilder(tables['movies'], tables['tags'], splits['train'], splits['validation_start'])
    train_builder.stream(splits['train'], make_features=False)
    train_builder.advance_tags(splits['validation_start'])
    Xval = train_builder.frozen_features(splits['validation'])
    test_builder = joblib.load(ROOT / 'baseline_v1' / 'models' / 'features.joblib')
    test_builder.__class__ = legacy.FeatureBuilder
    Xtest = test_builder.frozen_features(splits['test'])
    result = {}
    for name in ['linear', 'mlp']:
        model = joblib.load(ROOT / 'baseline_v1' / 'models' / f'{name}.joblib')
        result[name] = {}
        for label, X, rows in [('validation', Xval, splits['validation']), ('test', Xtest, splits['test'])]:
            raw = model.predict(X)
            result[name][label] = {'raw': raw_diagnostics(raw), 'raw_metrics': rating_metrics(rows.rating, raw)}
    return result
