from fastapi import APIRouter, HTTPException
from ..dependencies import DB, CurrentUser, ML
from ..schemas import Preferences,ProfileOut,StatisticsOut
from ..repositories.users import preferences
from ..services.profile_service import profile,statistics
from ..services.movie_service import available_genres

router=APIRouter(prefix='/api/users/me',tags=['User profile'])

@router.get('/profile',response_model=ProfileOut)
def get_profile(db:DB,user:CurrentUser,ml:ML):
    return profile(db,user,ml)

@router.get('/preferences',response_model=Preferences)
def get_preferences(db:DB,user:CurrentUser):
    value=preferences(db,user.id)
    return Preferences(preferred_genres=value.preferred_genres,selected_model=value.selected_model)

@router.put('/preferences',response_model=Preferences)
def update_preferences(body:Preferences,db:DB,user:CurrentUser):
    if set(body.preferred_genres)-set(available_genres(db)):
        raise HTTPException(422,'Unknown preferred genre')
    value=preferences(db,user.id)
    value.preferred_genres=body.preferred_genres; value.selected_model=body.selected_model
    db.commit()
    return body

@router.get('/statistics',response_model=StatisticsOut)
def get_statistics(db:DB,user:CurrentUser):
    return statistics(db,user.id)
