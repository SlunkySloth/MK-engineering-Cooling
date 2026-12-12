"""Capture Symphony's commercial and industrial coolers (Venti-Cool, Movicool, Air Force, Bonaire)
into source/symphony/.

    python fetch-symphony.py

Reads symphonyventicool.com (WordPress product list plus each product page) and saves:
  source/symphony/products.json   one record per product: name, category, tagline, description,
                                  key stats, features, specifications, footnote, images
  source/symphony/img/            product photos as WebP
Old photos in source/symphony/img/ are removed. The site build reads only these local files.
"""
import json
import re
import shutil
import time
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image

SITE = 'https://symphonyventicool.com'
OUT = Path(__file__).resolve().parent / 'source' / 'symphony'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'
IMAGE_WIDTH = 1400


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def text(el):
    return re.sub(r'\s+', ' ', el.get_text(' ', strip=True)).strip() if el else ''


def product(item, cats):
    s = BeautifulSoup(get(item['link']), 'lxml')
    art = s.find('article')
    cat = next((cats[i] for i in item['product_cat'] if i in cats), None)
    h1 = art.find('h1')
    name = re.sub(r'\s+', ' ', h1.find(string=True, recursive=False) or '').strip() if h1 else ''
    stats = [{'value': text(b.select_one('.tp-ft-desc strong')),
              'label': text(b.select_one('.tp-ft-desc')).replace(text(b.select_one('.tp-ft-desc strong')), '').strip()}
             for b in art.select('.top-feature-box')]
    specs = [[text(r.find_all(['th', 'td'])[0]), text(r.find_all(['th', 'td'])[1])]
             for t in art.select('.tech-table table, table.tech-table') for r in t.find_all('tr') if len(r.find_all(['th', 'td'])) >= 2]
    srcs = [i.get('data-src') or i.get('src') for i in art.select('.gallery-img img')]  # data-src when lazy-loaded
    images = list(dict.fromkeys(urllib.parse.urljoin(SITE, x) for x in srcs if x and not x.startswith('data:')))
    note = next((text(e) for e in art.find_all(string=re.compile(r'Actual measurements may vary'))), '')
    return {
        'slug': item['slug'], 'source': item['link'], 'name': name or text(BeautifulSoup(item['title']['rendered'], 'lxml')),
        'category': cat['slug'] if cat else '', 'category_name': cat['name'] if cat else '',
        'tagline': text(art.select_one('.bf-title')), 'description': text(art.select_one('.shrt-desc')),
        'stats': [x for x in stats if x['value']], 'features': [text(f) for f in art.select('.feature-box .fdesc') if text(f)],
        'specs': specs, 'note': note.strip(), 'images': images,
    }


def main():
    cats = {c['id']: c for c in json.loads(get(f'{SITE}/wp-json/wp/v2/product_cat?_fields=id,slug,name&per_page=100'))}
    items = json.loads(get(f'{SITE}/wp-json/wp/v2/product?per_page=100&_fields=id,slug,link,title,product_cat'))
    shutil.rmtree(OUT / 'img', ignore_errors=True)
    (OUT / 'img').mkdir(parents=True)
    out, fetched = [], 0
    for item in items:
        p = product(item, cats)
        local = []
        for i, src in enumerate(p['images'], 1):
            name = f"{p['slug'][:70]}-{i}.webp"
            try:
                with Image.open(BytesIO(get(src))) as im:
                    im = im.convert('RGBA') if im.mode in ('P', 'LA', 'RGBA') else im.convert('RGB')
                    im.thumbnail((IMAGE_WIDTH, IMAGE_WIDTH))
                    im.save(OUT / 'img' / name, 'WEBP', quality=88, method=5)
            except Exception as e:  # one broken photo shouldn't stop the capture
                print(f'  skipped {src}: {e}')
                continue
            local.append(f'/symphony/img/{name}')
            fetched += 1
        p['local_images'] = local
        out.append(p)
        print(f"{p['name']}: {len(p['specs'])} specs, {len(local)} images")
        time.sleep(1)
    (OUT / 'products.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(out)} products, {fetched} images -> {OUT}')


if __name__ == '__main__':
    main()
