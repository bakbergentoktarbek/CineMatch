from collections import OrderedDict, deque
from threading import Lock
from time import monotonic
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from ..dependencies import DB, CurrentUser
from ..models import User, UserPreferences
from ..schemas import Register, UserOut, TokenOut
from ..security import hash_password, verify_password, create_token, DUMMY_HASH
from ..repositories.users import find_login

router=APIRouter(prefix='/api/auth',tags=['Authentication'])

class AuthLimiter:
    def __init__(self):
        self.entries=OrderedDict(); self.lock=Lock()

    def check(self,request,action,limit):
        key=(request.client.host if request.client else 'unknown',action)
        now=monotonic()
        with self.lock:
            events=self.entries.setdefault(key,deque())
            self.entries.move_to_end(key)
            while events and events[0]<now-60:
                events.popleft()
            if len(events)>=limit:
                raise HTTPException(429,'Too many authentication attempts; retry in one minute',headers={'Retry-After':'60'})
            events.append(now)
            if len(self.entries)>4096:
                self.entries.popitem(last=False)

@router.post('/register',response_model=UserOut,status_code=201)
def register(body:Register,request:Request,db:DB):
    request.app.state.auth_limiter.check(request,'register',10)
    username=body.username.lower(); email=str(body.email).lower()
    if db.scalar(select(User.id).where(or_(User.username==username,User.email==email))):
        raise HTTPException(409,'Email or username already registered')
    user=User(username=username,email=email,password_hash=hash_password(body.password))
    try:
        db.add(user); db.flush()
        db.add(UserPreferences(user_id=user.id,preferred_genres=[],selected_model='xgboost'))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Email or username already registered')
    return user

@router.post('/login',response_model=TokenOut,summary='Login with username or email (OAuth2 form)')
def login(request:Request,db:DB,form:Annotated[OAuth2PasswordRequestForm,Depends()]):
    request.app.state.auth_limiter.check(request,'login',20)
    if len(form.username)>254 or len(form.password)>128:
        raise HTTPException(422,'Credentials exceed allowed length')
    user=find_login(db,form.username)
    valid=verify_password(form.password,user.password_hash if user else DUMMY_HASH)
    if not user or not valid:
        raise HTTPException(401,'Incorrect username/email or password',headers={'WWW-Authenticate':'Bearer'})
    settings=request.app.state.settings
    return TokenOut(access_token=create_token(user.id,settings),expires_in=settings.access_token_minutes*60)

@router.get('/me',response_model=UserOut)
def me(user:CurrentUser):
    return user
