import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request,HTTPException,Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from sqlalchemy import inspect,select,func,text
from threadpoolctl import threadpool_limits
from .config import Settings
from .config import ROOT
from alembic.config import Config
from alembic.script import ScriptDirectory
from .services.tmdb_service import TMDBService
from .database import make_engine,make_sessions
from .models import Movie
from .schemas import HealthOut
from .services.ml_runtime import MLRuntime
from .services.analytics_service import AnalyticsService
from .routers import auth,users,movies,ratings,recommendations,favorites,watchlist,analytics,demo

logger=logging.getLogger('cinematch.api')

class BodyLimitMiddleware:
    def __init__(self,app,max_bytes):
        self.app=app; self.max_bytes=max_bytes

    async def __call__(self,scope,receive,send):
        if scope['type']!='http':
            return await self.app(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        if b'content-length' in headers:
            try:
                size=int(headers[b'content-length'])
            except ValueError:
                return await JSONResponse(status_code=400,content={'detail':'Invalid Content-Length'})(scope,receive,send)
            if size<0 or size>self.max_bytes:
                return await JSONResponse(status_code=413,content={'detail':'Request body exceeds limit'})(scope,receive,send)
        received=0
        async def limited_receive():
            nonlocal received
            message=await receive()
            received+=len(message.get('body',b''))
            if received>self.max_bytes:
                raise HTTPException(413,'Request body exceeds limit')
            return message
        return await self.app(scope,limited_receive,send)

def create_app(settings:Settings|None=None):
    settings=settings or Settings()
    @asynccontextmanager
    async def lifespan(app):
        app.state.settings=settings
        app.state.engine=make_engine(settings.database_url)
        app.state.sessions=make_sessions(app.state.engine)
        app.state.database_ready=False
        try:
            tables=set(inspect(app.state.engine).get_table_names())
            app.state.database_ready={'users','movies','ratings','favorites','watchlist','user_preferences','alembic_version'}<=tables
            if app.state.database_ready:
                with app.state.engine.connect() as conn:
                    head=ScriptDirectory.from_config(Config(str(ROOT/'alembic.ini'))).get_current_head()
                    app.state.database_ready=conn.execute(text('SELECT version_num FROM alembic_version')).scalar()==head
        except Exception:
            logger.exception('Database readiness check failed')
        app.state.auth_limiter=auth.AuthLimiter()
        app.state.analytics=AnalyticsService(settings)
        app.state.ml=MLRuntime(settings)
        app.state.tmdb=TMDBService(settings,app.state.sessions)
        if app.state.database_ready:
            app.state.tmdb.start()
        # Process-wide limit; loaded estimators are shared read-only across request threads.
        with threadpool_limits(limits=settings.ml_threads):
            app.state.ml.load()
            try:
                yield
            finally:
                app.state.tmdb.close()
                app.state.engine.dispose()

    app=FastAPI(title='CineMatch API',version='1.0.0',lifespan=lifespan,
        description='Local movie recommendation backend. Real saved ML models; no automatic training. '
        'Login uses an OAuth2 form. Analytics disclose observed-candidate reranking and reused-test limitations.')
    app.add_middleware(BodyLimitMiddleware,max_bytes=settings.max_body_bytes)
    app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origins,allow_credentials=False,
        allow_methods=['GET','POST','PUT','DELETE','OPTIONS'],allow_headers=['Authorization','Content-Type'])
    for router in [auth.router,users.router,movies.router,ratings.router,recommendations.router,
                   favorites.router,watchlist.router,analytics.router,demo.router]:
        app.include_router(router)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request:Request,exc:RequestValidationError):
        # Do not echo passwords/request bodies. NaN/Infinity inputs also cannot be
        # safely embedded in a strict JSON error response as raw input values.
        errors=[{'loc':list(e['loc']),'msg':e['msg'],'type':e['type']} for e in exc.errors()]
        return JSONResponse(status_code=422,content={'detail':errors})

    @app.exception_handler(Exception)
    async def unexpected_error(request:Request,exc:Exception):
        logger.exception('Unhandled error for %s %s',request.method,request.url.path,exc_info=exc)
        return JSONResponse(status_code=500,content={'detail':'Internal server error; inspect server logs'})

    @app.get('/api/health',response_model=HealthOut,responses={503:{'model':HealthOut}},tags=['System'])
    def readiness(request:Request,response:Response):
        db_ready=app.state.database_ready
        catalog_ready=False
        issues=[]
        if db_ready:
            try:
                with app.state.sessions() as db:
                    imported=set(db.scalars(select(Movie.movie_id)))
                    catalog_ready=set(app.state.ml.recommender.builder.lookup)<=imported if app.state.ml.ready else bool(imported)
            except Exception:
                logger.exception('Health database query failed')
                db_ready=False
        if not db_ready:
            issues.append('Database schema unavailable; run python -m backend.setup_local')
        if not catalog_ready:
            issues.append('Movie catalog is not imported completely')
        if not app.state.ml.ready:
            issues.append(app.state.ml.error or 'ML unavailable')
        ready=db_ready and catalog_ready and app.state.ml.ready
        response.status_code=200 if ready else 503
        return HealthOut(status='ok' if ready else 'degraded',database_ready=db_ready,catalog_ready=catalog_ready,
            ml_ready=app.state.ml.ready,available_models=list(app.state.ml.recommender.models) if app.state.ml.ready else [],issues=issues)

    @app.get('/api/tmdb/status',tags=['System'])
    def tmdb_status(request:Request):
        if not app.state.database_ready:
            raise HTTPException(503,'Run database migrations before using TMDB cache')
        return app.state.tmdb.status()
    return app

app=create_app()
