"""Final review of generated artifacts, without retraining or changing metrics."""
import json
from pathlib import Path
import nbformat

root = Path(__file__).resolve().parents[1]
reports = root / 'reports'
read = lambda name: json.loads((reports / name).read_text(encoding='utf-8'))
metrics, demo, pca = [read(name) for name in ['metrics.json', 'demo.json', 'pca.json']]
best_rmse = min(metrics['models'], key=lambda name: metrics['models'][name]['test']['RMSE'])
best_ndcg = max(metrics['models'], key=lambda name: metrics['models'][name]['test']['NDCG@10'])
expected = ['rating_distribution', 'genre_popularity', 'mae_comparison', 'rmse_comparison',
            'ranking_comparison', 'mlp_loss', 'xgboost_importance', 'actual_vs_predicted',
            'pca_scatter', 'pca_variance', 'pca_cumulative', 'ratings_per_userId', 'ratings_per_movieId',
            'raw_prediction_distribution', 'personalization_ablation', 'before_after_rmse']
for name in expected:
    assert (reports / 'figures' / f'{name}.png').stat().st_size > 1000, name
for name in ['popularity', 'content', 'linear', 'ridge', 'mlp', 'xgboost', 'features', 'pca',
             'ridge_movie_only', 'mlp_movie_only', 'xgboost_movie_only']:
    assert (root / 'models' / f'{name}.joblib').is_file(), name
notebook = nbformat.read(root / 'notebooks' / 'cinematch_analysis.ipynb', as_version=4)
cells = [c for c in notebook.cells if c.cell_type == 'code']
assert all(c.execution_count is not None for c in cells)
assert not any(o.output_type == 'error' for c in cells for o in c.outputs)
assert demo['comparison']['popularity']['same_order']
assert all(not demo['comparison'][m]['same_order'] for m in ['linear', 'mlp', 'xgboost'])
summary = {'best_test_RMSE_model': best_rmse, 'best_test_NDCG_model': best_ndcg,
           'test_rows': metrics['models'][best_rmse]['prediction_rows'], 'cold_rows': metrics['cold_rows'],
           'figures_verified': len(expected), 'notebook_executed_cells': len(cells),
           'demo_comparison': demo['comparison'], 'pca_two_components_variance': pca['two_components'],
           'limitations': ['Observed-candidate ranking is not full-catalog retrieval evaluation',
                           'Previously inspected test is descriptive; no pristine holdout',
                           'Small matched cold cohort; see diagnostics.json',
                           'Unverified TLS for initial public dataset archive; ZIP CRC and SHA256 recorded']}
(reports / 'artifact_verification.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps(summary, indent=2))
