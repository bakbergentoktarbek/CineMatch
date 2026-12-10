from sqlalchemy import select, func, or_, literal
from ..models import Movie
from ..schemas import MoviePage
from ..repositories.movies import get_movie, get_movies

SORTS = {'rating':Movie.historical_rating.desc(), 'popularity':Movie.historical_rating_count.desc(),
         'title':Movie.title.asc(), 'year':Movie.release_year.desc()}

def available_genres(db):
    return sorted({g for value in db.scalars(select(Movie.genres).distinct()) for g in value.split('|') if g != '(no genres listed)'})

def movie_page(db, page, page_size, search=None, genres=None, year=None, sort='rating'):
    query = select(Movie)
    if search:
        # Escape LIKE metacharacters; never interpolate input into SQL.
        query = query.where(or_(Movie.title.icontains(search, autoescape=True),
                               Movie.tmdb_search_text.contains(search.casefold(),autoescape=True)))
    if genres:
        padded = literal('|') + Movie.genres + literal('|')
        query = query.where(or_(*(padded.contains(f'|{g}|', autoescape=True) for g in genres)))
    if year is not None:
        query = query.where(Movie.release_year == year)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = list(db.scalars(query.order_by(SORTS[sort],Movie.movie_id).offset((page-1)*page_size).limit(page_size)))
    return MoviePage(items=items, total=total, page=page, page_size=page_size)

def similar(db, runtime, movie_id, limit):
    get_movie(db,movie_id)
    import numpy as np
    with runtime.inference() as rec:
        idx = rec.builder.lookup.get(movie_id)
        if idx is None:
            return []
        cosine = runtime.content @ runtime.content[idx]
        ids = rec.builder.movies.movieId.to_numpy()
        order = np.lexsort((ids,-cosine))
        # Database and snapshot can be checked independently; only return imported movies.
        selected = [int(ids[i]) for i in order if int(ids[i]) != movie_id][:limit]
        movies = get_movies(db,selected)
        return [{'movie':movies[mid], 'cosine_similarity':float(np.clip(cosine[rec.builder.lookup[mid]],-1,1))}
                for mid in selected if mid in movies]
