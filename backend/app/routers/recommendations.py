from fastapi import APIRouter, Query, Path, Request, HTTPException
from ..dependencies import DB, CurrentUser, ML
from ..schemas import ModelName, RecommendationResponse, PredictionOut
from ..repositories.users import history,preferences
from ..services.recommendation_service import for_user,recommend_profile,predict_movie
from ml.estimators import MODEL_NAMES

router=APIRouter(prefix='/api/recommendations',tags=['Recommendations'])

def check_top(request,top_n):
    if top_n>request.app.state.settings.max_top_n:
        raise HTTPException(422,f'Top-N cannot exceed {request.app.state.settings.max_top_n}')

@router.get('',response_model=RecommendationResponse)
def recommendations(request:Request,db:DB,user:CurrentUser,ml:ML,
                    model:ModelName|None=None,top_n:int=Query(10,ge=1,le=100)):
    check_top(request,top_n)
    result=for_user(db,user.id,ml,model,top_n)
    request.app.state.tmdb.decorate([r.movie for r in result.items])
    return result

@router.get('/compare',response_model=dict[ModelName,RecommendationResponse])
def compare(request:Request,db:DB,user:CurrentUser,ml:ML,top_n:int=Query(10,ge=1,le=100)):
    check_top(request,top_n)
    h=history(db,user.id); prefs=preferences(db,user.id)
    with ml.inference() as rec:
        result={name:recommend_profile(db,rec,h,prefs.preferred_genres,name,top_n) for name in MODEL_NAMES}
    request.app.state.tmdb.decorate([r.movie for v in result.values() for r in v.items])
    return result

@router.get('/predict/{movie_id}',response_model=PredictionOut)
def prediction(request:Request,db:DB,user:CurrentUser,ml:ML,movie_id:int=Path(gt=0),model:ModelName|None=None):
    result=predict_movie(db,user.id,ml,movie_id,model)
    request.app.state.tmdb.decorate([result.movie])
    return result
