from sqlalchemy import select, func
from ..models import Rating, Favorite, Watchlist
from ..repositories.users import history, preferences

def profile(db, user, runtime):
    h = history(db,user.id)
    prefs = preferences(db,user.id)
    with runtime.inference() as rec:
        summary = rec.preference_profile(h)
    return {'user_id':user.id, 'username':user.username, 'preferred_genres':prefs.preferred_genres,
            'selected_model':prefs.selected_model, 'preference_profile':summary,
            'ratings':[{'movie_id':m,'rating':r} for m,r in h]}

def statistics(db,user_id):
    count, average = db.execute(select(func.count(Rating.id),func.avg(Rating.rating)).where(Rating.user_id==user_id)).one()
    distribution = dict(db.execute(select(Rating.rating,func.count()).where(Rating.user_id==user_id).group_by(Rating.rating)).all())
    return {'rating_count':count, 'mean_rating':average, 'rating_distribution':distribution,
            'favorites_count':db.scalar(select(func.count()).select_from(Favorite).where(Favorite.user_id==user_id)),
            'watchlist_count':db.scalar(select(func.count()).select_from(Watchlist).where(Watchlist.user_id==user_id))}
