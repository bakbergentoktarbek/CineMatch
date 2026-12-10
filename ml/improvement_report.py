"""Generate a factual Russian comparison from artifacts, with no parameter search."""
import json
from .config import ROOT, REPORTS, save_plot
import matplotlib.pyplot as plt
import numpy as np

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def main():
    old=read(ROOT/'baseline_v1'/'reports'/'metrics.json')
    metrics=read(REPORTS/'metrics.json')
    diagnostics=read(REPORTS/'diagnostics.json')
    demo=read(REPORTS/'demo.json')
    experiments=read(REPORTS/'experiments.json')
    audit=diagnostics['feature_audit']
    lines=[
        '# CineMatch: проверка и улучшение ML-части', '',
        '## Протокол и сохранение исходного результата', '',
        'Первоначальные модели, исходники, отчёты, графики и notebook сохранены в `baseline_v1/`; '
        '`baseline_v1/manifest.json` фиксирует SHA-256 файлов. Разбиение, исключённые cold-пользователи '
        'и тестовые строки совпадают с первым запуском. Исходные результаты не перезаписаны.', '',
        '**Независимой новой контрольной выборки нет.** Старый test и cold-оценки уже были просмотрены. '
        'Подразбиение этих данных не делает их новыми. Столбцы test ниже — описательное сравнение, '
        'а не независимое подтверждение улучшения. Новые гиперпараметры выбирались до повторной оценки '
        'test по среднему RMSE двух временных периодов: исходной validation и дополнительного holdout '
        'внутри train (первые 80% по времени → последние 20%). Для дополнительного опыта словарь тегов, '
        'профили и все преобразования обучены заново только на его ранней части. Это development-проверка, '
        'а не новая контрольная выборка: эти train-данные уже использовались первым запуском.', '',
        'Критерий выбора зафиксирован в `reports/selection.json`: равные веса двух RMSE. '
        'Сеть не выбирается по привлекательности demo, clipping, test или лучшему random seed. '
        'Seed основной модели — 42; дополнительные 7 и 123 используются только для измерения стабильности. '
        'XGBoost использует прежнюю validation-конфигурацию, без нового поиска по test.', '',
        '## Причина проблем MLP и проверка Linear Regression', '',
        'В исходной MLP максимальный прогноз до clipping был 9.2751 для психологического профиля '
        'и 21.5337 для action-профиля. У каждого было девять сырых прогнозов выше 5 среди первых '
        'десяти. Доля выбросов во всём каталоге мала (~0.284%), однако именно они заполняли Top-10. '
        'После clipping они превращались в одинаковые 5.0, и порядок определялся movieId. '
        'Это показывает, почему одной средней RMSE недостаточно для диагностики выдачи.', '',
        'StandardScaler был обучен на train корректно, но усиливал редкие теговые взаимодействия: '
        '`tag_match:comedy` достигал примерно 313 стандартных отклонений. Некоторые train std '
        'были около 0.002–0.003. Кроме того, при stream профиль тегов фиксировался на момент '
        'исторической оценки, а при выдаче заново строился по текущим тегам. Это различие путей '
        'создавало дополнительный сдвиг распределения.', '',
        'Теперь все пути пересчитывают теговый профиль по оценённым фильмам и тегам, доступным '
        'на момент запроса. Будущие теги не раскрываются. StableScaler хранит train-статистики '
        'StandardScaler, удаляет столбцы с variance ≤ 1e-6 и использует нижнюю границу масштаба '
        '0.1. Значения признаков и исходные прогнозы не обрезаются для улучшения демонстрации. '
        'Фиксированные пороги служат защитой от усиления редких ограниченных признаков; '
        'полный пересмотр feature engineering не проводился.', '',
        f'В новом train: {len(audit["zero_variance_features"])} столбцов с нулевой дисперсией, '
        f'{len(audit["very_small_variance_features"])} с положительной дисперсией < 1e-4; '
        f'численный ранг {audit["standardized_rank"]} из {audit["active_columns"]} непостоянных столбцов. '
        f'Condition number: {audit["condition_number"]:.3g}. '
        'Полный список дисперсий, ненулевых частот, корреляций |r|>0.98 и масштабов находится в diagnostics.json. '
        'Нулевая дисперсия не была основной причиной исходного MLP-сбоя: проблема проявлялась в редких, '
        'но непостоянных тегах.', '',
        'Обычная OLS может выдавать завышенные прогнозы при коррелирующих признаках и экстраполяции. '
        'Смена масштаба сама по себе не регуляризует OLS: при обратимом масштабировании её прогнозы '
        'инвариантны. Использованы float64 и удаление неподдержанных столбцов; отдельная Ridge '
        'штрафует коэффициенты. Alpha Ridge сравнивалась на 1, 100 и 1000. '
        'Результат Ridge может оказаться хуже OLS; это отражено в таблицах.', '',
        '### Сырые прогнозы линейных моделей на старом test', '',
        '| Версия / метод | Raw min | Raw max | Raw RMSE | Доля вне диапазона |',
        '|---|---:|---:|---:|---:|',
    ]
    legacy=diagnostics['original_validation_test_raw']['linear']['test']
    lines.append(f'| v1 / linear | {legacy["raw"]["quantiles"][0]:.4f} | {legacy["raw"]["quantiles"][-1]:.4f} | '
        f'{legacy["raw_metrics"]["RMSE"]:.4f} | {legacy["raw"]["outside_fraction"]:.2%} |')
    for name in ['linear','ridge']:
        r=metrics['models'][name]['test']
        lines.append(f'| v2 / {name} | {r["raw"]["quantiles"][0]:.4f} | {r["raw"]["quantiles"][-1]:.4f} | '
            f'{r["raw_rating_metrics"]["RMSE"]:.4f} | {r["raw"]["outside_fraction"]:.2%} |')
    lines += ['', 'В исходной OLS clipping скрывал не только завышения, но и сильные отрицательные '
        'выбросы около −62.45. Они обнаружены повторным расчётом архивных весов с архивным кодом '
        'признаков, а не современной схемой. Нормы коэффициентов и крупнейшие веса OLS/Ridge '
        'в новых масштабированных координатах сохранены в diagnostics.json; коррелирующие веса '
        'нельзя трактовать как причинную важность.', '',
        '## Выбор архитектуры и признаки переобучения', '',
        '| Архитектура | alpha | Train RMSE | Validation RMSE | Ранний temporal RMSE | Среднее для выбора |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for e in experiments:
        if e['model']=='mlp':
            lines.append(f'| {e["params"]["architecture"]} | {e["params"]["alpha"]} | {e["train"]["RMSE"]:.4f} | '
                f'{e["validation"]["RMSE"]:.4f} | {e["earlier_temporal_validation"]["RMSE"]:.4f} | {e["selection_mean_RMSE"]:.4f} |')
    selected=metrics['models']['mlp']['selected_params']
    lines += ['',f'Выбрано: `{selected}`. Train-ошибка является in-sample и не оценивает обобщение. '
        'Разрыв train/validation включает переобучение и временной сдвиг; без отдельного опыта нельзя '
        'приписать его только одному фактору. Early stopping использует случайную внутреннюю часть train, '
        'а окончательный выбор — внешние временные периоды. Это не полноценное вложенное temporal CV.', '',
        '## Сравнение всех методов', '',
        '| Метод | Validation RMSE до | Validation RMSE после | Test RMSE до | Test RMSE после | Test NDCG до | Test NDCG после | Raw вне [0.5,5], test |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,new in metrics['models'].items():
        prior=old['models'].get(name)
        ov=f'{prior["validation"]["RMSE"]:.4f}' if prior else '—'
        ot=f'{prior["test"]["RMSE"]:.4f}' if prior else '—'
        on=f'{prior["test"]["NDCG@10"]:.4f}' if prior else '—'
        lines.append(f'| {name} | {ov} | {new["validation"]["RMSE"]:.4f} | {ot} | {new["test"]["RMSE"]:.4f} | '
            f'{on} | {new["test"]["NDCG@10"]:.4f} | {new["test"]["raw"]["outside_fraction"]:.2%} |')
    lines += ['', 'У XGBoost validation RMSE ухудшилась с 0.9816 до 0.9833, несмотря на небольшое '
        'улучшение test RMSE. Его test NDCG тоже снизилась (0.7237 → 0.7222). '
        'У OLS validation почти не изменилась, а test NDCG стала ниже прежней. '
        'Content-Based проиграл popularity и по RMSE, и по NDCG. Эти результаты не скрываются.', '',
        'Content-Based Filtering использует cosine similarity подписанного профиля жанров и '
        'TF-IDF-тегов с содержимым кандидата. Профиль взвешивается оценками минус 3. Фиксированный '
        'rating proxy: user_mean + 0.8×genre_cosine + 0.2×tag_cosine. Это прозрачная эвристика '
        'без обучения коэффициентов, а не калиброванная модель звёзд. Её слабая RMSE допустима '
        'как честный результат сравнения; rating proxy и clipping одинаково применяются при оценке и выдаче.', '',
        'Observed-candidate reranking сохранён: ранжируются только фильмы пользователя с известной '
        'оценкой в отложенном периоде, релевантность rating≥4. Метрики усредняются по пользователям '
        'с минимум 10 кандидатами и хотя бы одним релевантным. Все модели используют одни строки; '
        'сортировка по clipped-прогнозу и затем movieId. Отсутствие оценки не считается отрицательным '
        'сигналом. Это проверка reranking с exposure bias, не измерение full-catalog retrieval.', '',
        '## Персонализация: ablation', '',
        '| Модель | Validation: фильм | Validation: фильм + пользователь | Test: фильм | Test: фильм + пользователь |',
        '|---|---:|---:|---:|---:|']
    for name,a in diagnostics['ablation'].items():
        lines.append(f'| {name} | {a["movie_only"]["validation"]["RMSE"]:.4f} | {a["movie_and_user"]["validation"]["RMSE"]:.4f} | '
            f'{a["movie_only"]["test"]["RMSE"]:.4f} | {a["movie_and_user"]["test"]["RMSE"]:.4f} |')
    lines += ['', 'В movie-only удалены user mean/count, жанровые и теговые предпочтения и все взаимодействия. '
        'Исторические статистики фильма сохранены. Строки, seed и выбранные параметры совпадают. '
        'Это условная ablation выбранной конфигурации; movie-only не получил отдельный подбор параметров, '
        'поэтому таблица не доказывает превосходство над оптимально настроенным movie-only подходом. '
        'На validation персональные признаки помогли всем трём моделям, но на старом test '
        'Ridge и MLP с ними немного хуже movie-only по RMSE. Польза персонализации зависит '
        'от периода и модели; универсального улучшения эксперимент не показал.', '',
        '## Демонстрация и поведение за пределами train-поддержки', '',
        '| Метод | Общих фильмов Top-10 | Одинаковый порядок | Raw max: психологический | Raw max: action |',
        '|---|---:|---|---:|---:|']
    for name,c in demo['comparison'].items():
        a=demo['psychological_thrillers']['raw_prediction_diagnostics'][name]
        b=demo['action_films']['raw_prediction_diagnostics'][name]
        lines.append(f'| {name} | {c["shared_top10"]} | {c["same_order"]} | {a["quantiles"][-1]:.4f} | {b["quantiles"][-1]:.4f} |')
    lines += ['', 'Сохранены исходные и clipped-прогнозы, квантили распределений, доля выходов за '
        'диапазон и OOD-диагностика для двух demo-профилей, а также all-high/all-low историй. '
        'OOD проверяется по выходу из marginal train-диапазонов и максимальному z-score; новая '
        'комбинация признаков может быть неизвестной даже внутри всех marginal-диапазонов. '
        'Устранение наблюдённых выбросов не гарантирует ограниченные сырые прогнозы для всех будущих профилей.', '',
        '## Cold start и выбранные жанры', '',
        f'Сопоставимая группа: {diagnostics["cold_cohort"]["user_count"]} пользователей, '
        f'{diagnostics["cold_cohort"]["query_rows"]} одних и тех же будущих оценок. '
        f'Исключены из сравнения 5/10/20 пользователи без 20 pre-test оценок: '
        f'{diagnostics["cold_cohort"]["excluded_cold_users_without_20"]}. '
        'Все пользователи этой группы полностью исключены из обучения и фоновых тегов/статистик.', '',
        '| Метод | RMSE: первые 5 | RMSE: первые 10 | RMSE: первые 20 |', '|---|---:|---:|---:|']
    for name,r in metrics['models'].items():
        values=[f'{r[f"cold_{n}"]["RMSE"]:.4f}' if 'RMSE' in r[f'cold_{n}'] else 'недоступно' for n in [5,10,20]]
        lines.append(f'| {name} | '+ ' | '.join(values)+' |')
    lines += ['', 'При переходе с 10 на 20 начальных оценок RMSE всех персональных методов здесь '
        'ухудшилась; большее число ранних оценок не гарантирует более актуальный профиль для поздних '
        'целей. Это возможное влияние изменения вкусов/состава истории, а не установленная причина. '
        'У XGBoost результаты первых 5/10 также чуть хуже v1: 0.7954/0.7407 вместо 0.7905/0.7401 '
        'на той же группе. Более ранние оценки по-прежнему не добавляются в глобальную статистику.', '',
        'При менее пяти оценках recommend принимает favorite_genres и сортирует исторически '
        'популярные фильмы внутри объединения выбранных жанров. Без жанров используется общий baseline. '
        'При пяти и более оценках применяется выбранная модель и история; явный список жанров уже '
        'не ограничивает каталог. Неизвестные жанры отклоняются. Предпочтения сохраняются в UserSession. '
        'Качество явно выбранных жанров не измерено на MovieLens: таких предпочтений в датасете нет, '
        'поэтому они не выводятся из будущих тестовых оценок. Для этого поведения проверены контракты '
        'и показаны cold-demo примеры, без выдуманных quality-метрик.', '',
        '## Coverage, diversity и различия профилей', '',
        '| Метод | Catalog coverage | Intra-list diversity | Межпрофильная Jaccard distance |', '|---|---:|---:|---:|']
    for name,r in diagnostics['catalog_list_properties'].items():
        lines.append(f'| {name} | {r["catalog_coverage"]:.2%} | {r["mean_intra_list_diversity"]:.4f} | '
            f'{r["mean_pairwise_personalization_jaccard_distance"]:.4f} |')
    lines += ['', diagnostics['catalog_protocol'], '',
        'Coverage — доля каталога, попавшая хотя бы в один Top-10. Diversity — среднее попарное '
        'cosine-расстояние genre+tag векторов внутри списка. Персонализация — среднее расстояние '
        'Jaccard между списками разных профилей. Оценки отсутствующих фильмов не используются. '
        'Эти показатели описывают списки и не заменяют релевантность. Даже baseline может немного '
        'различаться между пользователями из-за исключения уже оценённого. Размер выборки профилей '
        'ограничивает coverage и точность этих оценок.', '',
        '## Стабильность и ограничения', '',
        '| Метод | Validation RMSE mean по seeds | std | Среднее std прогноза |', '|---|---:|---:|---:|']
    for name,s in diagnostics['seed_stability'].items():
        lines.append(f'| {name} | {s["RMSE_mean"]:.4f} | {s["RMSE_std"]:.4f} | {s["mean_prediction_std_across_seeds"]:.4f} |')
    lines += ['', 'Три seed — ограниченная проверка случайности обучения, а не доверительный интервал '
        'качества на всей популяции. Ранний временной опыт дополнительно показывает чувствительность '
        'к периоду данных. Ridge детерминирована; её повторы служат проверкой воспроизводимости. '
        'Параметры не менялись после измерения стабильности или просмотра нового test.', '',
        '## Корректность и запуск', '',
        'Проверены: строго более ранние оценки в train-признаках; атомарность групп одинаковых '
        'timestamps; запрет разделения группы между stream-вызовами и движения состояния назад; '
        'время тегов; отсутствие cold-авторов в словаре; неизменность признаков при изменении будущих '
        'target; совпадение сохранённого и заново построенного профиля при поздних тегах; одинаковый '
        'feature path обучения/прогноза; сериализация; Ridge и content; жанровый fallback и переход '
        'после пяти оценок; фиксированный clipping с раскрытием raw; формулы метрик и списочных свойств.', '',
        'Команды: `python -m ml.train`, `python -m ml.demo`, `python -m ml.final_audit`, `python -m ml.improvement_report`, '
        '`python -m pytest tests -q`. Запуск из корня CineMatch с установленными requirements.txt. '
        'Модели CPU, до четырёх потоков. Плотная user×movie матрица не создаётся. '
        'Следующий этап — независимая новая временная выборка или другой заранее отложенный набор; '
        'затем backend. Frontend не разрабатывался.', '',
    ]
    (REPORTS/'improvement_report.md').write_text('\n'.join(lines),encoding='utf-8')
    labels=['popularity','linear','mlp','xgboost']
    plt.figure(figsize=(9,4))
    plt.bar(np.arange(4)-.18,[old['models'][n]['test']['RMSE'] for n in labels],.36,label='v1')
    plt.bar(np.arange(4)+.18,[metrics['models'][n]['test']['RMSE'] for n in labels],.36,label='v2')
    plt.xticks(range(4),labels); plt.ylabel('RMSE (inspected test; descriptive)'); plt.legend(); save_plot('before_after_rmse')
    print('Saved reports/improvement_report.md')

if __name__=='__main__':
    main()
