from datetime import datetime,timedelta,timezone
import jwt
import pytest
from sqlalchemy import select,func
from sqlalchemy.exc import IntegrityError
from backend.app.models import User,Rating,Movie
from backend.app.security import verify_password
from backend.import_movies import import_catalog
from .conftest import register_login

def test_auth_password_hash_token_and_duplicates(api,account):
    headers,user=account
    assert api.get('/api/auth/me',headers=headers).json()['id']==user['id']
    assert api.get('/api/auth/me').status_code==401
    assert 'password_hash' not in user and 'password' not in user
    with api.app.state.sessions() as db:
        row=db.get(User,user['id'])
        assert row.password_hash.startswith('$argon2id$')
        assert verify_password('CineMatch-test-password1',row.password_hash)
    for payload in [dict(username='ALICE',email='different@example.org'),dict(username='different',email='ALICE@example.org')]:
        assert api.post('/api/auth/register',json=payload|{'password':'valid-password-12'}).status_code==409
    assert api.post('/api/auth/login',data={'username':'alice','password':'incorrect'}).status_code==401
    assert api.post('/api/auth/login',data={'username':'missing','password':'incorrect'}).status_code==401
    assert api.post('/api/auth/login',data={'username':'ALICE@EXAMPLE.ORG','password':'CineMatch-test-password1'}).status_code==200
    assert api.post('/api/auth/register',json={'username':'x','email':'bad','password':'short'}).status_code==422

def test_expired_and_tampered_token(api,account):
    _,user=account
    now=datetime.now(timezone.utc)
    payload={'sub':str(user['id']),'iat':now-timedelta(hours=2),'exp':now-timedelta(hours=1),'iss':'cinematch','aud':'cinematch-api'}
    token=jwt.encode(payload,api.app.state.settings.jwt_secret.get_secret_value(),algorithm='HS256')
    assert api.get('/api/auth/me',headers={'Authorization':'Bearer '+token}).status_code==401
    payload['exp']=now+timedelta(hours=1)
    token=jwt.encode(payload,'a-different-secret-with-more-than-32-characters',algorithm='HS256')
    assert api.get('/api/auth/me',headers={'Authorization':'Bearer '+token}).status_code==401

def test_catalog_search_filters_pagination_and_null_metadata(api):
    health=api.get('/api/health')
    assert health.status_code==200 and len(health.json()['available_models'])==6
    result=api.get('/api/movies',params={'page':1,'page_size':7,'genres':'Action','year':1995,'sort':'rating'})
    assert result.status_code==200,result.text
    items=result.json()['items']; assert items
    assert all('Action' in m['genres'] and m['release_year']==1995 for m in items)
    assert api.get('/api/movies',params={'page_size':101}).status_code==422
    assert api.get('/api/movies/genres').json()
    search=api.get('/api/movies/search',params={'q':'Toy Story'}).json()
    assert any(m['movie_id']==1 for m in search['items'])
    assert api.get('/api/movies/search',params={'q':"%' OR 1=1 --"}).json()['total']==0
    popular=api.get('/api/movies/popular').json()['items']
    assert popular[0]['historical_rating_count']>=popular[-1]['historical_rating_count']
    movie=api.get('/api/movies/1').json()
    assert movie['title']=='Toy Story (1995)'
    assert all(movie[key] is None for key in ['poster_url','backdrop_url','overview','runtime','cast','director'])
    assert api.get('/api/movies/99999999').status_code==404
    similar=api.get('/api/movies/1/similar',params={'limit':5})
    assert similar.status_code==200,similar.text
    assert len(similar.json())==5
    assert all(row['movie']['movie_id']!=1 and -1<=row['cosine_similarity']<=1 for row in similar.json())

def test_import_is_idempotent_and_uses_snapshot_not_test(api):
    builder=api.app.state.ml.recommender.builder
    with api.app.state.sessions() as db:
        before=db.scalar(select(func.count()).select_from(Movie))
        # Optional metadata must survive repeated catalog updates.
        movie=db.get(Movie,1); movie.overview='test metadata'; db.commit()
        report=import_catalog(db,builder,api.app.state.settings.raw_dir)
        assert report['total_movies']==before==len(builder.movies)
        db.expire_all(); movie=db.get(Movie,1)
        i=builder.lookup[1]
        assert movie.historical_rating==builder.movie_sum[i]/builder.movie_count[i]
        assert movie.historical_rating_count==int(builder.movie_count[i])
        assert movie.overview=='test metadata'
        movie.overview=None; db.commit()

def test_rating_crud_ownership_and_validation(api,account):
    a,_=account; b,other=register_login(api,'bob')
    assert api.post('/api/ratings',json={'movie_id':1,'rating':4.5},headers=a).status_code==201
    assert api.post('/api/ratings',json={'movie_id':1,'rating':5},headers=a).status_code==409
    assert api.get('/api/ratings',headers=b).json()['total']==0
    assert api.put('/api/ratings/1',json={'rating':2.5},headers=b).status_code==404
    assert api.delete('/api/ratings/1',headers=b).status_code==404
    assert api.put('/api/ratings/1',json={'rating':3.5},headers=a).json()['rating']==3.5
    for rating in [.25,0,5.5,3.7,True,'4.0']:
        assert api.post('/api/ratings',json={'movie_id':2,'rating':rating},headers=a).status_code==422
    assert api.post('/api/ratings',json={'movie_id':2,'rating':4,'user_id':other['id']},headers=a).status_code==422
    assert api.post('/api/ratings',json={'movie_id':99999999,'rating':4},headers=a).status_code==404
    assert api.delete('/api/ratings/1',headers=a).status_code==204
    assert api.get('/api/ratings',headers=a).json()['total']==0

@pytest.mark.parametrize('path',['favorites','watchlist'])
def test_collections_ownership_and_duplicates(api,account,path):
    a,_=account; b,_=register_login(api,'bob')
    assert api.post(f'/api/{path}/1',headers=a).status_code==201
    assert api.post(f'/api/{path}/1',headers=a).status_code==409
    assert api.get(f'/api/{path}',headers=a).json()['total']==1
    assert api.get(f'/api/{path}',headers=b).json()['total']==0
    assert api.delete(f'/api/{path}/1',headers=b).status_code==404
    assert api.delete(f'/api/{path}/1',headers=a).status_code==204
    assert api.post(f'/api/{path}/99999999',headers=a).status_code==404

def test_database_constraints_enforce_step_and_foreign_keys(api,account):
    _,user=account
    for movie_id,rating in [(1,3.7),(99999999,4.)]:
        with api.app.state.sessions() as db:
            db.add(Rating(user_id=user['id'],movie_id=movie_id,rating=rating))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
