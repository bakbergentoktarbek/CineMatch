from fastapi import APIRouter, HTTPException, Query, Path, Response
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from ..dependencies import DB, CurrentUser
from ..models import Rating
from ..schemas import Rate, UpdateRating, RatingOut, RatingPage
from ..repositories.movies import get_movie
from ..database import utcnow

router=APIRouter(prefix='/api/ratings',tags=['Ratings'])

@router.get('',response_model=RatingPage)
def ratings(db:DB,user:CurrentUser,page:int=Query(1,ge=1,le=100000),page_size:int=Query(20,ge=1,le=100)):
    query=select(Rating).where(Rating.user_id==user.id)
    total=db.scalar(select(func.count()).select_from(query.subquery()))
    items=list(db.scalars(query.order_by(Rating.updated_at.desc(),Rating.movie_id).offset((page-1)*page_size).limit(page_size)))
    return RatingPage(items=items,total=total,page=page,page_size=page_size)

@router.post('',response_model=RatingOut,status_code=201)
def add(body:Rate,db:DB,user:CurrentUser):
    get_movie(db,body.movie_id)
    row=Rating(user_id=user.id,movie_id=body.movie_id,rating=body.rating)
    try:
        db.add(row); db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Movie already rated; use PUT to update it')
    return row

@router.put('/{movie_id}',response_model=RatingOut)
def update(body:UpdateRating,db:DB,user:CurrentUser,movie_id:int=Path(gt=0)):
    row=db.scalar(select(Rating).where(Rating.user_id==user.id,Rating.movie_id==movie_id))
    if row is None:
        raise HTTPException(404,'Rating not found for the current user')
    row.rating=body.rating; row.updated_at=utcnow(); db.commit()
    return row

@router.delete('/{movie_id}',status_code=204)
def delete(db:DB,user:CurrentUser,movie_id:int=Path(gt=0)):
    row=db.scalar(select(Rating).where(Rating.user_id==user.id,Rating.movie_id==movie_id))
    if row is None:
        raise HTTPException(404,'Rating not found for the current user')
    db.delete(row); db.commit()
    return Response(status_code=204)
