"""CPU experiments; selection uses validation and an earlier temporal train fold.

The inspected test is only a descriptive comparison. Subdividing previously
evaluated data cannot create a pristine holdout.
"""
import os
for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
    os.environ.setdefault(variable, '4')
import json
import platform
import time
import warnings
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import sklearn
import xgboost
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from threadpoolctl import threadpool_limits
from xgboost import XGBRegressor
from .config import ROOT, MODELS, PROCESSED, REPORTS, SEED, setup, save_json, save_plot
from .preprocessing import load_data, split_data
from .feature_engineering import FeatureBuilder
from .evaluate import PopularityBaseline, predict, rating_metrics, ranking_metrics, raw_diagnostics, catalog_metrics
from .estimators import StableScaler, ColumnSubset, ContentBased
from .diagnostics import feature_diagnostics, shift_diagnostics, original_predictions
from .pca_analysis import run as pca
from .eda import run as eda

def log(message):
    print(message, flush=True)

def make_model(name, params=None, seed=SEED, columns=None):
    params = params or {}
    if name == 'popularity':
        model = PopularityBaseline()
    elif name == 'content':
        model = ContentBased()
    elif name in ['linear', 'ridge']:
        estimator = LinearRegression() if name == 'linear' else Ridge(alpha=params['alpha'])
        model = make_pipeline(StableScaler(), estimator)
    elif name == 'mlp':
        model = make_pipeline(StableScaler(), MLPRegressor(
            hidden_layer_sizes=tuple(params['architecture']), alpha=params['alpha'],
            learning_rate_init=.001, batch_size=512, max_iter=100,
            activation='relu', solver='adam', early_stopping=True, validation_fraction=.12,
            n_iter_no_change=8, random_state=seed))
    elif name == 'xgboost':
        model = XGBRegressor(**params, objective='reg:squarederror', tree_method='hist',
                             device='cpu', n_jobs=4, random_state=seed)
    else:
        raise ValueError(name)
    return make_pipeline(ColumnSubset(columns), model) if columns is not None else model

def fit(model, X, y):
    start = time.perf_counter()
    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=4):
        warnings.simplefilter('always')
        model.fit(X, y)
    return time.perf_counter() - start, sorted(set(str(w.message) for w in caught))

def evaluate(model, X, rows):
    raw = model.predict(X)
    clipped = np.clip(raw, .5, 5)
    return rating_metrics(rows.rating, clipped) | ranking_metrics(rows, clipped) | {
        'raw': raw_diagnostics(raw), 'raw_rating_metrics': rating_metrics(rows.rating, raw)}

def build_features(tables, train, val, cutoff):
    builder = FeatureBuilder(tables['movies'], tables['tags'], train, cutoff)
    X = builder.stream(train)
    builder.advance_tags(cutoff)
    return builder, X, builder.frozen_features(val)

def charts(models, results, X, rows, names, diagnostics):
    labels = list(models)
    for metric in ['MAE', 'RMSE']:
        plt.figure(figsize=(9, 4)); plt.bar(labels, [results[n]['test'][metric] for n in labels])
        plt.ylabel(metric + ' (previously inspected test)'); save_plot(metric.lower() + '_comparison')
    plt.figure(figsize=(10, 4))
    for i, metric in enumerate(['Precision@10', 'Recall@10', 'NDCG@10']):
        plt.bar(np.arange(len(labels))+(i-1)*.25, [results[n]['test'][metric] for n in labels], .25, label=metric)
    plt.xticks(np.arange(len(labels)), labels); plt.legend(); save_plot('ranking_comparison')
    plt.figure(figsize=(7, 4)); plt.plot(models['mlp'][-1].loss_curve_)
    plt.xlabel('Epoch'); plt.ylabel('MLP training loss'); save_plot('mlp_loss')
    importance = models['xgboost'].feature_importances_
    idx = np.argsort(importance)[-20:]
    plt.figure(figsize=(9, 7)); plt.barh(np.array(names)[idx], importance[idx]); save_plot('xgboost_importance')
    fig, axes = plt.subplots(2, 3, figsize=(14, 9))
    for ax, name in zip(axes.flat, labels):
        ax.hexbin(rows.rating, predict(models[name], X), gridsize=25, mincnt=1)
        ax.plot([.5,5], [.5,5], 'r--'); ax.set(title=name,xlabel='Actual',ylabel='Predicted')
    save_plot('actual_vs_predicted')
    plt.figure(figsize=(10, 5))
    for name in ['linear','ridge','mlp']:
        plt.hist(models[name].predict(X),bins=70,histtype='step',label=name,density=True)
    plt.axvline(.5,color='black',ls='--'); plt.axvline(5,color='black',ls='--')
    plt.xlabel('Raw prediction on previously inspected test'); plt.legend(); save_plot('raw_prediction_distribution')
    plt.figure(figsize=(9, 4))
    for i, variant in enumerate(['movie_only','movie_and_user']):
        plt.bar(np.arange(3)+(i-.5)*.35,
            [diagnostics['ablation'][n][variant]['validation']['RMSE'] for n in ['ridge','mlp','xgboost']],.35,label=variant)
    plt.xticks(range(3),['ridge','mlp','xgboost']); plt.ylabel('Validation RMSE'); plt.legend(); save_plot('personalization_ablation')

def main():
    setup()
    if not (ROOT/'baseline_v1'/'reports'/'metrics.json').exists():
        raise RuntimeError('Preserve original results in baseline_v1 before running improvement experiments')
    tables = load_data()
    splits = split_data(tables['ratings'])
    train, val, test = [splits[k] for k in ['train','validation','test']]
    eda(tables)
    fold_cutoff = int(train.timestamp.iloc[int(.8*len(train))])
    early = train[train.timestamp<fold_cutoff].copy()
    later = train[train.timestamp>=fold_cutoff].copy()
    log('Building earlier temporal development fold (independent vocabulary and history)...')
    inner_builder, Xi, Xiv = build_features(tables,early,later,fold_cutoff)
    log('Building main temporal training features...')
    builder, Xtrain, Xval = build_features(tables,train,val,splits['validation_start'])
    pca(builder,set(train.movieId))
    np.savez_compressed(PROCESSED/'development_features.npz',train=Xtrain,validation=Xval,inner_train=Xi,inner_validation=Xiv)
    joblib.dump(builder,PROCESSED/'train_snapshot.joblib',compress=3)
    save_json(REPORTS/'split.json',{k:v for k,v in splits.items() if not isinstance(v,pd.DataFrame)} |
        {'rows':{k:len(v) for k,v in splits.items() if isinstance(v,pd.DataFrame)},
         'inner_fold_cutoff':fold_cutoff,'inner_fold_rows':[len(early),len(later)]})
    log(f'Feature matrices: {Xtrain.shape}; earlier fold={Xi.shape}')
    experiments, models, selected = [], {}, {}
    candidates = {
        'popularity':[{}], 'content':[{}], 'linear':[{}],
        'ridge':[{'alpha':a} for a in [1.,100.,1000.]],
        'mlp':[{'architecture':list(shape),'alpha':a} for shape in [(32,16),(64,32),(64,32,16)] for a in [.1,1.,10.]],
        'xgboost':[dict(n_estimators=450,max_depth=4,learning_rate=.05,subsample=.8,reg_lambda=5.)],
    }
    for name,configs in candidates.items():
        best = float('inf')
        for params in configs:
            model = make_model(name,params)
            seconds,caught = fit(model,Xtrain,train.rating.to_numpy())
            main_result = evaluate(model,Xval,val)
            inner_model = make_model(name,params)
            inner_seconds,inner_warnings = fit(inner_model,Xi,early.rating.to_numpy())
            inner_result = evaluate(inner_model,Xiv,later)
            score = (main_result['RMSE']+inner_result['RMSE'])/2
            record = {'model':name,'params':params,'validation':main_result,'earlier_temporal_validation':inner_result,
                'selection_mean_RMSE':score,'fit_seconds':seconds,'earlier_fit_seconds':inner_seconds,
                'warnings':caught+inner_warnings,'train':evaluate(model,Xtrain,train)}
            experiments.append(record)
            log(f'{name} {params}: val={main_result["RMSE"]:.4f}, earlier={inner_result["RMSE"]:.4f}, mean={score:.4f}')
            if score<best:
                models[name],selected[name],best = model,record,score
            save_json(REPORTS/'experiments.json',experiments)
    # All parameters are frozen before consulting the old test.
    save_json(REPORTS/'selection.json',{'criterion':'Equal-weight mean RMSE on main validation and earlier TRAIN temporal holdout',
        'test_used_for_selection':False,'pristine_holdout_available':False,'selected':{n:r['params'] for n,r in selected.items()}})
    diagnostics = {'original_demo':json.loads((ROOT/'baseline_v1'/'raw_serving_diagnostics.json').read_text(encoding='utf-8')),
        'feature_audit':feature_diagnostics(Xtrain,builder.names,models['ridge'][0]),
        'selection':json.loads((REPORTS/'selection.json').read_text()),
        'audit':{'training_rows_use_strict_past':True,'equal_timestamps_committed_as_group':True,
            'query_tag_profile_recomputed_identically_in_all_paths':True,'tag_vocabulary_and_transforms_fit_on_training_only':True,
            'no_pristine_control':'All original test and cold labels were evaluated in v1; no subset is claimed pristine.'}}
    # Do not choose the best seed. Report all fixed replicates on validation only.
    stability = {}
    for name in ['ridge','mlp','xgboost']:
        replicates,predictions = [],[]
        for seed in [42,7,123]:
            model = models[name] if seed==42 else make_model(name,selected[name]['params'],seed)
            if seed!=42:
                fit(model,Xtrain,train.rating.to_numpy())
            pred = predict(model,Xval); predictions.append(pred)
            replicates.append({'seed':seed,'validation':rating_metrics(val.rating,pred)|ranking_metrics(val,pred)})
        stability[name] = {'replicates':replicates,
            'RMSE_mean':float(np.mean([r['validation']['RMSE'] for r in replicates])),
            'RMSE_std':float(np.std([r['validation']['RMSE'] for r in replicates])),
            'mean_prediction_std_across_seeds':float(np.std(predictions,axis=0).mean())}
    diagnostics['seed_stability'] = stability
    diagnostics['ablation'],movie_models = {},{}
    for name in ['ridge','mlp','xgboost']:
        model = make_model(name,selected[name]['params'],columns=builder.movie_columns())
        seconds,caught = fit(model,Xtrain,train.rating.to_numpy())
        movie_models[name] = model
        diagnostics['ablation'][name] = {
            'movie_only':{'validation':evaluate(model,Xval,val),'fit_seconds':seconds,'warnings':caught},
            'movie_and_user':{'validation':selected[name]['validation']},
            'protocol':'Same hyperparameters, rows, seed and item statistics; remove user/interaction columns. Conditional ablation, not separately tuned.'}
    log('Selection frozen; evaluating previously inspected test (descriptive comparison only)...')
    builder.stream(val,make_features=False)
    builder.advance_tags(splits['test_start'])
    Xtest = builder.frozen_features(test)
    results = {}
    for name,model in models.items():
        path = MODELS/f'{name}.joblib'; joblib.dump(model,path,compress=3)
        start = time.perf_counter()
        result = evaluate(model,Xtest,test)
        results[name] = {'validation':selected[name]['validation'],'earlier_temporal_validation':selected[name]['earlier_temporal_validation'],
            'test':result,'train':selected[name]['train'],'fit_seconds':selected[name]['fit_seconds'],
            'evaluation_seconds':time.perf_counter()-start,'prediction_rows':len(test),'model_bytes':path.stat().st_size,
            'selected_params':selected[name]['params']}
    for name,model in movie_models.items():
        diagnostics['ablation'][name]['movie_only']['test'] = evaluate(model,Xtest,test)
        diagnostics['ablation'][name]['movie_and_user']['test'] = results[name]['test']
        joblib.dump(model,MODELS/f'{name}_movie_only.joblib',compress=3)
    # Same cold users and future targets across all onboarding lengths.
    cold=splits['cold']; before=cold[cold.timestamp<splits['test_start']]
    eligible=sorted(before.groupby('userId').size().loc[lambda s:s>=20].index.tolist())
    cold_test=cold[(cold.timestamp>=splits['test_start'])&cold.userId.isin(eligible)]
    diagnostics['cold_cohort']={'users':eligible,'user_count':len(eligible),'query_rows':len(cold_test),
        'same_cohort_for_5_10_20':True,'excluded_cold_users_without_20':sorted(set(splits['cold_users'])-set(eligible))}
    for n in [5,10,20]:
        profiles={}
        for uid,rows in before[before.userId.isin(eligible)].groupby('userId'):
            h=list(rows.sort_values(['timestamp','movieId']).head(n)[['movieId','rating']].itertuples(index=False,name=None))
            profiles[int(uid)]=builder.profile_from_history(h)
        Xcold=builder.frozen_features(cold_test,profiles)
        for name,model in models.items():
            results[name][f'cold_{n}']=evaluate(model,Xcold,cold_test) if len(cold_test) else {'available':False}
    prep_path=MODELS/'features.joblib'; joblib.dump(builder,prep_path,compress=3)
    for name,model in models.items():
        start=time.perf_counter()
        predict(model,Xtest)
        results[name]['predict_seconds']=time.perf_counter()-start
    diagnostics['original_validation_test_raw']=original_predictions(tables,splits)
    probes={
        'psychological_thrillers':list(zip([47,593,2959,1036,589,377],[5.,5.,4.5,2.,2.5,1.5])),
        'action_films':list(zip([47,593,2959,1036,589,377],[2.,2.5,1.5,5.,5.,4.5])),
        'all_high':[(m,5.) for m in [1,2,3,4,5]],'all_low':[(m,.5) for m in [1,2,3,4,5]]}
    diagnostics['serving_probes']={}
    for key,history in probes.items():
        ids=builder.movies.movieId[(builder.movie_count>=5)&~builder.movies.movieId.isin([m for m,_ in history])]
        X=builder.features(ids,builder.profile_from_history(history))
        diagnostics['serving_probes'][key]={'shift':shift_diagnostics(X,Xtrain,models['mlp'][0],builder.names),
            'models':{name:raw_diagnostics(model.predict(X)) for name,model in models.items()}}
    eligible_ids=builder.movies.movieId[builder.movie_count>=5].tolist()
    lists={name:[] for name in models}
    for uid in eligible:
        h=list(before[before.userId==uid].head(10)[['movieId','rating']].itertuples(index=False,name=None))
        ids=[m for m in eligible_ids if m not in {i for i,_ in h}]
        X=builder.features(ids,builder.profile_from_history(h))
        for name,model in models.items():
            pred=predict(model,X); order=np.lexsort((np.asarray(ids),-pred))[:10]
            lists[name].append(np.asarray(ids)[order].tolist())
    diagnostics['catalog_list_properties']={name:catalog_metrics(items,builder,eligible_ids) for name,items in lists.items()}
    diagnostics['catalog_protocol']='Full catalog with >=5 historical ratings at test start; same cold users, first 10 ratings, exclude onboarding. No relevance assigned to unlabelled films.'
    save_json(REPORTS/'diagnostics.json',diagnostics)
    save_json(REPORTS/'metrics.json',{'protocol':{
        'split':'Original global timestamp splits and disjoint cold users retained',
        'selection':'Mean validation RMSE + earlier temporal holdout within train; test not used',
        'test_status':'Previously inspected descriptive comparison; no pristine control available',
        'validation':'Frozen train background; no validation labels in its own features',
        'test':'Frozen train+validation background; weights and transforms train only',
        'ranking':'Observed-candidate reranking; >=10 observed candidates and >=1 rating>=4; macro average; clipped ties by movieId',
        'cold':'Matched users with >=20 pre-test ratings, first 5/10/20 only; fixed future targets','clipping':[.5,5.],'seed':42},
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'xgboost':xgboost.__version__},
        'feature_count':len(builder.names),'preprocessing_bytes':prep_path.stat().st_size,'cold_rows':len(cold_test),'models':results})
    charts(models,results,Xtest,test,builder.names,diagnostics)
    pd.DataFrame({n:r['test'] for n,r in results.items()}).T.to_csv(REPORTS/'comparison.csv')
    log('Done: six models, diagnostics and ablation. Run ml.demo and ml.improvement_report.')

if __name__=='__main__':
    with threadpool_limits(limits=4):
        main()
