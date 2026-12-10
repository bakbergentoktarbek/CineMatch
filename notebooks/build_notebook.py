"""Generate a small executable notebook using saved results, without retraining."""
from pathlib import Path
import nbformat as nbf

root = Path(__file__).resolve().parent
nb = nbf.v4.new_notebook()
nb.metadata = {'kernelspec': {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'},
               'language_info': {'name': 'python', 'version': '3.11'}}
nb.cells = [
    nbf.v4.new_markdown_cell('# CineMatch: анализ данных и моделей\n\n'
        'Сначала выполните `python -m ml.download_dataset` и `python -m ml.train` из корня проекта. '
        'Этот notebook читает реальные сохранённые результаты, не переобучает модели и не подбирает параметры на test.'),
    nbf.v4.new_code_cell('from pathlib import Path\nimport json\nimport sys\nimport pandas as pd\n'
        'from IPython.display import display, Image\n'
        'ROOT = Path.cwd() if (Path.cwd() / "ml").exists() else Path.cwd().parent\n'
        'sys.path.insert(0, str(ROOT))\n'
        'def read(name):\n    return json.loads((ROOT / "reports" / name).read_text(encoding="utf-8"))'),
    nbf.v4.new_markdown_cell('## EDA\nПолный набор используется здесь только для описательного анализа.'),
    nbf.v4.new_code_cell('eda = read("eda.json")\n'
        'display(pd.DataFrame({name: {"rows": eda[name]["shape"][0], "columns": eda[name]["shape"][1], '
        '"duplicates": eda[name]["duplicate_rows"]} for name in ["movies", "ratings", "tags", "links"]}).T)\n'
        'for name in ["movies", "ratings", "tags", "links"]:\n'
        '    print(name, "dtypes:", eda[name]["dtypes"], "missing:", eda[name]["missing"])'),
    nbf.v4.new_code_cell('for name in ["rating_distribution", "genre_popularity", "ratings_per_userId", "ratings_per_movieId"]:\n'
        '    display(Image(filename=str(ROOT / "reports" / "figures" / f"{name}.png")))'),
    nbf.v4.new_markdown_cell('## Хронология и протокол\n'
        'Train-признаки строятся строго до целевого события. Validation и test используют замороженные снимки. '
        'Cold-пользователи целиком исключены из обучения. Ranking оценивает только observed-candidate reranking.'),
    nbf.v4.new_code_cell('metrics = read("metrics.json")\n'
        'display(read("split.json"))\ndisplay(metrics["protocol"])\n'
        'display(pd.DataFrame({name: result["test"] for name, result in metrics["models"].items()}).T)'),
    nbf.v4.new_code_cell('experiments = read("experiments.json")\n'
        'display(pd.DataFrame([{"model": e["model"], "params": e["params"], '
        '"validation_RMSE": e["validation"]["RMSE"], "fit_seconds": e["fit_seconds"], "warnings": e["warnings"]} '
        'for e in experiments]))'),
    nbf.v4.new_code_cell('for scenario in ["cold_5", "cold_10", "cold_20"]:\n'
        '    print(scenario)\n    display(pd.DataFrame({name: result[scenario] for name, result in metrics["models"].items()}).T)'),
    nbf.v4.new_code_cell('for name in ["mae_comparison", "rmse_comparison", "ranking_comparison", "mlp_loss", '
        '"xgboost_importance", "actual_vs_predicted", "raw_prediction_distribution", "personalization_ablation", "before_after_rmse"]:\n'
        '    display(Image(filename=str(ROOT / "reports" / "figures" / f"{name}.png")))'),
    nbf.v4.new_markdown_cell('## PCA\nPCA и scaler обучены только на train-фильмах и train-истории. '
        'Две координаты служат визуализации; PCA не предсказывает пользовательские оценки.'),
    nbf.v4.new_code_cell('display(read("pca.json"))\n'
        'for name in ["pca_scatter", "pca_variance", "pca_cumulative"]:\n'
        '    display(Image(filename=str(ROOT / "reports" / "figures" / f"{name}.png")))'),
    nbf.v4.new_markdown_cell('## Персонализация\nДва новых профиля с теми же жанрами и фильмами, но разными оценками.'),
    nbf.v4.new_code_cell('demo = read("demo.json")\ndisplay(demo["comparison"])\n'
        'for name in ["psychological_thrillers", "action_films"]:\n'
        '    print(name)\n    display(pd.DataFrame(demo[name]["history"]))\n'
        '    display(demo[name]["profile"])\n'
        '    for model, rows in demo[name]["recommendations"].items():\n'
        '        print(model)\n        display(pd.DataFrame(rows))'),
    nbf.v4.new_markdown_cell('## Ограничения\n'
        'Небольшие исторические данные, exposure bias, короткий словарь тегов, сдвиг во времени и '
        'замороженные профили ограничивают выводы. Подробное объяснение алгоритмов и формул — в `DEFENSE.md`. '
        'Победитель по RMSE может отличаться от победителя по NDCG; качество выдачи для реального пользователя требует отдельной проверки.'),
]
nb.cells.insert(6, nbf.v4.new_markdown_cell('**Ограничение:** test уже просмотрен в v1. '
    'Новый выбор параметров использует validation и более ранний temporal train holdout. '
    'Независимой новой контрольной выборки нет. Исходные результаты сохранены в baseline_v1.'))
nb.cells.extend([
    nbf.v4.new_markdown_cell('## Диагностика улучшений\nRaw-предсказания, variance, ablation, coverage и стабильность.'),
    nbf.v4.new_code_cell('diagnostics = read("diagnostics.json")\n'
        'display(pd.DataFrame(diagnostics["feature_audit"]["features"]).sort_values("variance").head(25))\n'
        'display(diagnostics["ablation"])\n'
        'display(diagnostics["seed_stability"])\n'
        'display(pd.DataFrame(diagnostics["catalog_list_properties"]).T)\n'
        'display(diagnostics["serving_probes"])')])
nbf.write(nb, root / 'cinematch_analysis.ipynb')
print('Notebook generated')
