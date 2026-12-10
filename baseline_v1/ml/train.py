"""Run with python -m ml.train. CPU only; bounded validation experiments."""
import os
# Set before numerical imports; avoid CPU oversubscription on Windows laptops.
for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
    os.environ.setdefault(variable, '4')
import platform
import time
import warnings
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import sklearn
import xgboost
from sklearn.linear_model import LinearRegression
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from xgboost import XGBRegressor
from .config import MODELS, PROCESSED, REPORTS, SEED, setup, save_json, save_plot
from .preprocessing import load_data, split_data
from .feature_engineering import FeatureBuilder
from .evaluate import PopularityBaseline, predict, rating_metrics, ranking_metrics
from .eda import run as eda
from .pca_analysis import run as pca

def log(message):
    print(message, flush=True)

def charts(models, results, X, y, names):
    for metric in ['MAE', 'RMSE']:
        plt.figure(figsize=(7, 4))
        plt.bar(results.keys(), [r['test'][metric] for r in results.values()])
        plt.ylabel(metric); save_plot(metric.lower() + '_comparison')
    labels = list(results)
    plt.figure(figsize=(9, 4))
    for i, metric in enumerate(['Precision@10', 'Recall@10', 'NDCG@10']):
        plt.bar(np.arange(len(labels)) + (i - 1) * .25, [r['test'][metric] for r in results.values()], .25, label=metric)
    plt.xticks(np.arange(len(labels)), labels); plt.legend(); save_plot('ranking_comparison')
    plt.figure(figsize=(7, 4))
    plt.plot(models['mlp'][-1].loss_curve_); plt.xlabel('Epoch'); plt.ylabel('Training loss'); save_plot('mlp_loss')
    importance = models['xgboost'].feature_importances_
    idx = np.argsort(importance)[-20:]
    plt.figure(figsize=(9, 7)); plt.barh(np.array(names)[idx], importance[idx]); save_plot('xgboost_importance')
    fig, axes = plt.subplots(2, 2, figsize=(10, 9))
    for ax, (name, model) in zip(axes.flat, models.items()):
        pred = predict(model, X)
        ax.hexbin(y, pred, gridsize=25, mincnt=1, cmap='viridis')
        ax.plot([.5, 5], [.5, 5], 'r--'); ax.set(title=name, xlabel='Actual', ylabel='Predicted')
    save_plot('actual_vs_predicted')

def main():
    setup()
    tables = load_data()
    eda(tables)
    splits = split_data(tables['ratings'])
    train, val, test = [splits[k] for k in ['train', 'validation', 'test']]
    save_json(REPORTS / 'split.json', {k: v for k, v in splits.items() if not isinstance(v, pd.DataFrame)} |
              {'rows': {k: len(v) for k, v in splits.items() if isinstance(v, pd.DataFrame)}})
    for name in ['train', 'validation', 'test', 'cold']:
        splits[name].to_csv(PROCESSED / f'{name}.csv', index=False)
    log(f'Splits: train={len(train)}, validation={len(val)}, test={len(test)}, cold users={len(splits["cold_users"])}')
    builder = FeatureBuilder(tables['movies'], tables['tags'], train, splits['validation_start'])
    log('Building strictly historical training features...')
    Xtrain = builder.stream(train)
    ytrain = train.rating.to_numpy()
    builder.advance_tags(splits['validation_start'])
    Xval = builder.frozen_features(val)
    yval = val.rating.to_numpy()
    # Save the train-only snapshot for PCA, not the later test snapshot.
    pca(builder, set(train.movieId))
    log(f'Features: {Xtrain.shape}; train-only PCA saved')
    experiments = []
    models, timings = {}, {}

    def fit_candidate(name, model, params):
        start = time.perf_counter()
        with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=4):
            warnings.simplefilter('always')
            model.fit(Xtrain, ytrain)
        elapsed = time.perf_counter() - start
        score = rating_metrics(yval, predict(model, Xval))
        record = {'model': name, 'params': params, 'validation': score, 'fit_seconds': elapsed,
                  'warnings': sorted(set(str(w.message) for w in caught))}
        experiments.append(record)
        log(f'{name} {params}: validation RMSE={score["RMSE"]:.4f}, {elapsed:.1f}s')
        return model, record

    for name, model in [('popularity', PopularityBaseline()),
                        ('linear', make_pipeline(StandardScaler(), LinearRegression()))]:
        models[name], timings[name] = fit_candidate(name, model, {})
    # Early stopping uses an internal TRAIN subset only. External chronological validation selects candidates.
    best = float('inf')
    for alpha, rate in [(.01, .001), (.1, .0005)]:
        model = make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(128, 64, 32),
            activation='relu', solver='adam', alpha=alpha, learning_rate_init=rate,
            batch_size=512, max_iter=100, early_stopping=True, validation_fraction=.12,
            n_iter_no_change=8, random_state=SEED))
        fitted, record = fit_candidate('mlp', model, {'alpha': alpha, 'learning_rate_init': rate})
        if record['validation']['RMSE'] < best:
            models['mlp'], timings['mlp'], best = fitted, record, record['validation']['RMSE']
    # One-factor-at-a-time sensitivity around a reference config; six bounded CPU fits.
    base = dict(n_estimators=250, max_depth=4, learning_rate=.05, subsample=.8, reg_lambda=5.)
    variations = [{}, {'n_estimators': 450}, {'max_depth': 6}, {'learning_rate': .1},
                  {'subsample': 1.}, {'reg_lambda': 1.}]
    best = float('inf')
    for change in variations:
        params = base | change
        fitted, record = fit_candidate('xgboost', XGBRegressor(**params, objective='reg:squarederror',
            tree_method='hist', device='cpu', n_jobs=4, random_state=SEED), params)
        if record['validation']['RMSE'] < best:
            models['xgboost'], timings['xgboost'], best = fitted, record, record['validation']['RMSE']
    save_json(REPORTS / 'experiments.json', experiments)
    # Freeze background state at test start. No test label is ever committed.
    builder.stream(val, make_features=False)
    builder.advance_tags(splits['test_start'])
    Xtest = builder.frozen_features(test)
    ytest = test.rating.to_numpy()
    results = {}
    for name, model in models.items():
        path = MODELS / f'{name}.joblib'
        joblib.dump(model, path, compress=3)
        start = time.perf_counter()
        with threadpool_limits(limits=4):
            predictions = predict(model, Xtest)
        elapsed = time.perf_counter() - start
        results[name] = {'validation': timings[name]['validation'],
            'test': rating_metrics(ytest, predictions) | ranking_metrics(test, predictions),
            'fit_seconds': timings[name]['fit_seconds'], 'predict_seconds': elapsed,
            'prediction_rows': len(test), 'model_bytes': path.stat().st_size,
            'selected_params': timings[name]['params']}
    # Genuine unseen IDs: background excludes all their ratings, tags and labels.
    cold = splits['cold']
    cold_test = cold[cold.timestamp >= splits['test_start']]
    for n in [5, 10]:
        profiles = {}
        for uid, rows in cold[cold.timestamp < splits['test_start']].groupby('userId'):
            history = list(rows.sort_values(['timestamp', 'movieId']).head(n)[['movieId', 'rating']].itertuples(index=False, name=None))
            profiles[int(uid)] = builder.profile_from_history(history)
        Xcold = builder.frozen_features(cold_test, profiles)
        for name, model in models.items():
            predictions = predict(model, Xcold)
            results[name][f'cold_{n}'] = rating_metrics(cold_test.rating, predictions) | ranking_metrics(cold_test, predictions)
    prep_path = MODELS / 'features.joblib'
    joblib.dump(builder, prep_path, compress=3)
    save_json(REPORTS / 'metrics.json', {'protocol': {
        'split': 'Global time 70/15/15; equal timestamps never cross boundaries; disjoint cold cohort',
        'validation': 'Frozen background at validation start; no validation labels in features',
        'test': 'Frozen background at test start; train+validation history; weights fit on train only',
        'ranking': 'Macro average over users with >=10 observed held-out candidates and >=1 rating >=4; '
                   'only observed candidates; no unlabelled negatives; movieId ascending breaks prediction ties',
        'ranking_limitation': 'Observed-candidate reranking, NOT full-catalog retrieval quality; exposure bias remains',
        'cold': 'Disjoint users; first 5 or 10 pre-test ratings only; targets after test start; no target updates',
        'clipping': [.5, 5.], 'seed': SEED,
    }, 'environment': {'python': platform.python_version(), 'numpy': np.__version__,
        'pandas': pd.__version__, 'sklearn': sklearn.__version__, 'xgboost': xgboost.__version__},
        'feature_count': len(builder.names), 'preprocessing_bytes': prep_path.stat().st_size,
        'cold_rows': len(cold_test), 'models': results})
    charts(models, results, Xtest, ytest, builder.names)
    pd.DataFrame({name: item['test'] for name, item in results.items()}).T.to_csv(REPORTS / 'comparison.csv')
    log('Completed: models/, reports/metrics.json, reports/figures/')

if __name__ == '__main__':
    main()
