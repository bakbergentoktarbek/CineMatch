import numpy as np
import pandas as pd
from ml.feature_engineering import FeatureBuilder
from ml.preprocessing import split_data, load_data
from ml.evaluate import ranking_metrics, rating_metrics, predict, PopularityBaseline

def fixture():
    movies = pd.DataFrame({'movieId': [1, 2, 3], 'title': ['A (2000)', 'B (2001)', 'C (2002)'],
                           'genres': ['Action', 'Drama', 'Action|Drama']})
    ratings = pd.DataFrame([(1, 1, 5., 10), (1, 2, 1., 20), (2, 1, 2., 20), (1, 3, 4., 30)],
                           columns=['userId', 'movieId', 'rating', 'timestamp'])
    tags = pd.DataFrame([(1, 1, 'early', 10), (1, 2, 'futuretoken', 100)],
                        columns=['userId', 'movieId', 'tag', 'timestamp'])
    return movies, ratings, tags

def build(movies, tags, ratings):
    return FeatureBuilder(movies, tags, ratings, 40)

def test_target_and_future_ratings_never_change_current_features():
    movies, ratings, tags = fixture()
    a = build(movies, tags, ratings).stream(ratings)
    changed = ratings.copy()
    changed.loc[1:, 'rating'] = .5
    b = build(movies, tags, changed).stream(changed)
    np.testing.assert_array_equal(a[:3], b[:3])
    assert not np.array_equal(a[3], b[3])
    assert a[0, 0] == 3 and a[0, 2] == 3

def test_equal_timestamp_and_tag_visibility():
    movies, ratings, tags = fixture()
    builder = build(movies, tags, ratings)
    X = builder.stream(ratings)
    assert X[2, 0] == 5  # sees time 10, but not time 20
    assert X[1, 3] == np.float32(np.log(2))
    assert 'futuretoken' not in builder.tfidf.vocabulary_
    start = 10 + 3 * len(builder.genres)
    assert X[0, start:].sum() == 0  # tag at time 10 is not yet available
    assert X[2, start:start + builder.tag_dim].sum() > 0

def test_frozen_queries_do_not_mutate_state():
    movies, ratings, tags = fixture()
    builder = build(movies, tags, ratings)
    builder.stream(ratings.iloc[:1], make_features=False)
    a = builder.frozen_features(ratings.iloc[1:])
    changed = ratings.iloc[1:].copy(); changed['rating'] = 5
    b = builder.frozen_features(changed)
    np.testing.assert_array_equal(a, b)
    assert builder.count == 1
    assert not any('Id' in name for name in builder.names)

def test_real_split_is_temporal_and_cold_users_are_disjoint():
    data = load_data()
    s = split_data(data['ratings'])
    assert s['train'].timestamp.max() < s['validation'].timestamp.min()
    assert s['validation'].timestamp.max() < s['test'].timestamp.min()
    for key in ['train', 'validation', 'test']:
        assert not set(s[key].userId) & set(s['cold_users'])
    assert sum(len(s[k]) for k in ['train', 'validation', 'test', 'cold']) == len(data['ratings'])

def test_ranking_known_answers_and_clipping():
    rows = pd.DataFrame({'userId': [1] * 12, 'movieId': range(12), 'rating': [5.] * 3 + [1.] * 9})
    metrics = ranking_metrics(rows, np.arange(12)[::-1])
    assert metrics['Precision@10'] == .3
    assert metrics['Recall@10'] == 1
    assert metrics['NDCG@10'] == 1
    X = np.zeros((2, 8)); X[:, 7] = [-2, 9]
    np.testing.assert_array_equal(predict(PopularityBaseline(), X), [.5, 5])
    assert rating_metrics([1, 2], [1, 2])['RMSE'] == 0

def test_heldout_tag_authors_do_not_enter_vocabulary_or_content():
    movies, ratings, tags = fixture()
    tags = pd.concat([tags, pd.DataFrame([(999, 1, 'heldoutsecret', 1)], columns=tags.columns)])
    builder = build(movies, tags, ratings)
    builder.advance_tags(200)
    assert 'heldoutsecret' not in builder.tfidf.vocabulary_
    assert 999 not in set(builder.tags.userId)

def test_unsorted_stream_rejected():
    import pytest
    movies, ratings, tags = fixture()
    with pytest.raises(ValueError, match='chronologically'):
        build(movies, tags, ratings).stream(ratings.iloc[::-1])
