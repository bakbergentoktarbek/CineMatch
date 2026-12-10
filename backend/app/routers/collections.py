"""Shared ownership-safe CRUD for favorites and watchlist."""
from fastapi import APIRouter, HTTPException, Query, Path, Response, Request
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from ..dependencies import DB, CurrentUser
from ..schemas import CollectionPage, CollectionItem
from ..models import Movie
from ..repositories.movies import get_movie

def collection_router(path,model):
    router=APIRouter(prefix=f'/api/{path}',tags=[path.capitalize()])

    @router.get('',response_model=CollectionPage)
    def listing(request:Request,db:DB,user:CurrentUser,page:int=Query(1,ge=1,le=100000),page_size:int=Query(20,ge=1,le=100)):
        total=db.scalar(select(func.count()).select_from(model).where(model.user_id==user.id))
        rows=db.execute(select(model,Movie).join(Movie,Movie.movie_id==model.movie_id).where(model.user_id==user.id)
            .order_by(model.created_at.desc(),model.movie_id).offset((page-1)*page_size).limit(page_size)).all()
        result=CollectionPage(items=[CollectionItem(movie=m,created_at=r.created_at) for r,m in rows],total=total,page=page,page_size=page_size)
        request.app.state.tmdb.decorate([item.movie for item in result.items])
        return result

    @router.post('/{movie_id}',response_model=CollectionItem,status_code=201)
    def add(db:DB,user:CurrentUser,movie_id:int=Path(gt=0)):
        movie=get_movie(db,movie_id)
        row=model(user_id=user.id,movie_id=movie_id)
        try:
            db.add(row); db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409,f'Movie already in {path}')
        return CollectionItem(movie=movie,created_at=row.created_at)

    @router.delete('/{movie_id}',status_code=204)
    def delete(db:DB,user:CurrentUser,movie_id:int=Path(gt=0)):
        row=db.get(model,(user.id,movie_id))
        if row is None:
            raise HTTPException(404,f'Movie not in current user {path}')
        db.delete(row); db.commit()
        return Response(status_code=204)
    return router
