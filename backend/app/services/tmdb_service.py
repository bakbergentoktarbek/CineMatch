"""Bounded, lazy TMDB v3 metadata cache. Never changes ML inputs or ratings.

One worker, at most 64 queued movies and 24 scheduled per response. Requests
are spaced, TLS is verified, and failed refreshes preserve last good metadata.
"""
from datetime import datetime,timedelta,timezone
from email.utils import parsedate_to_datetime
import logging
import queue
import re
from threading import Event,Lock,Thread
from time import monotonic
import httpx
from sqlalchemy import select,func
from ..models import Movie
from ..schemas import MovieOut
from ..database import utcnow

logger=logging.getLogger(__name__)
API='https://api.themoviedb.org/3/'
LOCALE_VERSION=2
METADATA_FIELDS=('title_ru','title_en','original_title','overview','overview_language','runtime','director','cast',
                 'poster_url','backdrop_url','release_date')

def text(value):
    return value.strip() if isinstance(value,str) and value.strip() else None

def image_url(path,size):
    return f'https://image.tmdb.org/t/p/{size}{path}' if isinstance(path,str) and re.fullmatch(r'/[\w.-]+\.(jpg|png|webp)',path,re.ASCII) else None

def retry_seconds(value,now):
    try:
        seconds=float(value)
        return max(1,min(seconds,86400)) if seconds==seconds else 60
    except (TypeError,ValueError):
        try:
            date=parsedate_to_datetime(value)
            return max(1,(date-now).total_seconds())
        except (TypeError,ValueError,OverflowError):
            return 60

class FetchFailure(Exception):
    def __init__(self,code,delay=300):
        self.code=code; self.delay=delay

class TMDBService:
    def __init__(self,settings,sessions,transport=None):
        self.settings=settings; self.sessions=sessions
        token=settings.tmdb_access_token.get_secret_value().strip()
        self.configured=bool(token)
        self.client=httpx.Client(base_url=API,headers={'Authorization':f'Bearer {token}','Accept':'application/json'},
            timeout=httpx.Timeout(settings.tmdb_timeout_seconds),verify=True,follow_redirects=False,transport=transport) if token else None
        self.jobs=queue.Queue(maxsize=64); self.pending=set(); self.lock=Lock(); self.rate_lock=Lock()
        self.stop_event=Event(); self.worker=None; self.pause_until=0.; self.last_request=0.
        self.completed=0; self.requests=0; self.last_error=None

    def start(self):
        if self.configured and self.worker is None:
            self.worker=Thread(target=self._run,name='cinematch-tmdb',daemon=True); self.worker.start()

    def close(self):
        self.stop_event.set()
        if self.worker:
            self.worker.join(timeout=self.settings.tmdb_timeout_seconds+1)
        if self.client and (self.worker is None or not self.worker.is_alive()):
            self.client.close()

    def due(self,movie):
        now=utcnow()
        if movie.tmdb_id is None:
            return False
        if movie.tmdb_retry_after and movie.tmdb_retry_after>now:
            return False
        if movie.tmdb_last_error:
            return True
        return (movie.tmdb_status!='loaded' or movie.tmdb_locale_version!=LOCALE_VERSION
                or not movie.tmdb_updated_at or movie.tmdb_updated_at<now-timedelta(days=self.settings.tmdb_cache_days))

    def decorate(self,movies):
        """Return cached fields immediately and enqueue a bounded visible subset."""
        if not movies or not self.configured:
            return
        ids=list({m.movie_id for m in movies})
        with self.sessions() as db:
            rows={m.movie_id:m for m in db.scalars(select(Movie).where(Movie.movie_id.in_(ids)))}
            scheduled=0
            for out in movies:
                row=rows.get(out.movie_id)
                if row is None:
                    continue
                cached=MovieOut.model_validate(row)
                for field in MovieOut.model_fields:
                    setattr(out,field,getattr(cached,field))
                with self.lock:
                    if row.movie_id in self.pending:
                        out.tmdb_status='pending'
                    elif scheduled<24 and self.due(row) and monotonic()>=self.pause_until and not self.jobs.full():
                        self.pending.add(row.movie_id); self.jobs.put_nowait(row.movie_id)
                        out.tmdb_status='pending'; scheduled+=1

    def _run(self):
        try:
            while not self.stop_event.is_set():
                try:
                    movie_id=self.jobs.get(timeout=.25)
                except queue.Empty:
                    continue
                try:
                    while monotonic()<self.pause_until and not self.stop_event.wait(.25):
                        pass
                    if not self.stop_event.is_set():
                        self.enrich(movie_id)
                except Exception:
                    # No request headers, token or external response bodies in logs.
                    logger.error('TMDB cache worker failed for MovieLens ID %s',movie_id)
                finally:
                    with self.lock:
                        self.pending.discard(movie_id)
                    self.jobs.task_done()
        finally:
            if self.client:
                self.client.close()

    def _get(self,tmdb_id,language):
        if not self.client:
            raise FetchFailure('token_missing')
        with self.rate_lock:
            delay=max(0,self.settings.tmdb_request_interval-(monotonic()-self.last_request))
            if self.stop_event.wait(delay):
                raise FetchFailure('stopped',1)
            self.last_request=monotonic(); self.requests+=1
            try:
                response=self.client.get(f'movie/{tmdb_id}',params={'language':language,'append_to_response':'credits,translations'})
            except httpx.TimeoutException:
                raise FetchFailure('timeout',60) from None
            except httpx.RequestError:
                raise FetchFailure('network_or_tls_error',60) from None
        if response.status_code==404:
            raise FetchFailure('not_found',7*86400)
        if response.status_code==429:
            raise FetchFailure('rate_limited',retry_seconds(response.headers.get('Retry-After'),utcnow()))
        if response.status_code in [401,403]:
            raise FetchFailure('authentication_failed',3600)
        if response.status_code!=200:
            raise FetchFailure('upstream_error',60)
        try:
            payload=response.json()
        except ValueError:
            raise FetchFailure('invalid_response',300) from None
        if not isinstance(payload,dict) or payload.get('id')!=tmdb_id:
            raise FetchFailure('id_mismatch_or_invalid_response',300)
        return payload

    def fetch(self,tmdb_id):
        ru=self._get(tmdb_id,'ru-RU')
        # Keep Russian titles/posters. Select only a genuine Kazakh overview from
        # TMDB translations, never relabel a Russian/English fallback as Kazakh.
        translation_block=ru.get('translations')
        translations=translation_block.get('translations',[]) if isinstance(translation_block,dict) else []
        if not isinstance(translations,list):
            translations=[]
        kazakh=[row for row in translations if isinstance(row,dict) and row.get('iso_639_1')=='kk']
        kazakh.sort(key=lambda row:row.get('iso_3166_1')!='KZ')
        kk_overview=next((text(row['data'].get('overview')) for row in kazakh
                          if isinstance(row.get('data'),dict) and text(row['data'].get('overview'))),None)
        en={}; partial_failure=None
        if not text(ru.get('title')) or not (kk_overview or text(ru.get('overview'))):
            try:
                en=self._get(tmdb_id,'en-US')
            except FetchFailure as error:
                partial_failure=error
                # Preserve a valid Russian response; retry missing translation later.
                if error.code in ['rate_limited','authentication_failed','timeout','network_or_tls_error','upstream_error']:
                    self.pause_until=monotonic()+error.delay; self.last_error=error.code
        credits=ru.get('credits') or en.get('credits') or {}
        if not isinstance(credits,dict):
            credits={}
        cast=credits.get('cast') if isinstance(credits.get('cast'),list) else []
        crew=credits.get('crew') if isinstance(credits.get('crew'),list) else []
        directors=list(dict.fromkeys(r['name'] for r in crew if isinstance(r,dict) and r.get('job')=='Director' and text(r.get('name'))))
        runtime=ru.get('runtime') or en.get('runtime')
        release=text(ru.get('release_date')) or text(en.get('release_date'))
        if release:
            try:
                datetime.strptime(release,'%Y-%m-%d')
            except ValueError:
                release=None
        metadata={'title_ru':text(ru.get('title')),'title_en':text(en.get('title')),
            'original_title':text(ru.get('original_title')) or text(en.get('original_title')),
            'overview':kk_overview or text(ru.get('overview')) or text(en.get('overview')),
            'overview_language':'kk-KZ' if kk_overview else 'ru-RU' if text(ru.get('overview')) else 'en-US' if text(en.get('overview')) else None,
            'poster_url':image_url(ru.get('poster_path') or en.get('poster_path'),'w500'),
            'backdrop_url':image_url(ru.get('backdrop_path') or en.get('backdrop_path'),'w1280'),
            'runtime':runtime if isinstance(runtime,int) and not isinstance(runtime,bool) and runtime>0 else None,
            'director':', '.join(directors) or None,'cast':[r['name'] for r in cast if isinstance(r,dict) and text(r.get('name'))][:12] or None,
            'release_date':release}
        return metadata,partial_failure

    def enrich(self,movie_id,force=False):
        if not self.configured:
            return 'token_missing'
        if monotonic()<self.pause_until:
            return 'deferred'
        with self.sessions() as db:
            movie=db.get(Movie,movie_id)
            if not movie:
                return 'unknown_movie'
            if movie.tmdb_id is None:
                return 'no_tmdb_id'
            if not force and not self.due(movie):
                return 'cached'
            tmdb_id=movie.tmdb_id
        try:
            metadata,partial_failure=self.fetch(tmdb_id)
        except FetchFailure as error:
            self.last_error=error.code
            if error.code not in ['not_found','id_mismatch_or_invalid_response','invalid_response']:
                self.pause_until=monotonic()+error.delay
            with self.sessions() as db:
                movie=db.get(Movie,movie_id)
                if movie and movie.tmdb_id==tmdb_id:
                    movie.tmdb_last_error=error.code; movie.tmdb_retry_after=utcnow()+timedelta(seconds=error.delay)
                    if movie.tmdb_status!='loaded':
                        movie.tmdb_status='not_found' if error.code=='not_found' else 'unavailable'
                    db.commit()
            return error.code
        with self.sessions() as db:
            movie=db.get(Movie,movie_id)
            if not movie or movie.tmdb_id!=tmdb_id:
                return 'mapping_changed'
            for name,value in metadata.items():
                if value is not None:
                    setattr(movie,name,value)
            movie.tmdb_search_text=' '.join(filter(None,[movie.title_ru,movie.title_en,movie.original_title])).casefold()
            movie.tmdb_status='loaded'; movie.tmdb_updated_at=utcnow()
            movie.tmdb_locale_version=LOCALE_VERSION
            movie.tmdb_retry_after=utcnow()+timedelta(seconds=partial_failure.delay) if partial_failure else None
            movie.tmdb_last_error=partial_failure.code if partial_failure else None
            db.commit()
        self.completed+=1
        return 'updated'

    def status(self):
        with self.sessions() as db:
            count=db.scalar(select(func.count()).select_from(Movie).where(Movie.tmdb_status=='loaded'))
        return {'configured':self.configured,'state':'ready' if self.configured else 'token_missing',
            'cached_movies':count,'pending_movies':len(self.pending),'completed_this_process':self.completed,
            'requests_this_process':self.requests,'last_error':self.last_error,
            'retry_in_seconds':max(0,round(self.pause_until-monotonic())),
            'live_verification':'not_performed' if not self.configured else 'see_request_results'}
