from sqlalchemy import String, Integer, Float, ForeignKey, UniqueConstraint, CheckConstraint, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base, UTCDateTime, utcnow
from datetime import datetime

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

class Movie(Base):
    __tablename__ = 'movies'
    movie_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String(500), index=True)
    release_year: Mapped[int | None] = mapped_column(Integer, index=True)
    genres: Mapped[str] = mapped_column(String(300))
    tmdb_id: Mapped[int | None] = mapped_column(Integer)
    imdb_id: Mapped[str | None] = mapped_column(String(20))
    historical_rating: Mapped[float | None] = mapped_column(Float, index=True)
    historical_rating_count: Mapped[int] = mapped_column(Integer, default=0, index=True)
    poster_url: Mapped[str | None] = mapped_column(String(1000))
    backdrop_url: Mapped[str | None] = mapped_column(String(1000))
    overview: Mapped[str | None] = mapped_column(String)
    runtime: Mapped[int | None] = mapped_column(Integer)
    cast: Mapped[list[str] | None] = mapped_column(JSON)
    director: Mapped[str | None] = mapped_column(String(300))
    title_ru: Mapped[str | None] = mapped_column(String(500), index=True)
    title_en: Mapped[str | None] = mapped_column(String(500))
    original_title: Mapped[str | None] = mapped_column(String(500), index=True)
    release_date: Mapped[str | None] = mapped_column(String(10))
    overview_language: Mapped[str | None] = mapped_column(String(10))
    tmdb_locale_version: Mapped[int | None] = mapped_column(Integer)
    tmdb_search_text: Mapped[str | None] = mapped_column(String)
    tmdb_status: Mapped[str | None] = mapped_column(String(30), index=True)
    tmdb_updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    tmdb_retry_after: Mapped[datetime | None] = mapped_column(UTCDateTime())
    tmdb_last_error: Mapped[str | None] = mapped_column(String(50))
    __table_args__ = (CheckConstraint('historical_rating_count >= 0'),)

class Rating(Base):
    __tablename__ = 'ratings'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.movie_id', ondelete='CASCADE'), index=True)
    rating: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, onupdate=utcnow)
    __table_args__ = (UniqueConstraint('user_id', 'movie_id', name='uq_rating_user_movie'),
        CheckConstraint('rating >= 0.5 AND rating <= 5 AND rating * 2 = CAST(rating * 2 AS INTEGER)', name='ck_rating_step'),
        Index('ix_ratings_user_updated', 'user_id', 'updated_at'))

class Favorite(Base):
    __tablename__ = 'favorites'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.movie_id', ondelete='CASCADE'), primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

class Watchlist(Base):
    __tablename__ = 'watchlist'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey('movies.movie_id', ondelete='CASCADE'), primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

class UserPreferences(Base):
    __tablename__ = 'user_preferences'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    preferred_genres: Mapped[list[str]] = mapped_column(JSON, default=list)
    selected_model: Mapped[str] = mapped_column(String(30), default='xgboost')
    __table_args__ = (CheckConstraint("selected_model IN ('popularity','content','linear','ridge','mlp','xgboost')", name='ck_preference_model'),)
