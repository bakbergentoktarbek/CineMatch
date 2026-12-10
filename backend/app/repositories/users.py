from sqlalchemy import select
from ..models import User, UserPreferences, Rating

def find_login(db, identifier):
    return db.scalar(select(User).where((User.email == identifier.lower()) | (User.username == identifier.lower())))

def preferences(db, user_id):
    return db.get(UserPreferences, user_id)

def history(db, user_id):
    return [(row.movie_id, row.rating) for row in db.scalars(
        select(Rating).where(Rating.user_id == user_id).order_by(Rating.created_at, Rating.movie_id))]
