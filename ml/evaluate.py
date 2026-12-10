"""Identical clipped-rating and observed-candidate ranking protocol for all models."""
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

def predict(model, features):
    return np.clip(model.predict(features), .5, 5.)

def rating_metrics(y, predictions):
    mse = float(mean_squared_error(y, predictions))
    return {'MAE': float(mean_absolute_error(y, predictions)), 'MSE': mse,
            'RMSE': float(np.sqrt(mse)), 'R2': float(r2_score(y, predictions))}

def ranking_metrics(rows, predictions, k=10):
    data = rows[['userId', 'movieId', 'rating']].copy()
    data['prediction'] = predictions
    scores = []
    for _, group in data.groupby('userId'):
        # Require a meaningful candidate pool and at least one relevant label.
        relevant = int((group.rating >= 4).sum())
        if len(group) < k or relevant == 0:
            continue
        ranked = group.sort_values(['prediction', 'movieId'], ascending=[False, True]).head(k)
        gains = (ranked.rating.to_numpy() >= 4).astype(float)
        discounts = 1 / np.log2(np.arange(2, k + 2))
        dcg = float(gains @ discounts)
        ideal = float(discounts[:min(relevant, k)].sum())
        scores.append([gains.sum() / k, gains.sum() / relevant, dcg / ideal])
    means = np.mean(scores, axis=0) if scores else [0., 0., 0.]
    return dict(zip(['Precision@10', 'Recall@10', 'NDCG@10'], map(float, means)),
                ranking_users=len(scores))

class PopularityBaseline:
    """Bayesian historical item mean; 20 pseudo-ratings at the past global mean."""
    def fit(self, X, y):
        return self

    def predict(self, X):
        return X[:, 7]

def raw_diagnostics(raw):
    raw = np.asarray(raw)
    if not np.isfinite(raw).all():
        raise ValueError('Nonfinite model prediction')
    return {'count': len(raw), 'quantiles': np.quantile(raw, [0, .01, .1, .5, .9, .99, 1]).tolist(),
            'mean': float(raw.mean()), 'std': float(raw.std()),
            'below_0_5_fraction': float(np.mean(raw < .5)), 'above_5_fraction': float(np.mean(raw > 5)),
            'outside_fraction': float(np.mean((raw < .5) | (raw > 5))),
            'clipped_at_5_fraction': float(np.mean(raw >= 5))}

def list_diversity(movie_ids, builder):
    """Mean pairwise cosine distance of genre+tag content; zero vectors have similarity 0."""
    idx = [builder.lookup[int(m)] for m in movie_ids]
    if len(idx) < 2:
        return 0.
    content = np.column_stack([builder.genre[idx], builder.item_tags(idx)])
    content /= np.maximum(np.linalg.norm(content, axis=1, keepdims=True), 1e-8)
    similarity = content @ content.T
    return float((1 - similarity)[np.triu_indices(len(idx), 1)].mean())

def catalog_metrics(top_lists, builder, eligible_ids):
    """List properties, not relevance judgments about unlabelled films."""
    eligible = set(map(int, eligible_ids))
    recommended = set(m for rows in top_lists for m in rows)
    distances = [list_diversity(rows, builder) for rows in top_lists if len(rows) > 1]
    overlaps = []
    for i, a in enumerate(top_lists):
        for b in top_lists[i+1:]:
            union = set(a) | set(b)
            if union:
                overlaps.append(1 - len(set(a) & set(b)) / len(union))
    return {'catalog_coverage': len(recommended & eligible) / len(eligible) if eligible else 0.,
            'unique_recommended': len(recommended), 'eligible_catalog_size': len(eligible),
            'mean_intra_list_diversity': float(np.mean(distances)) if distances else 0.,
            'mean_pairwise_personalization_jaccard_distance': float(np.mean(overlaps)) if overlaps else 0.,
            'profiles': len(top_lists)}
