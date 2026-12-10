"""Isolated HTTP fixtures, never live TMDB or application catalogue mutations."""
from datetime import timedelta
import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.config import Settings
from backend.app.database import Base, utcnow
from backend.app.models import Movie
from backend.app.schemas import MovieOut
from backend.app.services.tmdb_service import TMDBService, image_url, retry_seconds
from backend.app.services.movie_service import movie_page


@pytest.fixture
def cache(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "tmdb.db"}')
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine)
    with sessions() as db:
        db.add(Movie(movie_id=1, title='Fixture (1995)', genres='Drama', tmdb_id=123,
                     historical_rating=4.2, historical_rating_count=100))
        db.commit()
    yield sessions
    engine.dispose()


def service(cache, handler, token='fixture-token'):
    settings = Settings(_env_file=None, jwt_secret='x' * 48, tmdb_access_token=token,
                        tmdb_request_interval=.1)
    return TMDBService(settings, cache, transport=httpx.MockTransport(handler))


def payload(**changes):
    return dict(id=123, title='Тестовый фильм', original_title='Original fixture',
                overview='Описание из тестовой HTTP-фикстуры', poster_path='/poster.jpg',
                backdrop_path='/backdrop.jpg', runtime=100, release_date='1995-01-01',
                credits={'crew': [{'job': 'Director', 'name': 'Director fixture'}],
                         'cast': [{'name': 'Actor fixture'}]}, vote_average=9.9, **changes)


def test_exact_mapping_cache_and_russian_search(cache):
    requests = []
    def handler(request):
        requests.append(request)
        assert request.url.path == '/3/movie/123'
        assert request.url.params['language'] == 'ru-RU'
        assert request.url.params['append_to_response'] == 'credits,translations'
        assert request.headers['Authorization'] == 'Bearer fixture-token'
        return httpx.Response(200, json=payload())
    with_service = service(cache, handler)
    try:
        assert with_service.enrich(1) == 'updated'
        assert with_service.enrich(1) == 'cached'
        assert len(requests) == 1
        with cache() as db:
            movie = db.get(Movie, 1)
            assert (movie.movie_id, movie.tmdb_id, movie.title, movie.genres) == (1, 123, 'Fixture (1995)', 'Drama')
            assert (movie.historical_rating, movie.historical_rating_count) == (4.2, 100)
            assert movie.poster_url == 'https://image.tmdb.org/t/p/w500/poster.jpg'
            assert movie.backdrop_url == 'https://image.tmdb.org/t/p/w1280/backdrop.jpg'
            assert movie.cast == ['Actor fixture']
            assert movie_page(db, 1, 20, search='ТЕСТОВЫЙ').total == 1
            assert movie_page(db, 1, 20, search='original fixture').total == 1
    finally:
        with_service.close()


def test_english_fallback_only_for_missing_translation(cache):
    languages = []
    def handler(request):
        language = request.url.params['language']; languages.append(language)
        data = payload()
        data['overview'] = '' if language == 'ru-RU' else 'English fixture overview'
        data['title'] = 'Русское название' if language == 'ru-RU' else 'English fixture title'
        return httpx.Response(200, json=data)
    client = service(cache, handler)
    try:
        assert client.enrich(1) == 'updated'
        assert languages == ['ru-RU', 'en-US']
        with cache() as db:
            movie = db.get(Movie, 1)
            assert movie.title_ru == 'Русское название'
            assert movie.title_en == 'English fixture title'
            assert movie.overview_language == 'en-US'
    finally:
        client.close()


@pytest.mark.parametrize('status,expected', [(404,'not_found'), (429,'rate_limited'),
                                          (401,'authentication_failed'), (503,'upstream_error')])
def test_http_failure_backoff_preserves_good_metadata(cache, status, expected):
    with cache() as db:
        movie = db.get(Movie, 1); movie.title_ru = 'Сохранённое название'
        movie.tmdb_status = 'loaded'; movie.tmdb_updated_at = utcnow() - timedelta(days=60)
        db.commit()
    client = service(cache, lambda request: httpx.Response(status, headers={'Retry-After':'120'}))
    try:
        assert client.enrich(1) == expected
        assert client.requests == 1
        assert client.enrich(1) in ['cached', 'deferred']
        with cache() as db:
            movie = db.get(Movie, 1)
            assert movie.title_ru == 'Сохранённое название'
            assert movie.tmdb_status == 'loaded'
            assert movie.tmdb_last_error == expected
            assert movie.tmdb_retry_after > utcnow()
    finally:
        client.close()


@pytest.mark.parametrize('error', [httpx.ReadTimeout, httpx.ConnectError])
def test_network_failure_is_nonfatal(cache, error):
    def handler(request):
        raise error('fixture network unavailable', request=request)
    client = service(cache, handler)
    try:
        assert client.enrich(1) in ['timeout', 'network_or_tls_error']
        assert client.enrich(1) == 'deferred'
    finally:
        client.close()


def test_missing_token_never_requests_or_queues(cache):
    def handler(request):
        pytest.fail('No request permitted without a token')
    client = service(cache, handler, token='')
    try:
        assert client.enrich(1) == 'token_missing'
        with cache() as db:
            movies = [MovieOut.model_validate(db.get(Movie, 1))]
        client.decorate(movies)
        assert not client.pending and client.requests == 0
        assert client.status()['configured'] is False
    finally:
        client.close()


def test_mismatched_id_cannot_overwrite_movie(cache):
    data = payload(); data['id'] = 456
    client = service(cache, lambda request: httpx.Response(200, json=data))
    try:
        assert client.enrich(1) == 'id_mismatch_or_invalid_response'
        with cache() as db:
            movie = db.get(Movie, 1)
            assert movie.title_ru is None and movie.tmdb_id == 123
    finally:
        client.close()


def test_lazy_queue_is_deduplicated_and_bounded(cache):
    client = service(cache, lambda request: httpx.Response(200, json=payload()))
    try:
        with cache() as db:
            for index in range(2, 101):
                db.add(Movie(movie_id=index, title=f'Fixture {index}', genres='Drama', tmdb_id=123))
            db.commit()
            movies = [MovieOut.model_validate(db.get(Movie, index)) for index in range(1,101)]
        for _ in range(8):
            client.decorate(movies)
        assert len(client.pending) <= 64
        assert client.jobs.qsize() == len(client.pending)
        assert client.requests == 0  # No blocking HTTP in a response.
    finally:
        client.close()


def test_image_paths_and_retry_header_validation():
    assert image_url('https://untrusted.example/a.jpg','w500') is None
    assert image_url('/../../x.jpg','w500') is None
    assert retry_seconds('120', utcnow()) == 120
    assert retry_seconds('invalid', utcnow()) == 60


def test_kazakh_overview_keeps_russian_title_and_ids(cache):
    data = payload()
    data['translations'] = {'translations': [
        {'iso_639_1':'ru','iso_3166_1':'RU','data':{'overview':'Русский текст'}},
        {'iso_639_1':'kk','iso_3166_1':'KZ','data':{'overview':'Қазақ тіліндегі сипаттама','title':'Қазақша атау'}},
    ]}
    client = service(cache, lambda request: httpx.Response(200, json=data))
    try:
        assert client.enrich(1) == 'updated'
        with cache() as db:
            movie = db.get(Movie,1)
            assert movie.overview == 'Қазақ тіліндегі сипаттама'
            assert movie.overview_language == 'kk-KZ'
            assert movie.title_ru == data['title']
            assert movie.title == 'Fixture (1995)' and movie.tmdb_id == 123
            assert movie.tmdb_locale_version == 2
        assert client.enrich(1) == 'cached'
        assert client.requests == 1
    finally:
        client.close()


@pytest.mark.parametrize('block',[None,{}, {'translations':None}, {'translations':[
    {'iso_639_1':'kk','data':{'overview':'  '}}, {'iso_639_1':'kk','data':None}]}])
def test_missing_kazakh_translation_is_never_mislabeled(cache,block):
    data=payload(); data['translations']=block
    client=service(cache,lambda request:httpx.Response(200,json=data))
    try:
        assert client.enrich(1)=='updated'
        with cache() as db:
            movie=db.get(Movie,1)
            assert movie.overview==data['overview']
            assert movie.overview_language=='ru-RU'
    finally:
        client.close()


def test_legacy_cache_checks_kazakh_once_without_changing_rating(cache):
    with cache() as db:
        movie=db.get(Movie,1); movie.tmdb_status='loaded'; movie.tmdb_updated_at=utcnow()
        db.commit()
    client=service(cache,lambda request:httpx.Response(200,json=payload()))
    try:
        assert client.enrich(1)=='updated'
        assert client.enrich(1)=='cached'
        with cache() as db:
            assert db.get(Movie,1).historical_rating==4.2
    finally:
        client.close()
