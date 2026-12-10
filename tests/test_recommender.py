import joblib
import numpy as np
import pytest
from ml.config import MODELS
from ml.evaluate import predict
from ml.recommender import Recommender, UserSession

@pytest.fixture(scope='module')
def rec():
    return Recommender()

HISTORY = [(47, 5.), (593, 5.), (2959, 4.5), (1036, 2.), (589, 2.5), (377, 1.5)]

def test_top10_all_models_unseen_user_and_exclusions(rec):
    for model in rec.models:
        result = rec.recommend(HISTORY, model)
        assert len(result) == 10
        assert len({r['movieId'] for r in result}) == 10
        assert not {m for m, _ in HISTORY} & {r['movieId'] for r in result}
        assert [r['rank'] for r in result] == list(range(1, 11))
        assert all(.5 <= r['predicted_rating'] <= 5 for r in result)
        assert all(result[i]['predicted_rating'] >= result[i+1]['predicted_rating'] for i in range(9))

def test_cold_fallback(rec):
    for history in [[], HISTORY[:4]]:
        assert rec.recommend(history, 'mlp') == rec.recommend(history, 'popularity')
        assert all(r['model'] == 'popularity' for r in rec.recommend(history))

def test_updates_without_refit_and_profiles_independent(rec):
    session = UserSession(rec, HISTORY)
    original = rec.preference_profile(HISTORY)
    session.rate(47, .5)
    session.rate(1, 4.)
    assert len(session.ratings) == 7
    assert session.ratings[47] == .5
    assert original == rec.preference_profile(HISTORY)
    assert 1 not in {r['movieId'] for r in session.recommend()}

def test_bad_input(rec):
    for history in [[(99999999, 4.)], [(1.5, 4.)], [(1, float('nan'))], [(1, float('inf'))],
                    [(1, 5.1)], [(1, 4.), (1, 3.)]]:
        with pytest.raises(ValueError):
            rec.recommend(history)
    with pytest.raises(ValueError):
        rec.recommend(HISTORY, 'missing')

def test_save_load_prediction_equivalence(rec, tmp_path):
    X = rec.builder.features([1, 2, 3], rec.builder.profile_from_history(HISTORY))
    for name, model in rec.models.items():
        path = tmp_path / f'{name}.joblib'
        joblib.dump(model, path)
        np.testing.assert_array_equal(predict(model, X), predict(joblib.load(path), X))

def test_personalization_changes_scores_and_recommendations(rec):
    other = [(m, 5.5-r) for m, r in HISTORY]
    a = rec.builder.features([1, 2, 3], rec.builder.profile_from_history(HISTORY))
    b = rec.builder.features([1, 2, 3], rec.builder.profile_from_history(other))
    for model in ['linear', 'mlp', 'xgboost']:
        assert not np.allclose(predict(rec.models[model], a), predict(rec.models[model], b))
        assert rec.recommend(HISTORY, model) != rec.recommend(other, model)

def test_feature_snapshot_reload_matches_features(rec, tmp_path):
    builder = rec.builder
    path = tmp_path / 'features.joblib'
    joblib.dump(builder, path)
    restored = joblib.load(path)
    np.testing.assert_array_equal(
        builder.features([1, 2, 3], builder.profile_from_history(HISTORY)),
        restored.features([1, 2, 3], restored.profile_from_history(HISTORY)))

def test_training_serving_feature_path_agree(rec):
    import pandas as pd
    builder = rec.builder
    uid = 999999
    profile = builder.profile_from_history(HISTORY)
    rows = pd.DataFrame({'userId': [uid] * 3, 'movieId': [1, 2, 3]})
    np.testing.assert_array_equal(builder.features([1, 2, 3], profile),
                                  builder.frozen_features(rows, {uid: profile}))

def test_selected_genres_for_short_history_and_model_transition(rec):
    for history in [[],HISTORY[:4]]:
        output=rec.recommend(history,'mlp',favorite_genres=['Action'])
        assert output and all('Action' in r['genres'].split('|') for r in output)
        assert all(r['model']=='popularity' for r in output)
    assert rec.recommend(HISTORY,'ridge',favorite_genres=['Action']) == rec.recommend(HISTORY,'ridge')
    assert all(r['model']=='ridge' for r in rec.recommend(HISTORY,'ridge'))
    with pytest.raises(ValueError):
        rec.recommend([],favorite_genres=['Unknown'])
    with pytest.raises(ValueError):
        rec.recommend([],favorite_genres='Action')
    session=UserSession(rec,HISTORY[:4],favorite_genres=['Action'])
    assert session.recommend()[0]['model']=='popularity'
    session.rate(589,2.5)
    assert session.recommend()[0]['model']=='xgboost'

def test_clipping_matches_reported_raw_prediction(rec):
    for name in rec.models:
        output=rec.recommend(HISTORY,name)
        for row in output:
            assert row['predicted_rating'] == float(np.clip(row['raw_predicted_rating'],.5,5.))
