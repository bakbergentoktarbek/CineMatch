import json
import shutil
from pathlib import Path
import secrets
import jwt
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,func
from backend.app.config import ROOT,Settings
from backend.app.main import create_app
from backend.app.models import Rating,User
from backend.app.services.analytics_service import AnalyticsService
from backend.app.services.ml_runtime import MLRuntime

HISTORY=[(47,5.),(593,5.),(2959,4.5),(1036,2.),(589,2.5),(377,1.5)]

def set_history(api,headers,history=HISTORY):
    for mid,rating in history:
        response=api.post('/api/ratings',json={'movie_id':mid,'rating':rating},headers=headers)
        assert response.status_code==201,response.text

def test_cold_start_preferences_profile_and_transition(api,account):
    headers,_=account
    prefs={'preferred_genres':['Action'],'selected_model':'mlp'}
    assert api.put('/api/users/me/preferences',json=prefs,headers=headers).json()==prefs
    assert api.get('/api/users/me/preferences',headers=headers).json()==prefs
    assert api.put('/api/users/me/preferences',json=prefs|{'preferred_genres':['unknown']},headers=headers).status_code==422
    cold=api.get('/api/recommendations',headers=headers).json()
    assert cold['requested_model']=='mlp' and cold['used_method']=='popularity' and cold['cold_start']
    assert all('Action' in row['movie']['genres'] for row in cold['items'])
    assert cold['rating_count']==0  # application's user ID must not expose MovieLens user histories
    set_history(api,headers)
    result=api.get('/api/recommendations',headers=headers)
    assert result.status_code==200,result.text
    assert result.json()['used_method']=='mlp' and not result.json()['cold_start']
    profile=api.get('/api/users/me/profile',headers=headers).json()
    assert profile['preference_profile']['rating_count']==6
    assert abs(profile['preference_profile']['mean_rating']-np.mean([r for _,r in HISTORY]))<1e-10
    assert api.get('/api/users/me/statistics',headers=headers).json()['rating_count']==6

def test_all_six_models_match_ml_core_and_do_not_refit(api,account,monkeypatch):
    headers,_=account
    set_history(api,headers)
    rec=api.app.state.ml.recommender
    original_state=(rec.builder.count,rec.builder.movie_sum.copy())
    def forbidden(*args,**kwargs):
        raise AssertionError('Request must never load or fit a model')
    monkeypatch.setattr('joblib.load',forbidden)
    for model in rec.models.values():
        if hasattr(model,'fit'):
            monkeypatch.setattr(model,'fit',forbidden)
    comparison=api.get('/api/recommendations/compare',headers=headers)
    assert comparison.status_code==200,comparison.text
    assert len(comparison.json())==6
    for name,response in comparison.json().items():
        expected=rec.recommend(HISTORY,name)
        assert [r['movie']['movie_id'] for r in response['items']]==[r['movieId'] for r in expected]
        np.testing.assert_allclose([r['predicted_rating'] for r in response['items']],[r['predicted_rating'] for r in expected],rtol=1e-10)
        assert not {m for m,_ in HISTORY}&{r['movie']['movie_id'] for r in response['items']}
    assert rec.builder.count==original_state[0]
    np.testing.assert_array_equal(rec.builder.movie_sum,original_state[1])
    # A new rating changes the profile immediately without a cache or any fit call.
    assert api.put('/api/ratings/47',json={'rating':.5},headers=headers).status_code==200
    assert api.get('/api/users/me/profile',headers=headers).json()['preference_profile']['mean_rating']!=np.mean([r for _,r in HISTORY])
    assert api.get('/api/recommendations',headers=headers).status_code==200
    assert api.get('/api/ml/pca').status_code==200

def test_prediction_metadata_and_limits(api,account):
    headers,_=account
    assert api.get('/api/recommendations',headers=headers).json()['requested_model']=='xgboost'
    for params in [{'top_n':0},{'top_n':51},{'model':'random'}]:
        assert api.get('/api/recommendations',params=params,headers=headers).status_code==422
    assert api.get('/api/recommendations/predict/99999999',headers=headers).status_code==404
    set_history(api,headers)
    assert api.get('/api/recommendations/predict/47',headers=headers).status_code==409
    predicted=api.get('/api/recommendations/predict/1',params={'model':'content'},headers=headers)
    assert predicted.status_code==200,predicted.text
    result=predicted.json()
    assert result['used_method']=='content' and result['requested_model']=='content' and not result['cold_start']
    assert '0.8' in result['explanation'] and 'калибрленбеген' in result['explanation']
    assert result['predicted_rating']==float(np.clip(result['raw_predicted_rating'],.5,5))
    expected=api.app.state.ml.recommender.models['content'].predict(
        api.app.state.ml.recommender.builder.features([1],api.app.state.ml.recommender.builder.profile_from_history(HISTORY)))[0]
    assert np.isclose(result['raw_predicted_rating'],expected)

def test_analytics_uses_saved_facts_without_loading(api,monkeypatch):
    def forbidden(*args,**kwargs):
        raise AssertionError('Analytics must not load models per request')
    monkeypatch.setattr('joblib.load',forbidden)
    for path in ['models','metrics','experiments','dataset','pca','feature-importance','loss','diagnostics','cold-start','ablation']:
        response=api.get('/api/ml/'+path)
        assert response.status_code==200,(path,response.text)
        assert response.json()['limitations']
    current=json.loads((ROOT/'reports'/'metrics.json').read_text(encoding='utf-8'))
    assert api.get('/api/ml/metrics').json()['data']['current']==current
    feature=api.get('/api/ml/feature-importance').json()['data']['features']
    assert len(feature)==len(api.app.state.ml.recommender.builder.names)
    points=api.get('/api/ml/pca',params={'limit':3}).json()['data']['points']
    assert len(points)==3
    assert api.get('/api/ml/pca',params={'limit':2001}).status_code==422
    loss=api.get('/api/ml/loss').json()['data']
    assert len(loss['training_objective_loss_curve'])==loss['epochs']

def test_demo_real_predictions_common_candidates_no_writes(api,account):
    headers,_=account
    profile={'preferred_genres':['Action','Thriller'],'model':'mlp',
             'history':[{'movie_id':m,'rating':r} for m,r in HISTORY]}
    other=profile|{'history':[{'movie_id':m,'rating':5.5-r} for m,r in HISTORY]}
    before=api.get('/api/ratings',headers=headers).json()['total']
    response=api.post('/api/demo/compare-profiles',json={'first':profile,'second':other})
    assert response.status_code==200,response.text
    data=response.json()
    assert data['first']['eligible_candidate_count']==data['second']['eligible_candidate_count']==data['common_candidate_count']
    for key in ['first','second']:
        assert len(data[key]['recommendations']['items'])==10
        assert len(data[key]['popularity']['items'])==10
        assert len(data[key]['genre_filter'])==10
    assert data['first']['popularity']['items']==data['second']['popularity']['items']
    assert data['first']['genre_filter']==data['second']['genre_filter']
    assert api.get('/api/ratings',headers=headers).json()['total']==before
    assert data['shared_top10']<10
    bad=profile|{'history':[{'movie_id':99999999,'rating':4.}]}
    assert api.post('/api/demo/compare-profiles',json={'first':bad,'second':other}).status_code==404
    assert api.post('/api/demo/compare-profiles',json={'first':profile|{'preferred_genres':['NoSuchGenre']},'second':other}).status_code==422
    assert api.post('/api/demo/compare-profiles',json={'first':profile|{'history':profile['history']*2},'second':other}).status_code==422

def test_missing_artifacts_degraded_and_clear_503(api,tmp_path):
    settings=api.app.state.settings.model_copy(update={'model_dir':tmp_path})
    with TestClient(create_app(settings)) as client:
        health=client.get('/api/health')
        assert health.status_code==503
        assert not health.json()['ml_ready'] and 'Missing ML artifacts' in ' '.join(health.json()['issues'])
        assert client.get('/api/movies/1').status_code==200
        assert client.get('/api/movies/1/similar').status_code==503
        assert client.post('/api/demo/compare-profiles',json={'first':{},'second':{}}).status_code==503

def test_corrupt_and_incompatible_artifacts_are_rejected(api,tmp_path):
    source=api.app.state.settings.model_dir
    for path in source.glob('*.joblib'):
        shutil.copy2(path,tmp_path/path.name)
    (tmp_path/'mlp.joblib').write_bytes(b'not a valid joblib model')
    runtime=MLRuntime(api.app.state.settings.model_copy(update={'model_dir':tmp_path}))
    runtime.load()
    assert not runtime.ready and 'failed compatibility' in runtime.error
    # A valid pickle with the wrong dimensionality must fail before serving requests.
    import joblib
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LinearRegression
    incompatible=make_pipeline(StandardScaler(),LinearRegression()).fit(np.ones((4,5)),[1,2,3,4])
    joblib.dump(incompatible,tmp_path/'mlp.joblib')
    runtime.load()
    assert not runtime.ready

def test_missing_report_fields_are_explicitly_unavailable(api,tmp_path):
    service=AnalyticsService(api.app.state.settings.model_copy(update={'reports_dir':tmp_path}))
    assert service.envelope('experiments')['data'] is None
    assert not service.envelope('experiments')['available']
    assert service.envelope('diagnostics',None)['data'] is None

def test_cors_body_limit_rate_limit_and_ml_capacity(api,account):
    headers,_=account
    cors=api.options('/api/ratings',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'POST',
                                           'Access-Control-Request-Headers':'authorization,content-type'})
    assert cors.status_code==200 and cors.headers['access-control-allow-origin']=='http://localhost:5173'
    denied=api.options('/api/ratings',headers={'Origin':'https://untrusted.example','Access-Control-Request-Method':'POST'})
    assert 'access-control-allow-origin' not in denied.headers
    too_big=api.post('/api/demo/compare-profiles',content=b'x'*(api.app.state.settings.max_body_bytes+1))
    assert too_big.status_code==413
    runtime=api.app.state.ml
    assert runtime.gate.acquire(False) and runtime.gate.acquire(False)
    try:
        assert api.get('/api/recommendations',headers=headers).status_code==503
    finally:
        runtime.gate.release(); runtime.gate.release()
    for _ in range(20):
        limited=api.post('/api/auth/login',data={'username':'absent','password':'bad'})
    assert limited.status_code==429

def test_openapi_documents_endpoints(api):
    spec=api.get('/openapi.json').json()
    assert '/api/demo/compare-profiles' in spec['paths']
    assert len(spec['paths'])>=30
    assert 'OAuth2PasswordBearer' in spec['components']['securitySchemes']
    assert api.get('/docs').status_code==200

def test_unmigrated_database_returns_readiness_error(api,tmp_path):
    settings=api.app.state.settings.model_copy(update={'database_url':f'sqlite:///{(tmp_path/"empty.db").as_posix()}'})
    with TestClient(create_app(settings)) as client:
        assert client.get('/api/health').status_code==503
        assert not client.get('/api/health').json()['database_ready']
        assert client.get('/api/movies').status_code==503

def test_streamed_body_cannot_bypass_content_length_limit(api):
    def chunks():
        yield b'x'*65536
        yield b'x'*65536
        yield b'x'
    result=api.post('/api/demo/compare-profiles',content=chunks(),headers={'Content-Type':'application/json'})
    assert result.status_code==413,result.text

def test_nonfinite_json_ratings_are_rejected_without_echoing_inputs(api,account):
    headers,_=account
    for value in ['NaN','Infinity','-Infinity']:
        response=api.post('/api/ratings',content='{"movie_id":1,"rating":'+value+'}',
            headers=headers|{'Content-Type':'application/json'})
        assert response.status_code==422,response.text
        assert all('input' not in error for error in response.json()['detail'])
    response=api.post('/api/auth/register',json={'username':'x','email':'bad','password':'secret'})
    assert response.status_code==422
    assert 'secret' not in response.text

def test_registry_exposes_actual_saved_mlp_architecture(api):
    item=next(row for row in api.get('/api/ml/models').json()['models'] if row['name']=='mlp')
    weights=api.app.state.ml.recommender.models['mlp'][-1].coefs_
    assert item['architecture']==[weights[0].shape[0]]+[layer.shape[1] for layer in weights]
