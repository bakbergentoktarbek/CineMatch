from datetime import datetime
from typing import Annotated, Literal, Any
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

ModelName = Literal['popularity', 'content', 'linear', 'ridge', 'mlp', 'xgboost']
RatingValue = Annotated[float, Field(ge=.5, le=5, multiple_of=.5, allow_inf_nan=False, strict=True)]
MovieID = Annotated[int, Field(gt=0, strict=True)]

class Input(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Register(Input):
    username: str = Field(min_length=3, max_length=40, pattern=r'^[a-zA-Z0-9_]+$')
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=10, max_length=128)

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str
    created_at: datetime

class TokenOut(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    expires_in: int

class MovieOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    movie_id: int
    title: str
    release_year: int | None
    genres: list[str]
    tmdb_id: int | None
    imdb_id: str | None
    historical_rating: float | None
    historical_rating_count: int
    poster_url: str | None
    backdrop_url: str | None
    overview: str | None
    runtime: int | None
    cast: list[str] | None
    director: str | None
    title_ru: str | None = None
    title_en: str | None = None
    original_title: str | None = None
    release_date: str | None = None
    overview_language: str | None = None
    tmdb_status: str | None = None
    tmdb_updated_at: datetime | None = None

    @field_validator('genres', mode='before')
    @classmethod
    def split_genres(cls, value):
        return value.split('|') if isinstance(value, str) else value

class MoviePage(BaseModel):
    items: list[MovieOut]
    total: int
    page: int
    page_size: int

class SimilarMovie(BaseModel):
    movie: MovieOut
    cosine_similarity: float

class Rate(Input):
    movie_id: MovieID
    rating: RatingValue

class UpdateRating(Input):
    rating: RatingValue

class RatingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    movie_id: int
    rating: float
    created_at: datetime
    updated_at: datetime

class RatingPage(BaseModel):
    items: list[RatingOut]
    total: int
    page: int
    page_size: int

class Preferences(Input):
    preferred_genres: list[str] = Field(default_factory=list, max_length=20)
    selected_model: ModelName = 'xgboost'

    @field_validator('preferred_genres')
    @classmethod
    def deduplicate(cls, value):
        return sorted(set(value))

class PredictionOut(BaseModel):
    movie: MovieOut
    rank: int | None = None
    predicted_rating: float
    raw_predicted_rating: float
    requested_model: ModelName
    used_method: ModelName
    cold_start: bool
    explanation: str
    explanation_type: str = 'descriptive_context'

class RecommendationResponse(BaseModel):
    requested_model: ModelName
    used_method: ModelName
    cold_start: bool
    rating_count: int
    items: list[PredictionOut]

class CollectionItem(BaseModel):
    movie: MovieOut
    created_at: datetime

class CollectionPage(BaseModel):
    items: list[CollectionItem]
    total: int
    page: int
    page_size: int

class DemoProfile(Input):
    preferred_genres: list[str] = Field(default_factory=list, max_length=20)
    history: list[Rate] = Field(default_factory=list, max_length=200)
    model: ModelName = 'xgboost'

    @model_validator(mode='after')
    def unique_movies(self):
        if len({r.movie_id for r in self.history}) != len(self.history):
            raise ValueError('A profile cannot contain duplicate movie IDs')
        return self

class DemoRequest(Input):
    first: DemoProfile
    second: DemoProfile

class DemoProfileOut(BaseModel):
    preference_profile: dict
    recommendations: RecommendationResponse
    popularity: RecommendationResponse
    genre_filter: list[MovieOut]
    eligible_candidate_count: int

class DemoResponse(BaseModel):
    first: DemoProfileOut
    second: DemoProfileOut
    shared_top10: int
    common_candidate_count: int
    protocol: str

class HealthOut(BaseModel):
    status: str
    database_ready: bool
    catalog_ready: bool
    ml_ready: bool
    available_models: list[str]
    issues: list[str]

class PreferenceProfile(BaseModel):
    rating_count: int
    mean_rating: float | None
    genre_means: dict[str,float]

class ProfileOut(BaseModel):
    user_id: int
    username: str
    preferred_genres: list[str]
    selected_model: ModelName
    preference_profile: PreferenceProfile
    ratings: list[Rate]

class StatisticsOut(BaseModel):
    rating_count: int
    mean_rating: float | None
    rating_distribution: dict[float,int]
    favorites_count: int
    watchlist_count: int

class AnalyticsOut(BaseModel):
    available: bool
    data: dict[str,Any] | list[Any] | None
    limitations: list[str]
    unavailable_reason: str | None

class ModelInfo(BaseModel):
    name: ModelName
    loaded: bool
    metrics: dict[str,Any] | None
    catalog_list_properties: dict[str,Any] | None
    architecture: list[int] | None = None

class ModelRegistryOut(BaseModel):
    default_model: ModelName
    ml_ready: bool
    models: list[ModelInfo]
    limitations: list[str]
