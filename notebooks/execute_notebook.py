"""Execute the analysis notebook and preserve outputs for review."""
from pathlib import Path
import asyncio
import os
import nbformat
from nbclient import NotebookClient

path = Path(__file__).with_name('cinematch_analysis.ipynb')
cache = path.parent.parent / '.cache'
cache.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('IPYTHONDIR', str(cache / 'ipython'))
os.environ.setdefault('JUPYTER_RUNTIME_DIR', str(cache / 'jupyter'))
if os.name == 'nt':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
notebook = nbformat.read(path, as_version=4)
NotebookClient(notebook, timeout=120, kernel_name='python3',
               resources={'metadata': {'path': str(path.parent)}}).execute()
nbformat.write(notebook, path)
print('Notebook executed and saved')
