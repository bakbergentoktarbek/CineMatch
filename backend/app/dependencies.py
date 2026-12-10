from typing import Annotated
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from .models import User
from .security import decode_token

oauth2 = OAuth2PasswordBearer(tokenUrl='/api/auth/login')

def get_db(request: Request):
    if not request.app.state.database_ready:
        raise HTTPException(503, 'Database schema unavailable; run python -m backend.setup_local')
    with request.app.state.sessions() as session:
        yield session

def get_ml(request: Request):
    runtime = request.app.state.ml
    if not runtime.ready:
        raise HTTPException(503, {'code':'ml_unavailable', 'reason':runtime.error})
    return runtime

def current_user(request: Request, token: Annotated[str, Depends(oauth2)], db: Annotated[Session, Depends(get_db)]):
    unauthorized = HTTPException(401, 'Invalid or expired access token', headers={'WWW-Authenticate':'Bearer'})
    try:
        claims = decode_token(token, request.app.state.settings)
        user_id = int(claims['sub'])
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user

DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]
ML = Annotated[object, Depends(get_ml)]
