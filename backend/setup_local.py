"""Create a local secret once, apply migrations, then import the existing ML catalog."""
import secrets
from alembic.config import Config
from alembic import command
from .app.config import ROOT,Settings

def migrate(url=None):
    config=Config(str(ROOT/'alembic.ini'))
    if url:
        config.attributes['database_url']=url
    command.upgrade(config,'head')

def main():
    env=ROOT/'.env'
    if not env.exists():
        # Exclusive creation prevents overwriting an existing secret.
        with env.open('x',encoding='utf-8') as stream:
            stream.write('CINEMATCH_JWT_SECRET='+secrets.token_urlsafe(48)+'\n')
        print('Created local .env (secret not displayed)')
    settings=Settings()
    (ROOT/'data').mkdir(exist_ok=True)
    migrate(settings.database_url)
    from .import_movies import main as import_main
    import_main()
    print('Backend ready. Run: python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000')

if __name__=='__main__':
    main()
