"""Symphony commercial and industrial coolers, read from the capture made by fetch-symphony.py
(symphonyventicool.com).

Products come out in the same shape as extract.catalogue() products, plus
brand, description, key_specs and features, so the shared templates render them.
"""
import html
import json
import re

from extract import SOURCE

NAME = 'Symphony'
ROOT_PATH = '/symphony/'
MENU_TEXT = 'Commercial & industrial air coolers'
TITLE = 'Symphony commercial & industrial coolers'
META = 'Symphony Venti-Cool industrial ducting coolers and Movicool, Air Force and Bonaire commercial air coolers'
CATEGORIES = {  # source category slug -> (our slug, name, blurb)
    'commercial-portable-air-coolers': ('commercial-coolers', 'Commercial Portable Coolers',
                                        'Movicool, Air Force and Bonaire coolers for shops, halls, tents, offices and classrooms'),
    'industrial-ducting-coolers': ('industrial-coolers', 'Industrial Ducting Coolers',
                                   'Venti-Cool and Movicool XXL ducted coolers for factories, warehouses and large spaces'),
}
SKIP_SPECS = {'minimum order quantity'}  # Symphony's own sales terms, not ours


def clean(s):
    s = re.sub(r'\s+', ' ', html.unescape(s)).strip()
    return re.sub(r'(\bm|\(m\))\s?2\b', r'\1²', s).replace('(m)²', '(m²)')  # m<sup>2</sup> flattened to "m 2"


def merge_specs(rows):
    """Rows from one or more spec tables. A product with two variants (e.g. side and top discharge)
    repeats the same labels; those become one row with 'a / b' values."""
    out = {}
    for label, value in rows:
        label, value = clean(label), clean(value)
        if not label or label.lower() in SKIP_SPECS:
            continue
        if value not in out.setdefault(label, []):
            out[label].append(value)
    return [{'label': html.escape(k), 'value': html.escape(' / '.join(v))} for k, v in out.items()]


def stat(s):
    """Headline figure from the product page, e.g. LOW POWER CONSUMPTION / '350 Wattage (W)'."""
    label = re.sub(r'^(low|powerful)\s+', '', clean(s['label']).lower()).capitalize()
    value = clean(s['value']).replace(' Wattage (W)', ' W')
    return {'label': html.escape(label), 'value': html.escape(value)}


def catalogue():
    f = SOURCE / 'symphony' / 'products.json'
    if not f.exists():
        return {'products': {}, 'categories': {}, 'groups': []}
    raw = json.loads(f.read_text(encoding='utf-8'))
    cats = {f'{ROOT_PATH}{slug}/': {'slug': slug, 'name': name, 'blurb': blurb, 'path': f'{ROOT_PATH}{slug}/', 'count': 0}
            for slug, name, blurb in CATEGORIES.values()}
    products = {}
    for p in raw:
        images = [i for i in p.get('local_images', []) if (SOURCE / i.lstrip('/')).exists()]
        if not images or p['category'] not in CATEGORIES:
            continue
        cat = CATEGORIES[p['category']][0]
        cpath = f'{ROOT_PATH}{cat}/'
        url = f"{ROOT_PATH}product/{p['slug']}/"
        name = re.split(r'\s[–-]\s', clean(p['name']))[0]
        key = [stat(s) for s in p['stats']]
        products[url] = {
            'url': url, 'name': name, 'title': clean(p['name']), 'brand': NAME, 'local': True,
            'description': clean(p['description']), 'images': images, 'thumb': images[0],
            'specs': merge_specs(p['specs']), 'key_specs': key[:2], 'features': [clean(x) for x in p['features']],
            'notes': [html.escape(clean(p['note']))] if p.get('note') else [],
            'hotspot': None, 'brochure': None, 'tags': [], 'related': [],
            'cats': [ROOT_PATH, cpath], 'cat_slugs': [cat], 'primary_cat': cpath,
            'primary_cat_name': cats[cpath]['name'],
        }
        cats[cpath]['count'] += 1
    for c in cats.values():
        members = [p for p in products.values() if p['primary_cat'] == c['path']]
        c['thumb'] = members[0]['thumb'] if members else None
    cats = {k: v for k, v in cats.items() if v['count']}
    return {'products': products, 'categories': cats, 'groups': [('Coolers', list(cats))]}
