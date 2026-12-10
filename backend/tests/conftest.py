import secrets
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.models import User
from backend.setup_local import migrate
from backend.import_movies import import_catalog

@pytest.fixture(scope='session')
def api(tmp_path_factory):
    root=tmp_path_factory.mktemp('backend-db')
    settings=Settings(_env_file=None,jwt_secret=secrets.token_urlsafe(48),tmdb_access_token='',database_url=f'sqlite:///{(root/"test.db").as_posix()}')
    migrate(settings.database_url)
    app=create_app(settings)
    with TestClient(app) as client:
        assert app.state.ml.ready,app.state.ml.error
        with app.state.sessions() as db:
            import_catalog(db,app.state.ml.recommender.builder,settings.raw_dir)
        yield client

@pytest.fixture(autouse=True)
def isolated_accounts(api):
    with api.app.state.sessions() as db:
        db.execute(delete(User)); db.commit()
    api.app.state.auth_limiter.entries.clear()

def register_login(client,name='alice'):
    payload={'username':name,'email':name+'@example.org','password':'CineMatch-test-password1'}
    response=client.post('/api/auth/register',json=payload)
    assert response.status_code==201,response.text
    token=client.post('/api/auth/login',data={'username':name,'password':payload['password']})
    assert token.status_code==200,token.text
    return {'Authorization':'Bearer '+token.json()['access_token']},response.json()

@pytest.fixture
def account(api):
    return register_login(api)
