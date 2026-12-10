"""Descriptive full-dataset EDA (never used to fit prediction features)."""
import matplotlib.pyplot as plt
from .config import REPORTS, save_json, save_plot, setup
from .preprocessing import load_data

def run(tables=None):
    setup()
    tables = tables or load_data()
    summary = {}
    for name, table in tables.items():
        summary[name] = {'shape': list(table.shape), 'dtypes': table.dtypes.astype(str).to_dict(),
                         'missing': table.isna().sum().to_dict(), 'duplicate_rows': int(table.duplicated().sum())}
    ratings = tables['ratings']
    summary['duplicate_rating_pairs'] = int(ratings.duplicated(['userId', 'movieId']).sum())
    summary['rating_distribution'] = ratings.rating.value_counts().sort_index().to_dict()
    genres = tables['movies'].genres.str.get_dummies(sep='|').sum().sort_values()
    summary['genre_movie_counts'] = genres.to_dict()
    for field in ['userId', 'movieId']:
        counts = ratings.groupby(field).size()
        summary[f'ratings_per_{field}'] = counts.describe().to_dict()
        counts.rename('rating_count').to_csv(REPORTS / f'ratings_per_{field}.csv')
        plt.figure(figsize=(7, 4))
        plt.hist(counts, bins=40, color='#5474a8')
        plt.yscale('log'); plt.xlabel(f'Ratings per {field}'); plt.ylabel('Frequency (log)')
        save_plot(f'ratings_per_{field}')
    plt.figure(figsize=(7, 4)); ratings.rating.value_counts().sort_index().plot.bar(color='#5474a8')
    plt.xlabel('Rating'); plt.ylabel('Count'); save_plot('rating_distribution')
    plt.figure(figsize=(8, 6)); genres.plot.barh(color='#5474a8')
    plt.xlabel('Movies (multi-genre counted in each genre)'); save_plot('genre_popularity')
    save_json(REPORTS / 'eda.json', summary)
    return summary

if __name__ == '__main__':
    run()
