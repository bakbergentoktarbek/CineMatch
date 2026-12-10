"""One immutable ML snapshot per process. No fitting or updating background data."""
from contextlib import contextmanager
import logging
from threading import BoundedSemaphore
import joblib
import numpy as np
from fastapi import HTTPException
from ml.recommender import Recommender
from ml.estimators import MODEL_NAMES
from ..config import ROOT

logger = logging.getLogger(__name__)

class MLRuntime:
    def __init__(self, settings):
        self.settings = settings
        self.ready = False
        self.error = None
        self.recommender = None
        self.gate = BoundedSemaphore(settings.ml_concurrency)
        self.pca_points = None
        self.pca_error = None

    def load(self):
        required = ['features.joblib'] + [f'{name}.joblib' for name in MODEL_NAMES]
        missing = [name for name in required if not (self.settings.model_dir / name).is_file()]
        if missing:
            self.error = 'Missing ML artifacts: ' + ', '.join(missing)
            return
        try:
            rec = Recommender(self.settings.model_dir)
            b = rec.builder
            if len(set(b.names)) != len(b.names) or b.genre.shape[0] != len(b.movies):
                raise ValueError('Invalid feature schema or movie mapping')
            if b.tag_content.shape != (len(b.movies), b.tag_dim):
                raise ValueError('Tag dimensions do not match the stored schema')
            if b.lookup != {int(m): i for i, m in enumerate(b.movies.movieId)}:
                raise ValueError('Movie ID lookup does not match the snapshot')
            X = b.features(b.movies.movieId.iloc[:2], b.empty_profile())
            if X.shape[1] != len(b.names) or not np.isfinite(X).all():
                raise ValueError('Feature construction is incompatible with saved schema')
            for name, model in rec.models.items():
                expected = getattr(model, 'n_features_in_', X.shape[1])
                if expected != X.shape[1]:
                    raise ValueError(f'{name}: expected {expected} features, got {X.shape[1]}')
                raw = np.asarray(model.predict(X))
                if raw.shape != (len(X),) or not np.isfinite(raw).all():
                    raise ValueError(f'{name}: invalid smoke prediction')
            self.recommender = rec
            self.content = np.column_stack([b.genre, b.item_tags(np.arange(len(b.movies)))])
            self.content /= np.maximum(np.linalg.norm(self.content, axis=1, keepdims=True), 1e-8)
            self.ready = True
        except Exception as exc:
            logger.exception('ML artifact loading/compatibility check failed')
            self.error = f'ML artifacts failed compatibility checks ({type(exc).__name__}); inspect server logs'
            return
        # PCA uses the TRAIN snapshot, just like the saved plots. Never fit on serving data.
        try:
            pca = joblib.load(self.settings.model_dir / 'pca.joblib')
            train_builder = joblib.load(ROOT / 'data' / 'processed' / 'train_snapshot.joblib')
            X = train_builder.features(train_builder.movies.movieId, train_builder.empty_profile())[:, pca['columns']]
            self.pca_points = pca['pca'].transform(pca['scaler'].transform(X))[:, :2]
            self.pca_movie_ids = train_builder.movies.movieId.to_numpy()
        except Exception as exc:
            logger.warning('PCA coordinates unavailable: %s', type(exc).__name__)
            self.pca_error = 'PCA artifact or matching train snapshot unavailable; no replacement coordinates generated'

    @contextmanager
    def inference(self):
        if not self.ready:
            raise HTTPException(503, {'code':'ml_unavailable', 'reason':self.error})
        if not self.gate.acquire(blocking=False):
            raise HTTPException(503, {'code':'ml_busy', 'reason':'ML capacity reached; retry shortly'}, headers={'Retry-After':'1'})
        try:
            yield self.recommender
        finally:
            self.gate.release()
