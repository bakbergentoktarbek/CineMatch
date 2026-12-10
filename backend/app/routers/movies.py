from typing import Literal, Annotated
from fastapi import APIRouter, Query, Path, Request
from ..dependencies import DB, ML
from ..schemas import MoviePage, MovieOut, SimilarMovie
from ..services.movie_service import movie_page, available_genres, similar
from ..repositories.movies import get_movie

router=APIRouter(prefix='/api/movies',tags=['Movies'])

@router.get('',response_model=MoviePage)
def catalog(request:Request,db:DB,page:int=Query(1,ge=1,le=100000),page_size:int=Query(20,ge=1,le=100),
            search:str|None=Query(None,max_length=200),genres:Annotated[list[str]|None,Query(max_length=20)]=None,
            year:int|None=Query(None,ge=1870,le=2100),sort:Literal['rating','popularity','title','year']='rating'):
    result=movie_page(db,page,page_size,search,genres,year,sort)
    request.app.state.tmdb.decorate(result.items)
    return result

@router.get('/genres',response_model=list[str])
def genres(db:DB):
    return available_genres(db)

@router.get('/search',response_model=MoviePage)
def search(request:Request,db:DB,q:str=Query(min_length=1,max_length=200),page:int=Query(1,ge=1,le=100000),page_size:int=Query(20,ge=1,le=100)):
    result=movie_page(db,page,page_size,search=q)
    request.app.state.tmdb.decorate(result.items)
    return result

@router.get('/popular',response_model=MoviePage)
def popular(request:Request,db:DB,page:int=Query(1,ge=1,le=100000),page_size:int=Query(20,ge=1,le=100)):
    result=movie_page(db,page,page_size,sort='popularity')
    request.app.state.tmdb.decorate(result.items)
    return result

@router.get('/{movie_id}',response_model=MovieOut)
def detail(request:Request,db:DB,movie_id:int=Path(gt=0)):
    movie=MovieOut.model_validate(get_movie(db,movie_id))
    request.app.state.tmdb.decorate([movie])
    return movie

@router.get('/{movie_id}/similar',response_model=list[SimilarMovie])
def neighbors(request:Request,db:DB,ml:ML,movie_id:int=Path(gt=0),limit:int=Query(10,ge=1,le=50)):
    result=[SimilarMovie.model_validate(item) for item in similar(db,ml,movie_id,limit)]
    request.app.state.tmdb.decorate([r.movie for r in result])
    return result
