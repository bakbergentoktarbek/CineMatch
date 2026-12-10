from pathlib import Path
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', env_prefix='CINEMATCH_', extra='ignore', populate_by_name=True)
    jwt_secret: SecretStr
    database_url: str = f'sqlite:///{(ROOT / "data" / "cinematch.db").as_posix()}'
    model_dir: Path = ROOT / 'models'
    reports_dir: Path = ROOT / 'reports'
    raw_dir: Path = ROOT / 'data' / 'raw' / 'ml-latest-small'
    access_token_minutes: int = Field(default=60, ge=1, le=1440)
    cors_origins: list[str] = ['http://localhost:5173', 'http://127.0.0.1:5173']
    max_top_n: int = Field(default=50, ge=10, le=100)
    ml_threads: int = Field(default=4, ge=1, le=8)
    ml_concurrency: int = Field(default=2, ge=1, le=4)
    max_body_bytes: int = Field(default=131072, ge=1024)
    tmdb_access_token: SecretStr = Field(default=SecretStr(''), validation_alias='TMDB_ACCESS_TOKEN')
    tmdb_timeout_seconds: float = Field(default=4, ge=.5, le=15)
    tmdb_request_interval: float = Field(default=.3, ge=.1, le=5)
    tmdb_cache_days: int = Field(default=30, ge=1, le=180)

    @field_validator('jwt_secret')
    @classmethod
    def strong_secret(cls, value):
        if len(value.get_secret_value()) < 32 or value.get_secret_value().startswith('CHANGE_ME'):
            raise ValueError('Generate a JWT secret with python -m backend.setup_local')
        return value

    @field_validator('database_url')
    @classmethod
    def sqlite_only(cls, value):
        if not value.startswith('sqlite:///'):
            raise ValueError('This local backend supports SQLite URLs only')
        return value

    @field_validator('cors_origins')
    @classmethod
    def explicit_origins(cls, value):
        if '*' in value:
            raise ValueError('Use explicit CORS origins')
        return value
