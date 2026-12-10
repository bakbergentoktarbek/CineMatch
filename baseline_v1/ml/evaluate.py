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
