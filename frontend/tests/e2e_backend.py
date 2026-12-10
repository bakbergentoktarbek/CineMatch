"""Serve a disposable, real SQLite/FastAPI instance for browser tests."""
from pathlib import Path
import os
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from backend.app.config import Settings
from backend.app.main import create_app
from backend.app.database import make_engine,make_sessions
from backend.setup_local import migrate
from backend.import_movies import import_catalog
import joblib
import uvicorn

if __name__=='__main__':
    (ROOT/'.cache').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='frontend-e2e-',dir=ROOT/'.cache') as temp:
        settings=Settings(_env_file=None,database_url=f'sqlite:///{(Path(temp)/"test.db").as_posix()}',
            jwt_secret=os.environ['CINEMATCH_JWT_SECRET'],tmdb_access_token='',cors_origins=['http://127.0.0.1:5174'])
        migrate(settings.database_url)
        engine=make_engine(settings.database_url)
        with make_sessions(engine)() as db:
            import_catalog(db,joblib.load(settings.model_dir/'features.joblib'),settings.raw_dir)
        engine.dispose()
        uvicorn.run(create_app(settings),host='127.0.0.1',port=18000,access_log=False)
