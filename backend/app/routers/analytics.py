from fastapi import APIRouter,Request,Query
from ..dependencies import ML
from ml.estimators import MODEL_NAMES
from ..schemas import AnalyticsOut,ModelRegistryOut

router=APIRouter(prefix='/api/ml',tags=['ML analytics'])

@router.get('/models',response_model=ModelRegistryOut)
def models(request:Request):
    service=request.app.state.analytics
    report=service.data.get('metrics') or {}
    diagnostics=service.data.get('diagnostics') or {}
    return {'default_model':'xgboost','ml_ready':request.app.state.ml.ready,
        'models':[{'name':name,'loaded':request.app.state.ml.ready,
            'metrics':report.get('models',{}).get(name),
            'architecture':([request.app.state.ml.recommender.models['mlp'][-1].coefs_[0].shape[0]]+
                [layer.shape[1] for layer in request.app.state.ml.recommender.models['mlp'][-1].coefs_])
                if name=='mlp' and request.app.state.ml.ready else None,
            'catalog_list_properties':diagnostics.get('catalog_list_properties',{}).get(name)} for name in MODEL_NAMES],
        'limitations':service.envelope('metrics')['limitations']}

@router.get('/metrics',response_model=AnalyticsOut)
def metrics(request:Request):
    service=request.app.state.analytics
    return service.envelope('metrics',{'current':service.data.get('metrics'),'baseline_v1':service.data.get('baseline_v1')})

@router.get('/experiments',response_model=AnalyticsOut)
def experiments(request:Request):
    return request.app.state.analytics.envelope('experiments')

@router.get('/dataset',response_model=AnalyticsOut)
def dataset(request:Request):
    service=request.app.state.analytics
    return service.envelope('eda',{'eda':service.data.get('eda'),'split':service.data.get('split')})

@router.get('/pca',response_model=AnalyticsOut)
def pca(request:Request,limit:int=Query(500,ge=1,le=2000),offset:int=Query(0,ge=0,le=100000)):
    runtime=request.app.state.ml
    points=None
    if runtime.pca_points is not None:
        points=[{'movie_id':int(mid),'pc1':float(point[0]),'pc2':float(point[1])} for mid,point in
                zip(runtime.pca_movie_ids[offset:offset+limit],runtime.pca_points[offset:offset+limit])]
    service=request.app.state.analytics
    return service.envelope('pca',{'summary':service.data.get('pca'),'points':points,
        'points_unavailable_reason':runtime.pca_error or runtime.error,'offset':offset,'limit':limit,
        'coordinate_source':'Saved PCA/scaler applied to the matching train snapshot, without fitting'})

@router.get('/feature-importance',response_model=AnalyticsOut)
def feature_importance(request:Request,ml:ML):
    with ml.inference() as rec:
        importance=rec.models['xgboost'].feature_importances_
        data=sorted([{'feature':name,'importance':float(value)} for name,value in zip(rec.builder.names,importance)],
                    key=lambda x:x['importance'],reverse=True)
    return request.app.state.analytics.envelope('metrics',{'model':'xgboost','importance_type':'gain',
        'features':data,'interpretation':'Model feature gain is not causal importance or an individual prediction explanation.'})

@router.get('/loss',response_model=AnalyticsOut)
def loss(request:Request):
    service=request.app.state.analytics
    diag=service.data.get('diagnostics') or {}
    return service.envelope('diagnostics',diag.get('mlp_training'))

@router.get('/diagnostics',response_model=AnalyticsOut)
def diagnostics(request:Request):
    return request.app.state.analytics.envelope('diagnostics')

@router.get('/cold-start',response_model=AnalyticsOut)
def cold_start(request:Request):
    service=request.app.state.analytics
    report=service.data.get('metrics') or {}; diag=service.data.get('diagnostics') or {}
    return service.envelope('metrics',{'cohort':diag.get('cold_cohort'),'models':{name:{
        f'cold_{n}':value.get(f'cold_{n}') for n in [5,10,20]} for name,value in report.get('models',{}).items()}})

@router.get('/ablation',response_model=AnalyticsOut)
def ablation(request:Request):
    service=request.app.state.analytics
    return service.envelope('diagnostics',(service.data.get('diagnostics') or {}).get('ablation'))
