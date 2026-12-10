from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw' / 'ml-latest-small'
PROCESSED = ROOT / 'data' / 'processed'
MODELS = ROOT / 'models'
REPORTS = ROOT / 'reports'
FIGURES = REPORTS / 'figures'
SEED = 42

def setup():
    for path in [RAW, PROCESSED, MODELS, FIGURES, ROOT / 'notebooks', ROOT / 'backend', ROOT / 'frontend']:
        path.mkdir(parents=True, exist_ok=True)

def save_json(path, obj):
    def convert(value):
        if isinstance(value, np.generic):
            return value.item()
        if isinstance(value, np.ndarray):
            return value.tolist()
        raise TypeError(type(value).__name__)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=convert, allow_nan=False), encoding='utf-8')

def save_plot(name):
    plt.tight_layout()
    plt.savefig(FIGURES / f'{name}.png', dpi=150, bbox_inches='tight')
    plt.close()
