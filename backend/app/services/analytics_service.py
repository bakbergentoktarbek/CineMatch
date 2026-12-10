"""Read saved reports once. Missing facts remain unavailable, never synthesized."""
import json
import logging
from ..config import ROOT

LIMITATIONS = [
    'Observed-candidate reranking тек кейінге қалдырылған белгілі бағаларды бағалайды; бағасы жоқ фильмдер теріс мысал емес.',
    'Cold Start сәйкестендірілген 10 пайдаланушыдан тұратын шағын топта өлшенді.',
    'Бұрынғы Test қаралған; қайталанған нәтижелер тәуелсіз бақылау емес, сипаттамалық салыстыру болып саналады.',
    'Coverage пен diversity бағаланбаған фильмдердің ұнауын емес, ұсыным тізімдерін сипаттайды.',
]
UNSET=object()

class AnalyticsService:
    def __init__(self,settings):
        self.data={}; self.errors={}
        for name in ['metrics','diagnostics','experiments','eda','pca','split']:
            self.read(name,settings.reports_dir/f'{name}.json')
        self.read('baseline_v1',ROOT/'baseline_v1'/'reports'/'metrics.json')

    def read(self,name,path):
        try:
            self.data[name]=json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):
            logging.getLogger(__name__).warning('Analytics report unavailable: %s',name)
            self.data[name]=None
            self.errors[name]=f'{name} есебі қолжетімсіз'

    def envelope(self,name,data=UNSET):
        value=self.data.get(name) if data is UNSET else data
        return {'available':value is not None,'data':value,'limitations':LIMITATIONS,
                'unavailable_reason':self.errors.get(name,'Сақталған есепте сұралған метрика жоқ') if value is None else None}
