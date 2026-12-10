from fastapi import HTTPException
from ..schemas import DemoResponse, DemoProfileOut, MovieOut
from ..repositories.movies import get_movies
from .recommendation_service import response_from_frame

def compare_profiles(db,runtime,payload):
    with runtime.inference() as rec:
        profiles=[payload.first,payload.second]
        histories=[[(r.movie_id,r.rating) for r in p.history] for p in profiles]
        frames=[]; baselines=[]; used=[]
        for p,h in zip(profiles,histories):
            ids={m for m,_ in h}
            if ids-set(rec.builder.lookup) or len(get_movies(db,list(ids)))!=len(ids):
                raise HTTPException(404,'Demo history contains an unknown movie ID')
            try:
                rec.validate_history(h); rec.validate_genres(p.preferred_genres)
            except ValueError as exc:
                raise HTTPException(422,str(exc))
            frame,method=rec.score_candidates(h,p.model,p.preferred_genres)
            baseline,_=rec.score_candidates(h,'popularity',p.preferred_genres)
            frames.append(frame); baselines.append(baseline); used.append(method)
        # Same candidate IDs for BOTH users and ALL three ranking procedures.
        common=set(frames[0].movieId)&set(frames[1].movieId)
        for p in profiles:
            if p.preferred_genres:
                common &= set(rec.builder.movies.loc[rec.builder.movies.genres.apply(
                    lambda value:bool(set(value.split('|'))&set(p.preferred_genres))),'movieId'])
        movies=get_movies(db,list(common))
        if len(movies)!=len(common):
            raise HTTPException(503,'Import the complete ML catalog before running the demo')
        outputs=[]
        for p,h,frame,baseline,method in zip(profiles,histories,frames,baselines,used):
            recommendations=response_from_frame(db,rec,h,p.preferred_genres,p.model,
                frame[frame.movieId.isin(common)],method,10)
            popularity=response_from_frame(db,rec,h,p.preferred_genres,'popularity',
                baseline[baseline.movieId.isin(common)],'popularity',10)
            ordinary=sorted(movies.values(),key=lambda m:(-(m.historical_rating or 0),-m.historical_rating_count,m.movie_id))[:10]
            outputs.append(DemoProfileOut(preference_profile=rec.preference_profile(h),recommendations=recommendations,
                popularity=popularity,genre_filter=[MovieOut.model_validate(m) for m in ordinary],eligible_candidate_count=len(common)))
        ids=[{r.movie.movie_id for r in p.recommendations.items} for p in outputs]
        return DemoResponse(first=outputs[0],second=outputs[1],shared_top10=len(ids[0]&ids[1]),common_candidate_count=len(common),
            protocol='Екі профиль, ML, тегістелген танымалдық және тарихи бағаға негізделген жанрлық сүзгі үшін фильм ID жиыны бірдей: '
                     'тарихи көшірмеде кемінде 5 баға; екі тарихтағы фильмдер алынып тасталады; жанрлық шектеулердің қиылысуы қолданылады. '
                     'Дерекқорға жазылмайды; бағаланбаған фильмдерге ұнау белгісі берілмейді. Тарихы қысқа профильдер танымалдық моделін қолданады.')
