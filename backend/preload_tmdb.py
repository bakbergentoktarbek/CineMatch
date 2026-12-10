"""Sequential, paced preload of at most 500 popular MovieLens/TMDB mappings."""
import argparse
from collections import Counter
import json
from sqlalchemy import select
from .app.config import Settings,ROOT
from .app.database import make_engine,make_sessions
from .app.models import Movie
from .app.services.tmdb_service import TMDBService

def preload(settings,limit=400,service=None):
    if not 1<=limit<=500:
        raise ValueError('limit must be 1..500')
    engine=make_engine(settings.database_url); sessions=make_sessions(engine)
    tmdb=service or TMDBService(settings,sessions)
    counts=Counter(); stopped=None
    try:
        if not tmdb.configured:
            return {'configured':False,'requested_limit':limit,'updated':0,'requests':0,'stop_reason':'token_missing',
                    'instruction':'Add TMDB_ACCESS_TOKEN to CineMatch/.env and restart Backend. No live requests were performed.'}
        with sessions() as db:
            ids=list(db.scalars(select(Movie.movie_id).where(Movie.tmdb_id.is_not(None))
                .order_by(Movie.historical_rating_count.desc(),Movie.movie_id).limit(limit)))
        start_requests=tmdb.requests
        for mid in ids:
            result=tmdb.enrich(mid); counts[result]+=1
            if result in ['rate_limited','authentication_failed','network_or_tls_error','timeout','upstream_error','deferred']:
                stopped=result; break
        return {'configured':True,'requested_limit':limit,'selected_movies':len(ids),'updated':counts['updated'],
                'outcomes':dict(counts),'requests':tmdb.requests-start_requests,'stop_reason':stopped,
                'tls_verification':True}
    finally:
        if service is None:
            tmdb.close()
        engine.dispose()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit',type=int,default=400)
    args=parser.parse_args()
    if not 1<=args.limit<=500:
        parser.error('--limit must be 1..500 (default 400)')
    result=preload(Settings(),args.limit)
    (ROOT/'reports'/'tmdb_preload.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
