"""Computed personalization demonstration, not prewritten recommendations."""
import json
import sys
from .config import REPORTS, save_json
from .recommender import Recommender
from .evaluate import raw_diagnostics

def main():
    # Windows redirected stdout may default to cp1251; MovieLens titles are UTF-8.
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    rec = Recommender()
    # Same six movies, same declared genres, opposite rating preferences.
    # Se7en, Silence of the Lambs, Fight Club, Die Hard, Terminator 2, Speed.
    ids = [47, 593, 2959, 1036, 589, 377]
    profiles = {'psychological_thrillers': list(zip(ids, [5., 5., 4.5, 2., 2.5, 1.5])),
                'action_films': list(zip(ids, [2., 2.5, 1.5, 5., 5., 4.5]))}
    output = {}
    for name, history in profiles.items():
        records = []
        for movie_id, rating in history:
            movie = rec.builder.movies.iloc[rec.builder.lookup[movie_id]]
            records.append({'movieId': movie_id, 'title': movie.title, 'rating': rating})
        output[name] = {'declared_genres': ['Thriller', 'Action'], 'history': records,
                        'profile': rec.preference_profile(history),
                        'recommendations': {model: rec.recommend(history, model, favorite_genres=['Thriller', 'Action']) for model in rec.models},
                        'raw_prediction_diagnostics': {model: raw_diagnostics(
                            rec.score_candidates(history, model)[0].raw_predicted_rating.to_numpy()) for model in rec.models}}
    # A conventional genre filter produces the same list for both users, since
    # the declared genres and the seen movie set are identical.
    baseline = rec.recommend(profiles['action_films'], 'popularity', top_k=10000)
    filtered = [r for r in baseline if set(r['genres'].split('|')) & {'Thriller', 'Action'}][:10]
    output['genre_filter_same_for_both'] = filtered
    differences = {}
    for model in rec.models:
        a, b = [output[name]['recommendations'][model] for name in profiles]
        list_a, list_b = [[r['movieId'] for r in rows] for rows in [a, b]]
        differences[model] = {'same_order': list_a == list_b,
                              'shared_top10': len(set(list_a) & set(list_b))}
    output['comparison'] = differences
    output['cold_genre_examples'] = {g: rec.recommend([], favorite_genres=[g]) for g in ['Action', 'Drama']}
    save_json(REPORTS / 'demo.json', output)
    text = json.dumps(output, ensure_ascii=False, indent=2)
    (REPORTS / 'demo.txt').write_text(text, encoding='utf-8')
    print(text)

if __name__ == '__main__':
    main()
