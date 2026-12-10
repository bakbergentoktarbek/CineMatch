import joblib
import numpy as np
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from .config import MODELS, REPORTS, save_json, save_plot

def run(builder, train_ids):
    ids = builder.movies.movieId.to_numpy()
    # Only item properties; no user statistics or identifiers.
    X = builder.features(ids, builder.empty_profile())
    columns = [0, 1, 5, 6] + list(range(10, 10 + len(builder.genres)))
    columns += list(range(10 + 3 * len(builder.genres), 10 + 3 * len(builder.genres) + builder.tag_dim))
    X = X[:, columns]
    mask = np.isin(ids, list(train_ids))
    scaler = StandardScaler().fit(X[mask])
    pca = PCA(random_state=42).fit(scaler.transform(X[mask]))
    points = pca.transform(scaler.transform(X))
    colors = np.argmax(builder.genre, axis=1)
    plt.figure(figsize=(8, 6))
    plt.scatter(points[:, 0], points[:, 1], c=colors, s=7, alpha=.45, cmap='tab20')
    plt.xlabel('PC1'); plt.ylabel('PC2'); plt.title('Movie features; color = first genre')
    save_plot('pca_scatter')
    ratio = pca.explained_variance_ratio_
    plt.figure(figsize=(8, 4)); plt.bar(np.arange(1, len(ratio) + 1), ratio)
    plt.xlabel('Principal component'); plt.ylabel('Explained variance ratio'); save_plot('pca_variance')
    plt.figure(figsize=(8, 4)); plt.plot(np.arange(1, len(ratio) + 1), np.cumsum(ratio))
    plt.xlabel('Number of components'); plt.ylabel('Cumulative explained variance'); save_plot('pca_cumulative')
    save_json(REPORTS / 'pca.json', {'explained_variance_ratio': ratio,
        'cumulative_explained_variance': np.cumsum(ratio), 'two_components': float(ratio[:2].sum()),
        'fit_movies': int(mask.sum()), 'feature_names': [builder.names[i] for i in columns]})
    joblib.dump({'scaler': scaler, 'pca': pca, 'columns': columns}, MODELS / 'pca.joblib')
