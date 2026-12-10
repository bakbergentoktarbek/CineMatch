"""Global chronological splits; whole timestamp groups stay together."""
import numpy as np
import pandas as pd
from .config import RAW, SEED

def load_data():
    tables = {name: pd.read_csv(RAW / f'{name}.csv') for name in ['movies', 'ratings', 'tags', 'links']}
    ratings = tables['ratings']
    if ratings[['userId', 'movieId', 'rating', 'timestamp']].isna().any().any():
        raise ValueError('Ratings contain missing values')
    if ratings.duplicated(['userId', 'movieId']).any():
        raise ValueError('Repeated user/movie pairs require an explicit update policy')
    if not ratings.rating.between(.5, 5).all():
        raise ValueError('Invalid rating range')
    if not ratings.movieId.isin(tables['movies'].movieId).all():
        raise ValueError('Unknown movie in ratings')
    tables['ratings'] = ratings.sort_values(['timestamp', 'userId', 'movieId'], kind='stable').reset_index(drop=True)
    return tables

def split_data(ratings):
    times = ratings.timestamp.to_numpy()
    val_start = int(times[int(len(times) * .70)])
    test_start = int(times[int(len(times) * .85)])
    # Select a reproducible, disjoint cohort with enough onboarding history and future labels.
    before = ratings[ratings.timestamp < test_start].groupby('userId').size()
    after = set(ratings.loc[ratings.timestamp >= test_start, 'userId'])
    eligible = sorted(u for u, n in before.items() if n >= 10 and u in after)
    rng = np.random.default_rng(SEED)
    cold_users = sorted(rng.choice(eligible, size=min(30, max(1, len(eligible) // 3)), replace=False).tolist()) if eligible else []
    warm = ratings[~ratings.userId.isin(cold_users)]
    return {
        'train': warm[warm.timestamp < val_start].copy(),
        'validation': warm[(warm.timestamp >= val_start) & (warm.timestamp < test_start)].copy(),
        'test': warm[warm.timestamp >= test_start].copy(),
        'cold': ratings[ratings.userId.isin(cold_users)].copy(),
        'cold_users': cold_users, 'validation_start': val_start, 'test_start': test_start,
    }
