"""Capture original raw serving predictions before changing the feature code."""
import json
import importlib.util
import sys
from types import SimpleNamespace
import joblib
import numpy as np
from .config import ROOT, save_json

def main():
    root = ROOT / 'baseline_v1'
    spec = importlib.util.spec_from_file_location('cinematch_inspect_legacy', root/'ml'/'feature_engineering.py')
    legacy = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = legacy
    spec.loader.exec_module(legacy)
    archived_builder = joblib.load(root/'models'/'features.joblib')
    archived_builder.__class__ = legacy.FeatureBuilder
    rec = SimpleNamespace(builder=archived_builder, models={name:joblib.load(root/'models'/f'{name}.joblib') for name in ['linear','mlp']})
    demo = json.loads((root / 'reports' / 'demo.json').read_text(encoding='utf-8'))
    builder = rec.builder
    result = {'profiles': {}, 'smallest_scales': {}}
    for name in ['linear', 'mlp']:
        scaler = rec.models[name][0]
        result['smallest_scales'][name] = [
            {'feature': builder.names[i], 'std': float(scaler.scale_[i]), 'variance': float(scaler.var_[i])}
            for i in np.argsort(scaler.scale_)[:25]]
    for key in ['psychological_thrillers', 'action_films']:
        history = [(r['movieId'], r['rating']) for r in demo[key]['history']]
        seen = {m for m, _ in history}
        ids = builder.movies.movieId[(builder.movie_count >= 5) & ~builder.movies.movieId.isin(seen)]
        X = builder.features(ids, builder.profile_from_history(history))
        info = {}
        for name in ['linear', 'mlp']:
            model = rec.models[name]
            raw = model.predict(X)
            z = model[0].transform(X)
            extreme = np.argsort(np.max(np.abs(z), axis=0))[-10:][::-1]
            info[name] = {'raw_quantiles': np.quantile(raw, [0, .01, .5, .9, .99, 1]),
                'outside_fraction': float(np.mean((raw < .5) | (raw > 5))),
                'above_5_fraction': float(np.mean(raw > 5)),
                'top10_raw': np.sort(raw)[-10:][::-1],
                'max_abs_z': float(np.abs(z).max()),
                'extreme_scaled_features': [{'name': builder.names[i], 'max_abs_z': float(np.abs(z[:, i]).max())} for i in extreme]}
        result['profiles'][key] = info
    save_json(root / 'raw_serving_diagnostics.json', result)
    print(json.dumps(result, indent=2, default=lambda x: x.tolist()))

if __name__ == '__main__':
    main()
