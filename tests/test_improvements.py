import numpy as np
import pandas as pd
import pytest
from ml.estimators import StableScaler, ColumnSubset, ContentBased
from ml.evaluate import raw_diagnostics, catalog_metrics, list_diversity
from ml.feature_engineering import FeatureBuilder
from test_temporal import fixture, build

def test_rare_feature_scaling_uses_train_only_and_keeps_ood_values():
    X = np.array([[2., 0., 1e-4], [2., 0., 0.], [2., .02, 0.], [2., 0., 0.]])
    scaler = StableScaler().fit(X)
    assert scaler.support_.tolist() == [False, True, False]
    assert scaler.scale_[1] == .1
    mean = scaler.mean_.copy()
    transformed = scaler.transform([[2., 1., 100.]])
    assert transformed[0, 0] > 9  # feature is scaled, not clipped to observed train values
    np.testing.assert_array_equal(scaler.mean_, mean)
    with pytest.raises(ValueError, match='schema'):
        scaler.transform(np.zeros((2,4)))

def test_profile_tags_identical_between_stream_history_and_new_session():
    movies, ratings, tags = fixture()
    # Tags arrive AFTER an earlier rating; later queries must use query-time content
    # for the stored user and a rebuilt user profile alike.
    tags.loc[0,'timestamp'] = 15
    builder = build(movies,tags,ratings)
    builder.stream(ratings.iloc[:1], make_features=False)
    builder.advance_tags(25)
    stored = builder.features([1,2,3],builder.users[1])
    rebuilt = builder.features([1,2,3],builder.profile_from_history([(1,5.)]))
    np.testing.assert_array_equal(stored,rebuilt)
    assert stored[0,9] > 0

def test_same_timestamp_order_cannot_change_own_features():
    movies, ratings, tags = fixture()
    first = build(movies,tags,ratings).stream(ratings)
    shuffled = ratings.iloc[[0,2,1,3]].copy()
    second = build(movies,tags,ratings).stream(shuffled)
    np.testing.assert_allclose(first,second[[0,2,1,3]],atol=1e-6)

def test_time_travel_and_split_timestamp_rejected():
    movies, ratings, tags = fixture()
    builder = build(movies,tags,ratings)
    builder.stream(ratings.iloc[:2],make_features=False)
    with pytest.raises(ValueError,match='timestamp group'):
        builder.stream(ratings.iloc[2:])
    with pytest.raises(ValueError,match='strictly later'):
        builder.frozen_features(ratings.iloc[:1])
    builder.advance_tags(100)
    with pytest.raises(ValueError,match='backwards'):
        builder.advance_tags(50)
    with pytest.raises(ValueError,match='visible tags'):
        builder.frozen_features(ratings.iloc[-1:])

def test_content_cosine_and_ablation_exclude_user_information():
    movies, ratings, tags = fixture()
    builder = build(movies,tags,ratings)
    builder.advance_tags(25)
    a = builder.features([1,2,3],builder.profile_from_history([(1,5.),(2,.5)]))
    b = builder.features([1,2,3],builder.profile_from_history([(1,.5),(2,5.)]))
    assert ContentBased().predict(a)[0] > ContentBased().predict(a)[1]
    assert ContentBased().predict(b)[0] < ContentBased().predict(b)[1]
    columns = builder.movie_columns()
    np.testing.assert_array_equal(ColumnSubset(columns).transform(a),ColumnSubset(columns).transform(b))
    assert not any(builder.names[c].startswith(('user_','genre_match:','tag_match:')) for c in columns)

def test_raw_diagnostics_and_list_metrics_known_values():
    raw = raw_diagnostics(np.array([.1,2.,6.,7.]))
    assert raw['outside_fraction'] == .75
    assert raw['above_5_fraction'] == .5
    movies,ratings,tags = fixture()
    builder=build(movies,tags,ratings)
    result=catalog_metrics([[1,2],[1,2]],builder,[1,2,3])
    assert result['catalog_coverage'] == 2/3
    assert result['mean_pairwise_personalization_jaccard_distance'] == 0
    assert list_diversity([1,2],builder) == 1
    with pytest.raises(ValueError):
        raw_diagnostics([np.nan])
