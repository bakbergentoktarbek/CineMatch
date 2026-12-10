from fastapi import HTTPException
from sqlalchemy import select
from ..models import Movie

def get_movie(db, movie_id):
    movie = db.get(Movie, movie_id)
    if movie is None:
        raise HTTPException(404, 'Movie not found')
    return movie

def get_movies(db, ids):
    if not ids:
        return {}
    result={}
    ids=list(ids)
    for start in range(0,len(ids),500):
        result.update({m.movie_id:m for m in db.scalars(select(Movie).where(Movie.movie_id.in_(ids[start:start+500])))})
    return result
