# CineMatch Backend

FastAPI + SQLAlchemy 2 + SQLite. API использует существующий `ml.recommender.Recommender`
и шесть сохранённых моделей. Обучение, ML-отчёты и baseline_v1 не изменяются.

## Установка и запуск

Все команды выполняются из корня **CineMatch**, а не из backend/:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.setup_local
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Первоначальная команда создаёт `.env` со случайным секретом JWT, запускает
`alembic upgrade head` и импортирует 9 742 фильма. Повторный запуск безопасен
для существующих записей: не создаёт дубликатов, не сбрасывает аккаунты,
оценки или секрет. Секрет не печатается. `.env.example` описывает настройки;
placeholder нужно заменить, если вы создаёте `.env` вручную.

База по умолчанию — `data/cinematch.db`. Все timestamps API имеют UTC offset.
Отдельные команды:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m backend.import_movies
.\.venv\Scripts\python.exe -m pytest tests backend/tests -q
```

Автоматическое создание схемы через `create_all` при старте не используется.
После миграции или изменения файлов моделей перезапустите сервер. Для локального
режима запускайте один worker: каждый дополнительный процесс загружает свой
набор моделей и имеет собственные лимиты запросов.

## Адреса и авторизация

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- OpenAPI JSON: http://127.0.0.1:8000/openapi.json
- Readiness: http://127.0.0.1:8000/api/health

Регистрация — JSON `POST /api/auth/register`:

```json
{"username":"student","email":"student@example.org","password":"choose-your-own-password"}
```

Username: 3–40 латинских букв/цифр/подчёркиваний; email и username хранятся в
нижнем регистре. Пароль: 10–128 символов, хранится только Argon2id-хеш с солью.
Повторный email или username даёт 409.

Вход — **OAuth2 form**, не JSON. `username` принимает username или email:

```powershell
$token = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/auth/login' -ContentType 'application/x-www-form-urlencoded' -Body @{username='student';password='choose-your-own-password'}
$headers = @{Authorization="Bearer $($token.access_token)"}
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/auth/me' -Headers $headers
```

В Swagger после регистрации нажмите **Authorize** и введите те же данные.
Bearer JWT действует 60 минут по умолчанию. Проверяются подпись HS256, exp,
iat, issuer, audience и существование аккаунта. Refresh token и logout API
не реализованы; для повторного входа используется login. JWT не содержит пароль.

## Маршруты

| Группа | API |
|---|---|
| Auth | POST `/api/auth/register`, POST `/api/auth/login`, GET `/api/auth/me` |
| Movies | GET `/api/movies`, `/api/movies/search`, `/api/movies/popular`, `/api/movies/genres`, `/api/movies/{movie_id}`, `/api/movies/{movie_id}/similar` |
| Ratings | GET/POST `/api/ratings`, PUT/DELETE `/api/ratings/{movie_id}` |
| Recommendations | GET `/api/recommendations`, `/api/recommendations/compare`, `/api/recommendations/predict/{movie_id}` |
| Profile | GET `/api/users/me/profile`, GET/PUT `/api/users/me/preferences`, GET `/api/users/me/statistics` |
| Collections | GET `/api/favorites`, POST/DELETE `/api/favorites/{movie_id}`; аналогично `/api/watchlist` |
| ML Lab | GET `/api/ml/models`, `/metrics`, `/experiments`, `/dataset`, `/pca`, `/feature-importance`, `/loss`, `/diagnostics`, `/cold-start`, `/ablation` |
| Demo | POST `/api/demo/compare-profiles` |
| System | GET `/api/health` |

Каталог, аналитика, health и демонстрация публичны. Все персональные маршруты
требуют Bearer token и работают только с текущим пользователем. Входной user_id
не принимается. Идентификаторы аккаунтов приложения не связаны с userId MovieLens.

Каталог: `page=1&page_size=20`, максимум 100 записей на страницу;
`search=Toy`, `year=1995`, повторяемый параметр `genres=Action&genres=Drama`
(объединение жанров); `sort=rating|popularity|title|year`. `/search` использует `q`.
Рейтинг — средняя историческая оценка, popularity — число исторических оценок;
при равенстве сортировка стабильна по movie_id. Границы страниц не создают дубликаты.

Оценка POST: `{"movie_id":47,"rating":4.5}`. Повторный POST даёт 409;
PUT `/api/ratings/47` принимает `{"rating":5.0}`. Разрешены только числа 0.5–5
с шагом 0.5; строки, bool, неизвестные ID и лишние поля отклоняются.
Уникальность user/movie и шаг оценки дополнительно защищены ограничениями БД.
DELETE удаляет оценку только текущего пользователя. Аналогично изолированы
избранное, watchlist и предпочтения. Избранное не считается оценкой автоматически.

Предпочтения PUT:

```json
{"preferred_genres":["Action","Thriller"],"selected_model":"xgboost"}
```

## Интеграция ML

Поддерживаются точные имена `popularity`, `content`, `linear`, `ridge`, `mlp`,
`xgboost`. По умолчанию XGBoost. Параметр `model` в запросе может переопределить
сохранённый выбор пользователя. `top_n` по умолчанию 10, максимум 50.

```text
GET /api/recommendations?model=ridge&top_n=10
GET /api/recommendations/compare?top_n=10
GET /api/recommendations/predict/1?model=content
```

При startup lifespan загружает Recommender и его preprocessing один раз,
проверяет обязательные артефакты, ID mapping, размерности и конечность пробных
прогнозов всех шести методов. Прогноз не заменяется случайными числами. Каждый
запрос получает историю из SQLite и строит временный профиль через существующий
FeatureBuilder. Новая, изменённая или удалённая оценка сразу влияет на следующий
запрос; нет устаревающего кеша профилей и повторного fit.

Фоновая статистика фильма остаётся из исторического ML-снимка и не меняется
при пользовательских оценках приложения. Импорт не читает ratings.csv и не
вычисляет статистику по test. Фильмы без истории имеют historical_rating=null,
count=0. Для рекомендаций сохранён порог >=5 исторических оценок.

Для истории короче 5 оценок существующий cold fallback использует popularity
внутри выбранных жанров; после 5 оценок — выбранный метод без жёсткого жанрового
ограничения. Уже оценённые фильмы исключаются. Одиночный predict для уже
оценённого фильма возвращает 409; для известного фильма без истории может
использоваться исторический prior. Это не включает его в допустимый Top-N.

Ответ рекомендации содержит `movie` с годом, жанрами, historical_rating/count,
`rank`, `predicted_rating`, `raw_predicted_rating`, `requested_model`, `used_method`,
`cold_start`, `explanation` и `explanation_type`. Окончательная оценка ограничена
0.5–5 тем же правилом, что в эксперименте; сырая оценка раскрывается отдельно.
Описание показывает реальный контекст, а не точную атрибуцию MLP/XGBoost.
Для content явно указано преобразование cosine в rating proxy:
user_mean + 0.8×genre_cosine + 0.2×tag_cosine. Это некалиброванная эвристика,
не вероятность и не процент совпадения.

Похожие фильмы используют cosine similarity реальных multi-hot жанров и
TF-IDF тегов из снимка. Similarity возвращается как отдельное поле, не рейтинг.
Поля poster_url, backdrop_url, overview, runtime, cast, director заполняются TMDB; без кэша могут быть null.
IMDb ID из CSV сохраняет ведущие нули. Повторный импорт
не стирает дополнительные метаданные, если они были добавлены отдельно.

## ML Lab и демонстрация

ML Lab читает реальные JSON-отчёты один раз. `/metrics` содержит current и
baseline_v1; `/models` — метрики моделей, параметры, времена, размеры,
coverage/diversity. `/diagnostics` содержит seed stability и raw-диагностику.
Для MLP поле `architecture` в `/api/ml/models` возвращает размеры из сохранённых
массивов весов: вход после scaler, скрытые слои, выход. Для других методов
или незагруженной модели оно равно null. Это совместимое дополнение для Frontend;
пути API и прогнозы не изменились.
`/feature-importance` берёт gain из сохранённого XGBoost. `/loss` читает реальную
MLP loss curve. Отсутствующие отчёты/поля возвращаются как unavailable/null.
PCA-координаты вычисляются без fit из сохранённых PCA/scaler и соответствующего
train-снимка; при его отсутствии points=null с причиной. `/pca` поддерживает
`offset` и `limit`, максимум 2000 точек.

Ограничения возвращаются вместе с аналитикой: observed-candidate reranking
не измеряет retrieval по всему каталогу; отсутствие оценки не означает
нерелевантность; cold-выборка включает всего 10 пользователей; старый test
уже просмотрен, его повторное использование — описательное сравнение.

Demo принимает два независимых профиля (максимум 200 оценок каждый):

```json
{
  "first": {
    "preferred_genres":["Action","Thriller"],
    "model":"mlp",
    "history":[{"movie_id":47,"rating":5.0},{"movie_id":593,"rating":5.0},{"movie_id":2959,"rating":4.5},{"movie_id":1036,"rating":2.0},{"movie_id":589,"rating":2.5},{"movie_id":377,"rating":1.5}]
  },
  "second": {
    "preferred_genres":["Action","Thriller"],
    "model":"mlp",
    "history":[{"movie_id":47,"rating":2.0},{"movie_id":593,"rating":2.5},{"movie_id":2959,"rating":1.5},{"movie_id":1036,"rating":5.0},{"movie_id":589,"rating":5.0},{"movie_id":377,"rating":4.5}]
  }
}
```

Возвращаются оба профиля, реальные выдачи ML и popularity, обычная сортировка
по историческому среднему после жанровой фильтрации и число совпадений Top-10.
**Для обоих профилей и всех процедур используется один набор candidate IDs:**
порог истории >=5, исключение объединения обеих историй, пересечение жанровой
допустимости обоих профилей. Список может быть пуст, если ограничения несовместимы;
они не ослабляются скрыто. Протокол и размер набора возвращаются в ответе.
Эта явная restriction нужна для сравнимости demo; обычная персональная выдача
продолжает использовать исходную политику ML-ядра. Demo ничего не записывает в БД.

## Ошибки и локальные ограничения

201 — создание; 204 — удаление; 401 — неверный/истёкший token;
404 — неизвестный фильм или отсутствующая собственная запись;
409 — дубликат; 413 — тело слишком велико; 422 — невалидные параметры;
429 — лимит входов/регистраций; 503 — нет схемы/ML или исчерпан inference capacity.
Внутренние ошибки логируются на сервере, клиент получает общий ответ 500.

По умолчанию тело ограничено 128 KiB (включая streamed requests), каталог —
100 записей, Top-N — 50, ML — 4 вычислительных потока и 2 одновременных запроса.
Лимиты auth: 10 регистраций и 20 входов в минуту на IP, в памяти одного процесса.
CORS разрешает только localhost/127.0.0.1:5173 и Bearer Authorization; wildcard
не используется. Эти локальные лимиты не заменяют инфраструктуру публичного
production-сервиса. Для текущего этапа сервер привязан к loopback.

При отсутствующих моделях приложение остаётся доступным для каталога и
аккаунтов, но health возвращает 503, а ML endpoints — понятную ошибку.
При отсутствии схемы пользовательские запросы дают 503 до миграции и перезапуска.
Секрет JWT обязателен: с отсутствующим/недопустимым секретом приложение не стартует.


## TMDB API v3

Метаданные подключены отдельно от ML. Токен хранится только в корневом Backend-файле
`CineMatch/.env` (не в `frontend/.env`):

```dotenv
TMDB_ACCESS_TOKEN=
```

После добавления API Read Access Token перезапустите Backend. Примените миграции
через `python -m backend.setup_local`, затем выполните
`python -m backend.preload_tmdb --limit 400`. Скрипт последовательно обрабатывает
не более 500 популярных фильмов; повторный запуск пропускает свежий кэш.
Результат записывается в `reports/tmdb_preload.json`.

`GET /api/tmdb/status` показывает наличие токена, число кэшированных фильмов,
очередь и состояние повторной попытки, без раскрытия секрета. Метаданные
подгружаются по необходимости: одна фоновая очередь на процесс, максимум 64
фильма в очереди и 24 новых задания на ответ. Между запросами минимум 0.3 с.
Кэш в SQLite актуален 30 дней; ошибки сохраняют ранее полученные данные.
429 учитывает Retry-After; для 404 действует пауза семь дней; сетевые ошибки и
таймауты приостанавливают запросы. TLS всегда проверяется.

Используется точный `tmdb_id` из `links.csv`. Запрос
`/3/movie/{tmdb_id}?language=ru-RU&append_to_response=credits` дополняется
английским при отсутствии перевода. `title`, `movie_id`, `tmdb_id`, исходные
жанры и рейтинги MovieLens не меняются. Названия переводятся только для показа;
поиск дополнительно учитывает загруженные русские и оригинальные названия.
При отсутствии токена сохраняются каталог, модели и ранее загруженный кэш.

