"""Capture Carrier's US residential and commercial equipment into source/carrier/.

    python fetch-carrier.py

Reads the product pages listed in carrier.com/us/en/sitemap.xml for the categories in
CATEGORIES (commercial controls, sensors and software are left out) and saves:
  source/carrier/products.json   name, model, tagline, feature tags, overview, headline stats, category
  source/carrier/img/            the main product photo as WebP
Products captured on an earlier run are reused; pass --fresh to fetch everything again.
plus the Carrier logo for the menu. The build reads only these local files.
"""
import json
import re
import sys
import time
import urllib.request
from io import BytesIO
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'source' / 'carrier'
LOGO = ROOT / 'source' / 'wp-content' / 'uploads' / 'mk' / 'brands' / 'carrier.png'
BASE = 'https://www.carrier.com/us/en/'
CATEGORIES = {  # carrier path -> (segment, name)
    'residential/air-conditioners': ('residential', 'Air Conditioners'),
    'residential/heat-pumps': ('residential', 'Heat Pumps'),
    'residential/furnaces': ('residential', 'Furnaces'),
    'residential/ductless-mini-splits': ('residential', 'Ductless Mini-Splits'),
    'residential/combined-heating-cooling': ('residential', 'Packaged Systems'),
    'residential/air-handlers': ('residential', 'Air Handlers'),
    'residential/evaporator-coils': ('residential', 'Evaporator Coils'),
    'residential/variable-refrigerant-flow': ('residential', 'Variable Refrigerant Flow'),
    'residential/geothermal-heat-pumps': ('residential', 'Geothermal Heat Pumps'),
    'residential/boilers': ('residential', 'Boilers'),
    'residential/crossover-solutions': ('residential', 'Crossover Solutions'),
    'residential/smart-thermostats': ('residential', 'Smart Thermostats'),
    'residential/air-purifiers': ('residential', 'Air Purifiers'),
    'residential/humidifiers': ('residential', 'Humidifiers'),
    'residential/ventilators': ('residential', 'Ventilators'),
    'residential/uv-lights': ('residential', 'UV Lights'),
    'residential/indoor-air-quality': ('residential', 'Dehumidifiers'),
    'commercial/chillers': ('commercial', 'Chillers'),
    'commercial/airside': ('commercial', 'Airside'),
    'commercial/packaged-indoor': ('commercial', 'Packaged Indoor'),
    'commercial/packaged-outdoor': ('commercial', 'Packaged Outdoor (Rooftop)'),
    'commercial/split-systems-and-condensers': ('commercial', 'Split Systems & Condensers'),
    'commercial/variable-refrigerant-flow': ('commercial', 'Variable Refrigerant Flow'),
}
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'
IMAGE_WIDTH = 1400


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def text(el):
    return re.sub(r'\s+', ' ', el.get_text(' ', strip=True)).strip() if el else ''


def product(url, cat):
    s = BeautifulSoup(get(url), 'lxml')
    hero = s.select_one('.cmp-pdp-hero-benefits__card')
    if not hero or not hero.find('h1'):
        return None
    ld = []
    for x in s.find_all('script', type='application/ld+json'):
        try:  # some pages have raw newlines or stray quotes in this data
            ld.append(json.loads(x.string or '', strict=False))
        except ValueError:
            pass
    meta = next((x for x in ld if x.get('@type') == 'Product'), {})
    img = s.select_one('.cmp-pdp-hero-benefits img') or s.select_one('.pdp-hero-benefits img')
    stats = []
    for st in s.select('.cmp-stat-basic'):
        value = ' '.join(x for x in (text(st.select_one('.cmp-stat-basic__content__data')),
                                     text(st.select_one('.cmp-stat-basic__content__subdata'))) if x)
        stats.append([text(st.select_one('.cmp-stat-basic__content__title')),
                      value or text(st.select_one('.cmp-stat-basic__content__description'))])
    return {
        'source': url, 'slug': url.rstrip('/').split('/')[-1], 'category': cat,
        'segment': CATEGORIES[cat][0], 'category_name': CATEGORIES[cat][1],
        'name': text(hero.find('h1')), 'model': meta.get('model') or '',
        'tagline': text(s.select_one('.cmp-pdp-hero-benefits__card__product-sub-title')),
        'tags': [text(t) for t in s.select('.cmp-pdp-hero-benefits__card__product-tag-item')],
        'description': ' '.join(text(p) for p in s.select('.cmp-overview__text')),
        'stats': [x for x in stats if x[0] and x[1]],
        'image': (img.get('src') or img.get('data-src')) if img else meta.get('image', ''),
    }


def main():
    urls = re.findall(r'<loc>([^<]+)</loc>', get(BASE + 'sitemap.xml').decode())
    jobs = []
    for u in urls:
        m = re.fullmatch(re.escape(BASE) + r'((?:residential|commercial)/[^/]+)/([^/]+)/', u)
        if m and m.group(1) in CATEGORIES:
            jobs.append((u, m.group(1)))
    (OUT / 'img').mkdir(parents=True, exist_ok=True)
    f = OUT / 'products.json'
    done = {p['source']: p for p in json.loads(f.read_text(encoding='utf-8'))} if f.exists() and '--fresh' not in sys.argv else {}
    out = []
    for url, cat in jobs:
        if url in done and all((ROOT / 'source' / i.lstrip('/')).exists() for i in done[url]['local_images']):
            out.append(done[url])  # captured on an earlier run
            continue
        try:
            p = product(url, cat)
        except Exception as e:
            print(f'  skipped {url}: {e}')
            continue
        if not p:
            continue
        p['local_images'] = []
        if p['image']:
            name = f"{p['slug'][:70]}-1.webp"
            try:
                with Image.open(BytesIO(get(p['image']))) as im:
                    im = im.convert('RGBA') if im.mode in ('P', 'LA', 'RGBA') else im.convert('RGB')
                    im.thumbnail((IMAGE_WIDTH, IMAGE_WIDTH))
                    im.save(OUT / 'img' / name, 'WEBP', quality=88, method=5)
                p['local_images'].append(f'/carrier/img/{name}')
            except Exception as e:
                print(f"  no photo for {p['name']}: {e}")
        out.append(p)
        print(f"{p['category_name']}: {p['name']}")
        time.sleep(0.5)
    if not LOGO.exists():
        with Image.open(BytesIO(get('https://brandportal.carrier.com/m/99b434eac013f6f/webimage-carrier_logo_rgb.png'))) as im:
            im.save(LOGO)
    keep = {Path(i).name for p in out for i in p['local_images']}
    for old in (OUT / 'img').iterdir():  # photos of products that are gone
        if old.name not in keep:
            old.unlink()
    (OUT / 'products.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(out)} products -> {OUT}')


if __name__ == '__main__':
    main()
