"""Shared historical feature builder for training, evaluation and serving.

Ratings at one timestamp are queried together, then committed together. Tags
are also exposed strictly before the query time. IDs are lookup keys only.
"""
import copy
from dataclasses import dataclass, field
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

@dataclass
class Profile:
    count: int
    total: float
    genre_count: np.ndarray
    genre_sum: np.ndarray
    tag_sum: np.ndarray
    history: list = field(default_factory=list)

class FeatureBuilder:
    def __init__(self, movies, tags, train, cutoff):
        self.movies = movies.reset_index(drop=True).copy()
        self.lookup = {int(m): i for i, m in enumerate(self.movies.movieId)}
        train_ids = set(train.movieId)
        train_movies = self.movies[self.movies.movieId.isin(train_ids)]
        self.genres = sorted(set('|'.join(train_movies.genres).split('|')) - {'(no genres listed)'})
        self.genre = np.array([[float(g in s.split('|')) for g in self.genres] for s in self.movies.genres], dtype=np.float32)
        years = pd.to_numeric(self.movies.title.str.extract(r'\((\d{4})\)\s*$')[0], errors='coerce')
        self.year_fill = float(years[self.movies.movieId.isin(train_ids)].median())
        self.years = years.fillna(self.year_fill).to_numpy(dtype=np.float32)
        self.year_missing = years.isna().to_numpy(dtype=np.float32)
        # No held-out users' tags enter the vocabulary or historical item content.
        tags = tags[tags.userId.isin(set(train.userId))].dropna(subset=['tag']).copy()
        fit_tags = tags[(tags.timestamp < cutoff) & tags.movieId.isin(train_ids)]
        self.tfidf = TfidfVectorizer(max_features=32, stop_words='english', dtype=np.float32)
        corpus = fit_tags.tag.astype(str).tolist()
        self.tfidf.fit(corpus if corpus else ['emptytoken'])
        self.tag_dim = len(self.tfidf.get_feature_names_out())
        self.tags = tags.sort_values('timestamp', kind='stable').reset_index(drop=True)
        self.tag_times = self.tags.timestamp.to_numpy()
        self.tag_movies = self.tags.movieId.to_numpy()
        self.tag_vectors = self.tfidf.transform(self.tags.tag.astype(str)).toarray()
        self.tag_cursor = 0
        n = len(movies)
        self.tag_content = np.zeros((n, self.tag_dim), dtype=np.float32)
        self.movie_sum = np.zeros(n, dtype=np.float64)
        self.movie_count = np.zeros(n, dtype=np.int64)
        self.total = 0.
        self.count = 0
        self.users = {}
        self.names = ['movie_mean', 'movie_log_count', 'user_mean', 'user_log_count',
                      'global_mean', 'release_year', 'year_missing', 'popularity_score',
                      'genre_affinity', 'tag_cosine']
        self.names += [f'movie_genre:{g}' for g in self.genres]
        self.names += [f'user_genre_mean:{g}' for g in self.genres]
        self.names += [f'genre_match:{g}' for g in self.genres]
        self.names += [f'movie_tag:{t}' for t in self.tfidf.get_feature_names_out()]
        self.names += [f'tag_match:{t}' for t in self.tfidf.get_feature_names_out()]
        self.names += ['genre_cosine']
        self.last_timestamp = None
        self.tag_horizon = None

    def clone(self):
        return copy.deepcopy(self)

    def empty_profile(self):
        return Profile(0, 0., np.zeros(len(self.genres)), np.zeros(len(self.genres)), np.zeros(self.tag_dim))

    def advance_tags(self, timestamp):
        if getattr(self, 'tag_horizon', None) is not None and timestamp < self.tag_horizon:
            raise ValueError('Cannot move tag history backwards in time')
        while self.tag_cursor < len(self.tags) and self.tag_times[self.tag_cursor] < timestamp:
            idx = self.lookup.get(int(self.tag_movies[self.tag_cursor]))
            if idx is not None:
                self.tag_content[idx] += self.tag_vectors[self.tag_cursor]
            self.tag_cursor += 1
        self.tag_horizon = timestamp

    def item_tags(self, indices):
        vectors = self.tag_content[indices]
        return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-8)

    def update_profile(self, profile, movie_id, rating):
        idx = self.lookup[int(movie_id)]
        profile.count += 1
        profile.total += rating
        profile.genre_count += self.genre[idx]
        profile.genre_sum += self.genre[idx] * rating
        profile.tag_sum += self.item_tags([idx])[0] * (rating - 3.)
        profile.history.append((int(movie_id), float(rating)))

    def commit(self, rows):
        for row in rows.itertuples(index=False):
            idx = self.lookup[int(row.movieId)]
            self.movie_count[idx] += 1
            self.movie_sum[idx] += row.rating
            self.total += row.rating
            self.count += 1
            uid = int(row.userId)
            if uid not in self.users:
                self.users[uid] = self.empty_profile()
            self.update_profile(self.users[uid], row.movieId, row.rating)

    def features(self, movie_ids, profile):
        idx = np.array([self.lookup[int(m)] for m in movie_ids])
        n = len(idx)
        # Fixed prior before the first event; never the mean of the full dataset.
        global_mean = self.total / self.count if self.count else 3.
        counts = self.movie_count[idx]
        means = np.divide(self.movie_sum[idx], counts, out=np.full(n, global_mean), where=counts > 0)
        popularity = (self.movie_sum[idx] + 20 * global_mean) / (counts + 20)
        user_mean = profile.total / profile.count if profile.count else global_mean
        genre_mean = (profile.genre_sum + 5 * user_mean) / (profile.genre_count + 5)
        pref = genre_mean - user_mean
        genre = self.genre[idx]
        tag = self.item_tags(idx)
        # Recompute from rated films at the QUERY snapshot in every code path.
        # Previously stream stored tags at rating time, but serving used current tags.
        tag_sum = np.zeros(self.tag_dim)
        if profile.history:
            past_ids, past_ratings = zip(*profile.history)
            past_idx = [self.lookup[m] for m in past_ids]
            tag_sum = (np.asarray(past_ratings) - 3.) @ self.item_tags(past_idx)
        tag_pref = tag_sum / max(np.linalg.norm(tag_sum), 1e-8)
        match = genre * pref
        base = np.column_stack([means, np.log1p(counts), np.full(n, user_mean),
            np.full(n, np.log1p(profile.count)), np.full(n, global_mean), self.years[idx],
            self.year_missing[idx], popularity, match.sum(axis=1) / np.maximum(genre.sum(axis=1), 1),
            tag @ tag_pref])
        signed_genre = profile.genre_sum - 3. * profile.genre_count
        genre_cosine = genre @ signed_genre / np.maximum(
            np.linalg.norm(genre, axis=1) * np.linalg.norm(signed_genre), 1e-8)
        return np.column_stack([base, genre, np.tile(genre_mean, (n, 1)), match,
                                tag, tag * tag_pref, genre_cosine]).astype(np.float32)

    def stream(self, ratings, make_features=True):
        """Replay increasing timestamps; no row at time t sees another row at t."""
        if not ratings.timestamp.is_monotonic_increasing:
            raise ValueError('Sort ratings chronologically before streaming')
        if len(ratings) and self.last_timestamp is not None and ratings.timestamp.min() <= self.last_timestamp:
            raise ValueError('A timestamp group cannot be replayed or split across stream calls')
        blocks = []
        for timestamp, group in ratings.groupby('timestamp', sort=True):
            self.advance_tags(timestamp)
            if make_features:
                blocks.extend(self.features([r.movieId], self.users.get(int(r.userId), self.empty_profile()))[0]
                              for r in group.itertuples(index=False))
            self.commit(group)
            self.last_timestamp = timestamp
        return np.asarray(blocks, dtype=np.float32) if make_features else None

    def frozen_features(self, rows, profiles=None):
        if len(rows) and 'timestamp' in rows:
            if self.last_timestamp is not None and rows.timestamp.min() <= self.last_timestamp:
                raise ValueError('Query must be strictly later than committed ratings')
            if self.tag_horizon is not None and rows.timestamp.min() < self.tag_horizon:
                raise ValueError('Query predates visible tags')
        result = np.empty((len(rows), len(self.names)), dtype=np.float32)
        # Batch by user while retaining the original row order.
        for uid, positions in rows.reset_index(drop=True).groupby('userId').indices.items():
            profile = (self.users if profiles is None else profiles).get(int(uid), self.empty_profile())
            result[positions] = self.features(rows.iloc[positions].movieId, profile)
        return result

    def profile_from_history(self, history):
        profile = self.empty_profile()
        for movie, rating in history:
            self.update_profile(profile, movie, rating)
        return profile

    def movie_columns(self):
        return [i for i, name in enumerate(self.names) if name in {
            'movie_mean', 'movie_log_count', 'global_mean', 'release_year', 'year_missing', 'popularity_score'
        } or name.startswith(('movie_genre:', 'movie_tag:'))]
