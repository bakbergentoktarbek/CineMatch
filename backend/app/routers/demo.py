from fastapi import APIRouter, Request
from ..dependencies import DB, ML
from ..schemas import DemoRequest,DemoResponse
from ..services.demo_service import compare_profiles

router=APIRouter(prefix='/api/demo',tags=['ML demo'])

@router.post('/compare-profiles',response_model=DemoResponse)
def compare(body:DemoRequest,request:Request,db:DB,ml:ML):
    result=compare_profiles(db,ml,body)
    movies=[]
    for profile in [result.first,result.second]:
        movies.extend(item.movie for item in profile.recommendations.items)
        movies.extend(item.movie for item in profile.popularity.items)
        movies.extend(profile.genre_filter)
    request.app.state.tmdb.decorate(movies)
    return result
