# CineMatch

## Интерфейс тілі

Сайттың негізгі тілі — қазақ тілі (`kk`). Мәзірлер, формалар, жанрлар, қате
хабарламалары, модель атауларының сипаттамалары және ұсыным түсіндірмелері аударылған.
Фильмдердің орысша және түпнұсқа атаулары сақталады.

TMDB метадеректері орысша атаулармен бірге `credits,translations` арқылы алынады.
Сипаттаманың қазақша нұсқасы болса, ол `overview_language=kk-KZ` белгісімен көрсетіледі.
Қазақша мәтін жоқ болса, орысша не ағылшынша бастапқы сипаттама тіл белгісімен беріледі.
Автоматты аударма сервисі қолданылмайды. Міндетті TMDB атрибуциясы ағылшынша сақталған.

Бұрынғы кэш қазақша нұсқаны бір рет тексеру үшін миграциядан кейін біртіндеп жаңартылады:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Кэш тек фильм ашылғанда немесе шектеулі алдын ала жүктеу кезінде жаңартылады;
TMDB қолжетімсіз болса, соңғы сақталған мәліметтер жоғалмайды. Жанрлардың ішкі
кодтары, MovieLens/TMDB ID, рейтингтер және оқытылған ML-модельдер өзгермейді.

Учебная рекомендательная система MovieLens: Popularity, Cosine Content-Based,
Linear Regression, Ridge, MLPRegressor и XGBRegressor. ML и FastAPI backend работают
на CPU. Frontend реализован на React и TypeScript. Python 3.11, Windows.

## Запуск Frontend

Нужны Node.js 22.12+ или 24 LTS и работающий Backend. В этой рабочей папке
также подготовлен portable Node.js 24.23.0 в `.tools/`, без изменения системы.
Он автоматически используется Windows-помощником `frontend/run.cmd`.

В первом терминале из `CineMatch`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Во втором терминале:

```powershell
cd frontend
npm ci
npm run dev
```

Если Node.js не в PATH, из корня CineMatch используйте:

```powershell
.\frontend\run.cmd ci
.\frontend\run.cmd run dev
```

Интерфейс: http://localhost:5173. Backend: http://127.0.0.1:8000.
URL API задаётся через `frontend/.env.local`:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Переменные `VITE_*` публичны; не помещайте туда JWT-секрет или другие секреты.
После изменения `.env.local` перезапустите Vite. Access token хранится только
в памяти вкладки: обновление страницы требует нового входа, refresh token не имитируется.

Проверки и production build (из `frontend`):

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm run preview
npm run test:e2e
```

Перед `npm run preview` остановите dev-сервер: preview использует тот же порт
5173, чтобы работать с уже настроенным CORS Backend.

Для E2E нужен установленный Google Chrome (используется на Windows автоматически),
либо Chromium через `npx playwright install chromium`. Playwright запускает
настоящие Backend на 18000 и Frontend на 5174 с отдельной временной SQLite-базой;
основная база не изменяется. Основные серверы на 8000/5173 не мешают тестам.
В `run.cmd` можно передать те же npm-аргументы: `run build`, `test`, `run test:e2e`.

Production-файлы находятся в `frontend/dist`. Для статического хостинга нужен
SPA fallback всех пользовательских маршрутов на index.html; preview предназначен
для локальной проверки, публикация в этом этапе не выполнялась.

Результаты и ограничения: [FRONTEND_REPORT.md](FRONTEND_REPORT.md).

## Запуск Backend

Из каталога `CineMatch`, с уже обученными моделями:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m backend.setup_local
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

`setup_local` создаёт `.env` со случайным JWT-секретом только при его отсутствии,
применяет Alembic-миграции и импортирует фильмы. Секрет не выводится и не входит
в git. Повторный запуск сохраняет секрет, аккаунты, оценки и дополнительные
метаданные, обновляя каталог по сохранённому ML-снимку. Для `.env.example`
требуется собственный случайный секрет; не запускайте приложение с placeholder.
Модели не переобучаются. Истории MovieLens не импортируются как аккаунты или
оценки пользователей приложения.

Swagger: http://127.0.0.1:8000/docs, ReDoc: http://127.0.0.1:8000/redoc,
readiness: http://127.0.0.1:8000/api/health.

```powershell
.\.venv\Scripts\python.exe -m pytest tests backend/tests -q
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m backend.import_movies
```

Подробности контрактов, авторизации и ограничений — в [backend/README.md](backend/README.md).
Отчёт реализации — [reports/backend_report.md](reports/backend_report.md).

## Установка и полный запуск

Из PowerShell в каталоге `CineMatch`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m ml.download_dataset
.\.venv\Scripts\python.exe -m ml.train
.\.venv\Scripts\python.exe -m ml.demo
.\.venv\Scripts\python.exe -m ml.final_audit
.\.venv\Scripts\python.exe -m ml.improvement_report
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m jupyterlab notebooks/cinematch_analysis.ipynb
```

Уже созданное в этой рабочей папке окружение использует установленные системные
научные библиотеки (`--system-site-packages`); XGBoost CPU установлен в `.venv`.
Для чистой установки команды выше создают независимое окружение.
Пакет `xgboost-cpu` предоставляет обычный `from xgboost import XGBRegressor`,
не требует CUDA и занимает меньше места.

Загрузка проверяет ZIP и сохраняет URL и SHA-256 в `reports/dataset_source.json`.
Если локальное хранилище сертификатов не доверяет серверу, исправьте доверенную
цепочку CA; загрузчик по умолчанию проверяет TLS. При первоначальном запуске
в этом окружении потребовалась отдельная загрузка публичного архива через curl
без проверки TLS. Это ограничение происхождения файла отражено в отчёте запуска;
SHA-256 фиксирует полученный файл, но сам по себе не удостоверяет источник.

Отдельно запустить EDA можно командой `python -m ml.eda` после загрузки данных.
PCA и оценка моделей выполняются внутри `ml.train`, чтобы использовать ровно те же
границы времени и обученные преобразования. `python demo.py` эквивалентно `python -m ml.demo`.

## Использование рекомендаций

```python
from ml.recommender import Recommender, UserSession

rec = Recommender()
history = [(47, 5.0), (593, 5.0), (2959, 4.5),
           (1036, 2.0), (589, 2.5), (377, 1.5)]
top10 = rec.recommend(history, model="ridge")
new_user = rec.recommend([], favorite_genres=["Action", "Thriller"])
session = UserSession(rec, history, favorite_genres=["Action"])
session.rate(1, 4.0)             # добавление или изменение оценки, без fit
updated = session.recommend(model="mlp")
```

Модели: `popularity`, `content`, `linear`, `ridge`, `mlp`, `xgboost`. При истории короче пяти фильмов
применяется popularity внутри выбранных жанров (объединение), без жанров — общий baseline.
После пяти оценок выдача использует выбранную модель и историю, без жёсткого жанрового ограничения.
Ответ содержит позицию, ID, название,
жанры, историческую среднюю оценку и число оценок, персональный прогноз и
фактически использованную модель. `raw_predicted_rating` раскрывает исходный прогноз;
`predicted_rating` ограничивается `[0.5, 5]` тем же правилом, что при оценке.
Уже оценённые фильмы исключаются. Для выдачи отбираются фильмы минимум с пятью
историческими оценками; без наблюдаемой истории доступность фильма не предполагается.
Снимок каталога и статистик соответствует началу тестового периода, а не сегодняшнему дню.

## Эксперимент и защита от утечек

- Глобальные границы 70/15/15 по времени. Одинаковые timestamps не разделяются.
- Отдельная группа до 30 пользователей исключена из всех обучающих оценок и тегов.
  Для cold start нужны минимум 10 оценок до теста и хотя бы одна оценка после границы.
- Для каждого train-примера профиль, средние и счётчики вычисляются до добавления
  его оценки. Все события с одинаковым временем добавляются после формирования
  всей группы. Теги также становятся видимыми строго после своего времени.
- Словарь жанров, заполнение года и TF-IDF обучаются только по train. Словарь
  TF-IDF фиксируется по train, а содержимое тегов каждого фильма обновляется
  по времени. Используются нормированные суммы TF-IDF-векторов отдельных тегов.
- Validation использует замороженную историю train; test — историю train+validation,
  доступную до test. Веса моделей и scaler обучаются только на train. Test не
  участвует в выборе гиперпараметров; переобучение на train+validation не выполняется.
- StableScaler внутри Pipeline обучает StandardScaler на train, удаляет variance≤1e-6
  и ограничивает усиление редких признаков нижней границей масштаба 0.1. Значения
  признаков и сырые прогнозы не обрезаются. OLS и Ridge вычисляются в float64.
  PCA и его scaler обучаются на признаках train-фильмов в снимке конца train.
- MLP: `(32,16)`, `(64,32)`, `(64,32,16)` × alpha 0.1/1/10, ReLU, Adam,
  early stopping на внутренней части train. Ridge: alpha 1/100/1000.
  Выбор по среднему RMSE validation и более раннего временного опыта внутри train.
  Каждый временной опыт имеет собственные train-преобразования и словарь.
  Это development-проверки; внутренний early stopping остаётся случайным.
- XGBoost сохраняет ранее выбранные по validation параметры: 450 деревьев,
  depth=4, learning_rate=0.05, subsample=0.8, reg_lambda=5.
- Cold start: те же пользователи и тестовые кандидаты для историй 5, 10 и 20;
  в сопоставимую группу входят пользователи минимум с 20 pre-test оценками; доступны только
  первые pre-test оценки пользователя. Их оценки не обновляют общую статистику.
- Теговый профиль во всех путях пересчитывается по состоянию тегов в момент запроса,
  включая фильмы, оценённые раньше появления тега. Это устраняет прежнее расхождение train/serving.
- Старый test уже просмотрен. Он используется только для описательного сравнения,
  не для выбора новых параметров. Нового независимого контроля в этом наборе нет.
- Ablation для Ridge, MLP, XGBoost удаляет пользовательские признаки и взаимодействия,
  сохраняя выбранные параметры. Coverage/diversity считаются по каталоговым спискам,
  не приписывая неоценённым фильмам нерелевантность. Проверяются seed 42/7/123.

Ranking — **observed-candidate reranking**: для пользователя ранжируются только
его фильмы с известными оценками в соответствующем отложенном периоде. Релевантность
равна `rating >= 4`. Precision@10 = hits/10, Recall@10 = hits/число релевантных,
NDCG@10 использует бинарные gains и log2-discount. Усреднение по пользователям
с минимум 10 кандидатами и хотя бы одним релевантным фильмом; число пользователей
сохранено. При равных прогнозах сортируем по movieId. Все модели получают одни
кандидаты и один исторический снимок. Неоценённые фильмы не используются как negatives.
Эти метрики не измеряют качество поиска по всему каталогу и зависят от exposure bias.
При полном отсутствии подходящих пользователей код вернёт нули и `ranking_users=0`;
это не следует интерпретировать как измеренное качество.

## Файлы и результаты

```text
data/raw/ml-latest-small/   исходные CSV и лицензия GroupLens
data/processed/             train, validation, test и cold CSV
ml/                        загрузка, EDA, признаки, обучение, метрики, PCA, рекомендации, демо
models/                    шесть моделей, ablation-модели, features.joblib, pca.joblib
baseline_v1/               исходные модели, код, отчёты и SHA-256 manifest
notebooks/                 воспроизводимый аналитический notebook
reports/metrics.json        реальные метрики, времена, размеры и протокол
reports/experiments.json    все validation-эксперименты, параметры, предупреждения
reports/diagnostics.json    raw, дисперсии, корреляции, OOD, ablation, cold и стабильность
reports/selection.json      параметры, зафиксированные до повторного просмотра test
reports/improvement_report.md сравнение до/после на русском
reports/eda.json            размеры, типы, пропуски, дубликаты, распределения
reports/split.json          границы времени, cold IDs, размеры выборок
reports/figures/            PNG-графики EDA, PCA и сравнения моделей
reports/demo.json           вычисленная демонстрация персонализации
tests/                     утечки, границы, метрики, рекомендации, сериализация
backend/                   FastAPI, SQLite, миграции Alembic, импорт, сервисы, HTTPX-тесты
frontend/                  React/TypeScript/Vite, страницы, компоненты, тесты, production build
```

Времена зависят от оборудования; сохраняется время одного выбранного fit и одного
batch predict (с clipping, без расчёта метрик), а не время загрузки данных или подбора
всех конфигураций. `evaluation_seconds` включает расчёт метрик. Размер
общей предобработки указан отдельно от размера модели. Модели joblib загружайте
только из доверенных источников. Число потоков ограничено четырьмя, признаки float32;
плотная матрица всех user×movie не создаётся.

Данные: [MovieLens Latest Small](https://grouplens.org/datasets/movielens/latest/).
Описание и условия: `data/raw/ml-latest-small/README.txt`.
F. Maxwell Harper and Joseph A. Konstan (2015), *The MovieLens Datasets: History
and Context*, ACM TiiS 5(4), 19. https://doi.org/10.1145/2827872.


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

