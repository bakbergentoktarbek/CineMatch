"""Idempotent catalog upsert. Uses snapshot sums/counts, never ratings.csv."""
import csv
import re
from pathlib import Path
from sqlalchemy import select, func
from sqlalchemy.dialects.sqlite import insert
from .app.config import Settings
from .app.database import make_engine, make_sessions
from .app.models import Movie
from .app.services.ml_runtime import MLRuntime

def import_catalog(db,builder,raw_dir):
    with (Path(raw_dir)/'links.csv').open(encoding='utf-8',newline='') as file:
        links={int(r['movieId']):r for r in csv.DictReader(file)}
    values=[]
    for i,row in enumerate(builder.movies.itertuples(index=False)):
        link=links.get(int(row.movieId),{})
        count=int(builder.movie_count[i])
        match=re.search(r'\((\d{4})\)\s*$',row.title)
        values.append({'movie_id':int(row.movieId),'title':row.title,'release_year':int(match.group(1)) if match else None,
            'genres':row.genres,'imdb_id':link.get('imdbId') or None,'tmdb_id':int(float(link['tmdbId'])) if link.get('tmdbId') else None,
            'historical_rating':float(builder.movie_sum[i]/count) if count else None,'historical_rating_count':count})
    # Keep SQLite bound parameters below the older 999-variable limit; preserve optional TMDB fields.
    columns=list(values[0]) if values else []
    for start in range(0,len(values),80):
        stmt=insert(Movie).values(values[start:start+80])
        stmt=stmt.on_conflict_do_update(index_elements=['movie_id'],set_={k:getattr(stmt.excluded,k) for k in columns if k!='movie_id'})
        db.execute(stmt)
    db.commit()
    return {'imported_snapshot_movies':len(values),'total_movies':db.scalar(select(func.count()).select_from(Movie)),
            'statistics_source':'models/features.joblib (train+validation history before original test boundary); no test ratings'}

def main():
    settings=Settings()
    runtime=MLRuntime(settings); runtime.load()
    if not runtime.ready:
        raise RuntimeError(runtime.error)
    engine=make_engine(settings.database_url)
    try:
        with make_sessions(engine)() as db:
            print(import_catalog(db,runtime.recommender.builder,settings.raw_dir))
    finally:
        engine.dispose()

if __name__=='__main__':
    main()
