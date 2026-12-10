export type ModelName = 'popularity' | 'content' | 'linear' | 'ridge' | 'mlp' | 'xgboost';
export const MODELS: ModelName[] = ['xgboost', 'mlp', 'linear', 'ridge', 'content', 'popularity'];
export const MODEL_LABELS: Record<ModelName, string> = { xgboost: 'XGBoost', mlp: 'MLP', linear: 'Сызықтық регрессия', ridge: 'Ridge регрессиясы', content: 'Контенттік сүзгілеу', popularity: 'Танымалдық моделі' };
export interface User { id: number; username: string; email: string; created_at: string }
export interface Token { access_token: string; token_type: string; expires_in: number }
export interface Movie {
  title_ru?: string | null; title_en?: string | null; original_title?: string | null; release_date?: string | null; tmdb_status?: string | null; overview_language?: string | null;
  movie_id: number; title: string; release_year: number | null; genres: string[];
  historical_rating: number | null; historical_rating_count: number; tmdb_id: number | null; imdb_id: string | null;
  poster_url: string | null; backdrop_url: string | null; overview: string | null; runtime: number | null; cast: string[] | null; director: string | null;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface Rate { movie_id: number; rating: number }
export interface Rating extends Rate { id: number; created_at: string; updated_at: string }
export interface Preferences { preferred_genres: string[]; selected_model: ModelName }
export interface PreferenceProfile { rating_count: number; mean_rating: number | null; genre_means: Record<string, number> }
export interface Profile extends Preferences { user_id: number; username: string; preference_profile: PreferenceProfile; ratings: Rate[] }
export interface Statistics { rating_count: number; mean_rating: number | null; rating_distribution: Record<string, number>; favorites_count: number; watchlist_count: number }
export interface CollectionItem { movie: Movie; created_at: string }
export type CollectionKind = 'favorites' | 'watchlist';
export interface Prediction { movie: Movie; rank: number | null; predicted_rating: number; raw_predicted_rating: number; requested_model: ModelName; used_method: ModelName; cold_start: boolean; explanation: string; explanation_type: string }
export interface Recommendations { requested_model: ModelName; used_method: ModelName; cold_start: boolean; rating_count: number; items: Prediction[] }
export interface Similar { movie: Movie; cosine_similarity: number }
export interface DemoProfile { preferred_genres: string[]; history: Rate[]; model: ModelName }
export interface DemoProfileOut { preference_profile: PreferenceProfile; recommendations: Recommendations; popularity: Recommendations; genre_filter: Movie[]; eligible_candidate_count: number }
export interface DemoResult { first: DemoProfileOut; second: DemoProfileOut; shared_top10: number; common_candidate_count: number; protocol: string }
export interface Envelope<T> { available: boolean; data: T | null; limitations: string[]; unavailable_reason: string | null }
export interface Scores { MAE: number; MSE: number; RMSE: number; R2: number; 'Precision@10': number; 'Recall@10': number; 'NDCG@10': number; ranking_users?: number }
export interface ModelMetrics { validation: Scores; test: Scores; train?: Scores; fit_seconds: number; predict_seconds: number; model_bytes: number; selected_params: Record<string, number | number[]>; cold_5?: Scores; cold_10?: Scores; cold_20?: Scores }
export interface MetricsReport { models: Partial<Record<ModelName, ModelMetrics>>; protocol: Record<string, unknown>; feature_count: number; cold_rows: number }
export interface ListProperties { catalog_coverage: number; mean_intra_list_diversity: number; mean_pairwise_personalization_jaccard_distance: number; profiles: number }
export interface Registry { default_model: ModelName; ml_ready: boolean; limitations: string[]; models: { name: ModelName; loaded: boolean; metrics: ModelMetrics | null; catalog_list_properties: ListProperties | null; architecture: number[] | null }[] }
export interface Dataset { eda: { movies: { shape: number[] }; ratings: { shape: number[] }; rating_distribution: Record<string, number>; genre_movie_counts: Record<string, number>; ratings_per_userId: { count: number } } | null; split: { rows: Record<string, number>; cold_users: number[] } | null }
export interface PCA { summary: { explained_variance_ratio: number[]; cumulative_explained_variance: number[]; two_components: number; fit_movies: number } | null; points: { movie_id: number; pc1: number; pc2: number }[] | null; points_unavailable_reason: string | null }
export interface Importance { model: string; importance_type: string; features: { feature: string; importance: number }[] }
export interface Loss { epochs: number; training_objective_loss_curve: number[]; internal_validation_R2_curve: number[] }
export interface Cold { cohort: { user_count: number; query_rows: number } | null; models: Partial<Record<ModelName, { cold_5: Scores | null; cold_10: Scores | null; cold_20: Scores | null }>> }
export type Ablation = Partial<Record<'ridge' | 'mlp' | 'xgboost', { movie_only: { validation: Scores; test: Scores }; movie_and_user: { validation: Scores; test: Scores }; protocol: string }>>;
export interface Experiment { model: ModelName; params: Record<string, unknown>; validation: Scores; earlier_temporal_validation?: Scores; selection_mean_RMSE?: number; fit_seconds: number; warnings: string[] }
