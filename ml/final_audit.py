"""Verify and annotate saved artifacts; never select or refit a model."""
import hashlib
import json
import time
import joblib
import numpy as np
from threadpoolctl import threadpool_limits
from .config import ROOT, REPORTS, MODELS, save_json
from .preprocessing import load_data, split_data
from .evaluate import predict, rating_metrics

def main():
    archive=ROOT/'baseline_v1'
    manifest=json.loads((archive/'manifest.json').read_text(encoding='utf-8'))
    assert all(hashlib.sha256((archive/name).read_bytes()).hexdigest()==checksum for name,checksum in manifest.items())
    metrics=json.loads((REPORTS/'metrics.json').read_text(encoding='utf-8'))
    diagnostics=json.loads((REPORTS/'diagnostics.json').read_text(encoding='utf-8'))
    splits=split_data(load_data()['ratings'])
    builder=joblib.load(MODELS/'features.joblib')
    assert not set(builder.users)&set(splits['cold_users'])
    original=json.loads((archive/'reports'/'metrics.json').read_text(encoding='utf-8'))
    assert metrics['models']['popularity']['test']['RMSE']==original['models']['popularity']['test']['RMSE']
    X=builder.frozen_features(splits['test'])
    with threadpool_limits(limits=4):
        for name,result in metrics['models'].items():
            model=joblib.load(MODELS/f'{name}.joblib')
            start=time.perf_counter()
            pred=predict(model,X)
            elapsed=time.perf_counter()-start
            # Older execution measured the whole evaluation; correct only instrumentation.
            if 'evaluation_seconds' not in result:
                result['evaluation_seconds']=result['predict_seconds']
            result['predict_seconds']=elapsed
            assert abs(rating_metrics(splits['test'].rating,pred)['RMSE']-result['test']['RMSE'])<1e-12
    mlp=joblib.load(MODELS/'mlp.joblib')[-1]
    diagnostics['mlp_training']={
        'epochs':int(mlp.n_iter_),'training_objective_loss_curve':mlp.loss_curve_,
        'internal_validation_R2_curve':mlp.validation_scores_,
        'best_internal_validation_R2':float(mlp.best_validation_score_),
        'train_RMSE':metrics['models']['mlp']['train']['RMSE'],
        'external_temporal_validation_RMSE':metrics['models']['mlp']['validation']['RMSE'],
        'note':'In-sample train error and internal random early-stopping validation are not external temporal generalization metrics.'}
    diagnostics['linear_coefficients']={}
    for name in ['linear','ridge']:
        pipeline=joblib.load(MODELS/f'{name}.joblib')
        coefficients=pipeline[-1].coef_
        names=np.asarray(builder.names)[pipeline[0].support_]
        top=np.argsort(np.abs(coefficients))[-10:][::-1]
        diagnostics['linear_coefficients'][name]={
            'standardized_coefficient_L2':float(np.linalg.norm(coefficients)),
            'largest_absolute_coefficients':[{'feature':names[i],'coefficient':float(coefficients[i])} for i in top],
            'note':'Coefficients are in the retained StableScaler feature coordinates; correlated-feature weights are not causal importance.'}
    diagnostics['artifact_audit']={'baseline_manifest_files_verified':len(manifest),
        'all_six_saved_models_reproduce_reported_test_RMSE':True,'disjoint_cold_users_confirmed':True,
        'prediction_timing':'One batch predict including clipping, excluding feature extraction, metric calculation and I/O; four threads',
        'test_recomputation':'Consistency check only; no weights or hyperparameters changed'}
    save_json(REPORTS/'metrics.json',metrics)
    save_json(REPORTS/'diagnostics.json',diagnostics)
    print('Original archive verified; saved models reproduce all six RMSE values; prediction timing audited.')

if __name__=='__main__':
    main()
