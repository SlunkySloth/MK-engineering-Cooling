"""Download the product brochure PDFs the Western capture links to, so the site serves them itself.

Saves each PDF under source/ at the same path it has on westernequipments.com (wp-content/uploads/...),
skipping ones already downloaded. The build copies them into dist/ and links to the local copy.
Usage: python fetch-brochures.py
"""
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
import extract as X  # noqa: E402

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'


def main():
    urls = sorted({p['brochure'] for p in X.catalogue()['products'].values()
                   if p.get('brochure') and p['brochure'].lower().endswith('.pdf')})
    got = have = failed = 0
    for url in urls:
        path = X.local_path(url)
        if not path.startswith('/wp-content/uploads/'):
            print('skip (not an upload):', url)
            continue
        dst = X.SOURCE / path.lstrip('/')
        if dst.exists():
            have += 1
            continue
        src = url if url.startswith('http') else X.ORIGIN + path
        try:
            with urllib.request.urlopen(urllib.request.Request(src, headers={'User-Agent': UA}), timeout=60) as r:
                data = r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):  # Western's server limits repeat downloads: stop, and rerun later to resume
                print(f'refused ({e.code}) at {path}; stopping. Run again later to fetch the rest.')
                failed = len(urls) - got - have
                break
            print('failed:', src, e)
            failed += 1
            continue
        except Exception as e:  # noqa: BLE001
            print('failed:', src, e)
            failed += 1
            continue
        if not data.startswith(b'%PDF'):
            print('not a PDF:', src)
            failed += 1
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        got += 1
        print(f'{len(data) // 1024:>6} KB  {path}')
        time.sleep(5)
    print(f'{got} downloaded, {have} already present, {failed} failed, {len(urls)} brochures')


if __name__ == '__main__':
    main()
