"""Capture Blue Star's products into source/bluestar/.

    python fetch-bluestar.py

Two sources:
  www.bluestarindia.com/products   central AC, light commercial ACs, commercial refrigeration,
                                   cold storage and water coolers: one record per product series,
                                   read from each page's __NEXT_DATA__ JSON
  consumer.bluestarindia.com       room ACs and air coolers (Shopify): one record per model, with
                                   features and the technical specification table
Saves source/bluestar/products.json and photos as WebP in source/bluestar/img/ (kept between runs;
photos of removed products are deleted), plus the Blue Star logo for the menu. Prices are not captured. The build reads only
these local files.
"""
import json
import re
import time
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'source' / 'bluestar'
LOGO = ROOT / 'source' / 'wp-content' / 'uploads' / 'mk' / 'brands' / 'bluestar.png'
SITE = 'https://www.bluestarindia.com'
SHOP = 'https://consumer.bluestarindia.com'
SHOP_TYPES = {'Air Conditioners': 'room-air-conditioners', 'Air coolers': 'air-coolers'}
SHOP_ONLY = ('/products/room-air-conditioners', '/products/air-coolers')  # these site pages just link to the shop
SPEC_LABELS = ['https://cdn.shopify.com/s/files/1/0888/8297/0937/files/bluestar_tech_specs_final.json',
               'https://cdn.shopify.com/s/files/1/0888/8297/0937/files/bluestar_tech_specs_final-new-5.json']
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'
MAX_IMAGES = 6
IMAGE_WIDTH = 1400


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def text(s):
    return re.sub(r'\s+', ' ', BeautifulSoup(s or '', 'lxml').get_text(' ', strip=True)).strip()


def site_products():
    """Walk /products breadth-first; pages whose JSON holds a product are product series."""
    out, seen, queue = [], set(), ['/products']
    while queue:
        path = queue.pop(0)
        if path in seen or path.startswith(SHOP_ONLY):
            continue
        seen.add(path)
        soup = BeautifulSoup(get(SITE + path), 'lxml')
        for a in soup.find_all('a', href=True):
            h = a['href'].split('#')[0].split('?')[0].rstrip('/')
            if h.startswith(path + '/') and h not in seen:
                queue.append(h)
        props = json.loads(soup.find('script', id='__NEXT_DATA__').string)['props']['pageProps']
        p = props.get('product')
        p = p[0] if isinstance(p, list) and p else p  # deeper series pages hold a one-item list
        if props.get('type') != 'category' and isinstance(p, dict) and p.get('Product_Name'):
            crumbs = [c['name'] for c in props.get('customCrumbs') or []]
            rng = [r.get(k) for r in p.get('Product_Range') or [] for k in ('Range_1', 'Range_2') if r.get(k)]
            out.append({
                'source': SITE + path, 'slug': p['Slug'], 'name': text(p['Product_Name']),
                'family': path.split('/')[2], 'family_name': crumbs[1] if len(crumbs) > 1 else '',
                'range_name': crumbs[2] if len(crumbs) > 3 else '',
                'description': text(p.get('Product_Description')),
                'highlights': [text(i['SubTitle']) for i in p.get('Icon_SubTitle_SubDescription') or [] if i.get('SubTitle')],
                'features': [{'title': text(f['Title']), 'text': text(f['Desc'])}
                             for f in (p.get('Product_Features') or {}).get('Title_Desc') or []],
                'specs': [['Range', text(r)] for r in rng], 'images': [i['url'] for i in p.get('Product_Image') or []],
            })
            print(f"site: {out[-1]['name']}")
        time.sleep(0.5)
    return out, props['headerData']['Logo']['url']


def shop_products():
    labels = {}
    for u in SPEC_LABELS:
        labels.update(json.loads(get(u)))
    raw, page = [], 1
    while batch := json.loads(get(f'{SHOP}/products.json?limit=250&page={page}'))['products']:
        raw += batch
        page += 1
    out, titles = [], set()
    for p in raw:
        title = re.sub(r'\s+', ' ', p['title']).strip()
        if p['product_type'] not in SHOP_TYPES or 'exclude-from-search' in p['tags'] or title in titles:
            continue
        titles.add(title)
        soup = BeautifulSoup(get(f"{SHOP}/products/{p['handle']}"), 'lxml')
        feats = []
        for rt in soup.select('.rich-text'):
            h = rt.find(['h1', 'h2', 'h3', 'h4'])
            body = ' '.join(x.get_text(' ', strip=True) for x in rt.select('.rte p'))
            if h and body and not re.search(r'click here|download', body, re.I):
                feats.append({'title': re.sub(r'\s+', ' ', h.get_text(' ', strip=True)), 'text': re.sub(r'\s+', ' ', body)})
        specs = []
        for tr in soup.select('#mx_t_s_dams_metafields tr'):
            cells = [re.sub(r'\s+', ' ', td.get_text(' ', strip=True)) for td in tr.find_all('td')]
            if len(cells) == 2 and cells[1]:
                specs.append([labels.get(cells[0], cells[0].replace('_', ' ').capitalize()), cells[1]])
        out.append({
            'source': f"{SHOP}/products/{p['handle']}", 'slug': p['handle'], 'name': title,
            'family': SHOP_TYPES[p['product_type']], 'family_name': '', 'range_name': '',
            'tags': p['tags'], 'sku': p['variants'][0].get('sku') or '', 'description': text(p['body_html']),
            'highlights': [], 'features': list({f['title']: f for f in feats}.values()), 'specs': specs,
            'images': [im['src'] for im in p['images']],
        })
        print(f'shop: {title}')
        time.sleep(0.5)
    return out


def save_image(url, dst):
    with Image.open(BytesIO(get(url))) as im:
        im = im.convert('RGBA') if im.mode in ('P', 'LA', 'RGBA') else im.convert('RGB')
        im.thumbnail((IMAGE_WIDTH, IMAGE_WIDTH))
        im.save(dst, 'WEBP', quality=88, method=5)


def main():
    site, logo = site_products()
    items = site + shop_products()
    (OUT / 'img').mkdir(parents=True, exist_ok=True)
    fetched, keep = 0, set()
    for p in items:
        p['local_images'] = []
        for i, src in enumerate(p['images'][:MAX_IMAGES], 1):
            name = f"{p['slug'][:70]}-{i}.webp"
            try:
                if not (OUT / 'img' / name).exists():
                    save_image(urllib.parse.urljoin(p['source'], src), OUT / 'img' / name)
                    fetched += 1
            except Exception as e:  # one broken photo shouldn't stop the capture
                print(f'  skipped {src}: {e}')
                continue
            p['local_images'].append(f'/bluestar/img/{name}')
            keep.add(name)
    for f in (OUT / 'img').iterdir():  # photos of products that are gone
        if f.name not in keep:
            f.unlink()
    with Image.open(BytesIO(get(logo))) as im:
        im.save(LOGO)
    (OUT / 'products.json').write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(site)} series from the site, {len(items) - len(site)} models from the shop, {fetched} images -> {OUT}')


if __name__ == '__main__':
    main()
