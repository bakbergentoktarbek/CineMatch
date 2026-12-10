"""Small sklearn-compatible estimators with explicit, train-only preprocessing."""
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin, RegressorMixin
from sklearn.preprocessing import StandardScaler

MODEL_NAMES = ['popularity', 'content', 'linear', 'ridge', 'mlp', 'xgboost']

class StableScaler(TransformerMixin, BaseEstimator):
    """Drop unsupported columns; cap amplification, never cap feature values.

    A bounded tag can be rare during training and frequent later. Dividing by
    std=.003 magnifies it 333x. A fixed .1 scale floor caps that at 10x. Neither
    the floor nor the variance cutoff is selected using demo or test scores.
    """
    def __init__(self, variance_threshold=1e-6, scale_floor=.1):
        self.variance_threshold = variance_threshold
        self.scale_floor = scale_floor

    def fit(self, X, y=None):
        self.scaler_ = StandardScaler().fit(np.asarray(X, dtype=np.float64))
        self.n_features_in_ = X.shape[1]
        self.var_ = self.scaler_.var_
        self.mean_ = self.scaler_.mean_
        self.support_ = self.var_ > self.variance_threshold
        if not self.support_.any():
            raise ValueError('No nonconstant training features')
        self.scale_ = np.maximum(np.sqrt(self.var_), self.scale_floor)
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=np.float64)
        if X.shape[1] != self.n_features_in_:
            raise ValueError('Feature schema mismatch')
        return ((X - self.mean_) / self.scale_)[:, self.support_]

class ColumnSubset(TransformerMixin, BaseEstimator):
    def __init__(self, columns):
        self.columns = columns

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        return np.asarray(X)[:, self.columns]

class ContentBased(RegressorMixin, BaseEstimator):
    """Signed cosine user centroid: genre and TF-IDF, no learned weights.

    The fixed rating proxy is user_mean + .8*cos_genre + .2*cos_tags.
    It is not a calibrated rating model; accuracy and ranking are both reported.
    """
    def fit(self, X, y=None):
        return self

    def predict(self, X):
        return X[:, 2] + .8 * X[:, -1] + .2 * X[:, 9]
