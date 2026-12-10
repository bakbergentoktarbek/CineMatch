"""Download the official archive, preserving its README and provenance."""
import argparse
import hashlib
import io
import urllib.request
import zipfile
from .config import RAW, REPORTS, setup, save_json

URL = 'https://files.grouplens.org/datasets/movielens/ml-latest-small.zip'

def download(archive_tls_unverified=False):
    setup()
    archive = RAW.parent / 'ml-latest-small.zip'
    if not archive.exists():
        with urllib.request.urlopen(URL, timeout=60) as response:
            content = response.read(20_000_001)
        if len(content) > 20_000_000:
            raise ValueError('Unexpected archive size')
        # Validate before committing the downloaded file.
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            if z.testzip() is not None:
                raise ValueError('Corrupted archive')
        archive.write_bytes(content)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise ValueError('Corrupted archive')
        root = RAW.parent.resolve()
        for entry in z.infolist():
            target = (root / entry.filename).resolve()
            if not target.is_relative_to(root):
                raise ValueError('Unsafe archive path')
        z.extractall(root)
    save_json(REPORTS / 'dataset_source.json', {
        'url': URL, 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
        'archive_tls_verification': 'not verified during external download' if archive_tls_unverified else 'verified by downloader, or supplied local archive',
        'license': 'See data/raw/ml-latest-small/README.txt; educational/research use',
    })
    print(f'Dataset extracted: {RAW}', flush=True)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive-tls-unverified', action='store_true',
                        help='Record that a supplied local archive was downloaded without TLS verification')
    download(parser.parse_args().archive_tls_unverified)
