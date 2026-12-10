"""Adapt real ML output to API schemas, without duplicating the recommender."""
import numpy as np
from fastapi import HTTPException
from ..repositories.users import history, preferences
from ..repositories.movies import get_movie, get_movies
from ..schemas import PredictionOut, RecommendationResponse
from .localization import genre_list

def explain(rec, h, genres, movie, used, cold):
    if cold:
        overlap = sorted(set(genres) & set(movie.genres.split('|')))
        scope = f"Таңдалған жанрлар: {genre_list(overlap)}. " if overlap else ''
        return scope + 'Бағалау тарихы қысқа: фильмнің танымалдығы мен тегістелген тарихи бағасы қолданылады.'
    if used == 'popularity':
        return 'Фильмнің тегістелген тарихи бағасы; жеке белгілер қолданылмайды.'
    if used == 'content':
        return ('Жанрлар мен тегтер профилінің cosine similarity мәні '
                'user_mean + 0.8×genre_cosine + 0.2×tag_cosine эвристикасымен түрлендірілді; '
                'бұл сәйкестік ықтималдығы емес, калибрленбеген рейтинг.')
    means = rec.preference_profile(h)['genre_means']
    supported = sorted(g for g in movie.genres.split('|') if g in means)
    context = f"Тарихта мына жанрлардың бағалары бар: {genre_list(supported)}. " if supported else 'Пайдаланушы тарихы белгілерде ескерілген. '
    return context + 'Болжам сақталған модельден алынды; жанрлар сипаттамасы оның шешімінің нақты түсіндірмесі емес.'

def response_from_frame(db, rec, h, genres, requested, frame, used, top_n):
    frame = frame.sort_values(['predicted_rating','movieId'],ascending=[False,True]).head(top_n) if len(frame) else frame
    movies = get_movies(db,frame.movieId.astype(int).tolist()) if len(frame) else {}
    if len(movies) != len(frame):
        raise HTTPException(503, 'Catalog is not synchronized with ML snapshot; run python -m backend.import_movies')
    items=[]
    cold=len(h)<5
    for rank,row in enumerate(frame.itertuples(index=False),1):
        movie=movies[int(row.movieId)]
        items.append(PredictionOut(movie=movie,rank=rank,predicted_rating=float(row.predicted_rating),
            raw_predicted_rating=float(row.raw_predicted_rating),requested_model=requested,used_method=used,
            cold_start=cold,explanation=explain(rec,h,genres,movie,used,cold)))
    return RecommendationResponse(requested_model=requested,used_method=used,cold_start=cold,rating_count=len(h),items=items)

def recommend_profile(db, rec, h, genres, model, top_n):
    frame,used=rec.score_candidates(h,model,genres)
    return response_from_frame(db,rec,h,genres,model,frame,used,top_n)

def for_user(db,user_id,runtime,model,top_n):
    h=history(db,user_id); prefs=preferences(db,user_id)
    requested=model or prefs.selected_model
    with runtime.inference() as rec:
        return recommend_profile(db,rec,h,prefs.preferred_genres,requested,top_n)

def predict_movie(db,user_id,runtime,movie_id,model):
    movie=get_movie(db,movie_id)
    h=history(db,user_id); prefs=preferences(db,user_id)
    if movie_id in {mid for mid,_ in h}:
        raise HTTPException(409,'Movie already rated; delete its rating before requesting an unseen-movie prediction')
    requested=model or prefs.selected_model
    used=requested if len(h)>=5 else 'popularity'
    with runtime.inference() as rec:
        if movie_id not in rec.builder.lookup:
            raise HTTPException(404,'Movie not present in the ML snapshot')
        features=rec.builder.features([movie_id],rec.builder.profile_from_history(h))
        raw=float(rec.models[used].predict(features)[0])
        if not np.isfinite(raw):
            raise RuntimeError('Nonfinite model prediction')
        return PredictionOut(movie=movie,predicted_rating=float(np.clip(raw,.5,5)),raw_predicted_rating=raw,
            requested_model=requested,used_method=used,cold_start=len(h)<5,
            explanation=explain(rec,h,prefs.preferred_genres,movie,used,len(h)<5))
