"""Load saved artifacts and recommend for an arbitrary, previously unseen user."""
import math
import numbers
import joblib
import numpy as np
from .config import MODELS
from .evaluate import predict

class Recommender:
    def __init__(self, model_dir=MODELS):
        self.builder = joblib.load(model_dir / 'features.joblib')
        self.models = {name: joblib.load(model_dir / f'{name}.joblib')
                       for name in ['popularity', 'linear', 'mlp', 'xgboost']}

    def validate_history(self, history):
        result = []
        seen = set()
        for entry in history:
            if isinstance(entry, dict):
                movie, rating = entry['movieId'], entry['rating']
            else:
                movie, rating = entry
            if isinstance(movie, bool) or not isinstance(movie, numbers.Integral) or int(movie) not in self.builder.lookup:
                raise ValueError(f'Unknown or invalid movieId: {movie}')
            if isinstance(rating, bool) or not isinstance(rating, numbers.Real) or not math.isfinite(rating) or not .5 <= rating <= 5:
                raise ValueError('Rating must be a finite number between 0.5 and 5')
            if int(movie) in seen:
                raise ValueError('Duplicate movieId in history; use UserSession.rate to update a rating')
            seen.add(int(movie))
            result.append((int(movie), float(rating)))
        return result

    def preference_profile(self, history):
        profile = self.builder.profile_from_history(self.validate_history(history))
        return {'rating_count': profile.count, 'mean_rating': profile.total / profile.count if profile.count else None,
                'genre_means': {g: float(total / count) for g, total, count in
                    zip(self.builder.genres, profile.genre_sum, profile.genre_count) if count > 0}}

    def recommend(self, history, model='xgboost', top_k=10):
        if model not in self.models:
            raise ValueError(f'Unknown model: {model}')
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError('top_k must be a positive integer')
        history = self.validate_history(history)
        used_model = model if len(history) >= 5 else 'popularity'
        profile = self.builder.profile_from_history(history)
        seen = {m for m, _ in history}
        # Only films with observed availability and >=5 historical ratings.
        movies = self.builder.movies
        mask = (self.builder.movie_count >= 5) & ~movies.movieId.isin(seen).to_numpy()
        candidates = movies[mask].copy()
        if candidates.empty:
            return []
        features = self.builder.features(candidates.movieId, profile)
        candidates['predicted_rating'] = predict(self.models[used_model], features)
        candidates['historical_rating'] = features[:, 0]
        candidates['historical_count'] = self.builder.movie_count[mask]
        candidates = candidates.sort_values(['predicted_rating', 'movieId'], ascending=[False, True]).head(top_k)
        result = []
        for rank, row in enumerate(candidates.itertuples(index=False), 1):
            result.append({'rank': rank, 'movieId': int(row.movieId), 'title': row.title, 'genres': row.genres,
                'historical_rating': float(row.historical_rating), 'historical_count': int(row.historical_count),
                'predicted_rating': float(row.predicted_rating), 'model': used_model})
        return result

class UserSession:
    """Rating upserts rebuild a small profile, without fitting any model."""
    def __init__(self, recommender, history=()):
        self.recommender = recommender
        self.ratings = dict(recommender.validate_history(history))

    def rate(self, movie_id, rating):
        validated = self.recommender.validate_history([(movie_id, rating)])
        self.ratings.update(validated)

    def recommend(self, model='xgboost', top_k=10):
        return self.recommender.recommend(list(self.ratings.items()), model, top_k)

def recommend(history, model='xgboost', top_k=10):
    return Recommender().recommend(history, model=model, top_k=top_k)
