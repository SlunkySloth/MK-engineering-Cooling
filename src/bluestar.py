"""Blue Star air conditioning and refrigeration, read from the capture made by fetch-bluestar.py.

Products come out in the same shape as the Elanpro products (see elanpro.py). Commercial
families (bluestarindia.com) are one product per series; room ACs and air coolers (Blue Star's
consumer shop) are one product per model. Each family's second-level range is kept as `sub`
for the filter chips. Prices are not captured.
"""
import html
import json
import re

from extract import SOURCE

NAME = 'Blue Star'
ROOT_PATH = '/blue-star/'
MENU_TEXT = 'ACs, air coolers, refrigeration & cold rooms'
TITLE = 'Blue Star air conditioning & refrigeration'
META = ('Blue Star room ACs, air coolers, cassette and ducted ACs, VRF, chillers, deep freezers, '
        'visi coolers, cold rooms and water coolers')
FAMILIES = [  # source family slug, our slug, name
    ('room-air-conditioners', 'room-air-conditioners', 'Room Air Conditioners'),
    ('light-commercial-acs', 'light-commercial-acs', 'Light Commercial ACs'),
    ('central-air-conditioning', 'central-air-conditioning', 'Central Air Conditioning'),
    ('air-coolers', 'air-coolers', 'Air Coolers'),
    ('commercial-refrigeration', 'commercial-refrigeration', 'Commercial Refrigeration'),
    ('cold-storage-solutions', 'cold-storage', 'Cold Storage Solutions'),
    ('water-coolers', 'water-coolers', 'Water Coolers'),
]
GROUPS = [
    ('Air conditioning', ['room-air-conditioners', 'light-commercial-acs', 'central-air-conditioning']),
    ('Cooling & refrigeration', ['air-coolers', 'commercial-refrigeration', 'cold-storage', 'water-coolers']),
]
KEY_WORDS = ['tonnage', 'star rating', 'tank capacity', 'air delivery', 'air throw', 'range']
RENAME = {'Product Title': 'Model'}
UPPER = {'AC': 'AC', 'ACS': 'ACs', 'WI-FI': 'Wi-Fi', 'PM2.5': 'PM2.5', 'BLDC': 'BLDC'}


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(s or '')).strip()


def nice(s):
    """'SUPER ENERGY EFFICIENT INVERTER AC' -> 'Super Energy Efficient Inverter AC'."""
    return ' '.join(UPPER.get(w.upper(), w.capitalize() if w.isupper() else w) for w in s.split())


def shop_name(title):
    """'INVERTER AC | Q SERIES | 1.0 TON (~1) | 5 STAR | 3450 W' -> 'Q Series Inverter AC, 1.0 Ton, 5 Star'."""
    parts = [nice(re.sub(r'\(~[\d.]+\)', '', p)).strip() for p in title.split('|')]
    parts = [p for p in parts if p and not re.fullmatch(r'[\d.]+ W', p)]
    if len(parts) < 2:
        return parts[0] if parts else clean(title)
    head = f'{parts[1]} {parts[0]}' if 'Series' in parts[1] else f'{parts[0]} {parts[1]}'
    return ', '.join([head] + parts[2:])


def shop_sub(p):
    t = p['name'].upper()
    if p['family'] == 'air-coolers':
        return next((n for k, n in (('PERSONAL', 'Personal Coolers'), ('TOWER', 'Tower Coolers'),
                                    ('WINDOW', 'Window Coolers')) if k in t), 'Desert Coolers')
    if 'WINDOW' in t:
        return 'Window ACs'
    if 'HOT & COLD' in t:
        return 'Hot & Cold ACs'
    return 'Inverter Split ACs' if 'INVERTER' in t else 'Fixed Speed Split ACs'


def key_specs(specs):
    out = []
    for word in KEY_WORDS:
        s = next((s for s in specs if word in s['label'].lower() and s not in out), None)
        if s:
            out.append(s)
        if len(out) == 2:
            break
    return out


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def catalogue():
    f = SOURCE / 'bluestar' / 'products.json'
    if not f.exists():
        return {'products': {}, 'categories': {}, 'groups': []}
    raw = json.loads(f.read_text(encoding='utf-8'))
    family = {src: (slug, name) for src, slug, name in FAMILIES}
    cats = {f'{ROOT_PATH}{slug}/': {'slug': slug, 'name': name, 'path': f'{ROOT_PATH}{slug}/', 'count': 0, 'subs': {}}
            for _, slug, name in FAMILIES}
    products = {}
    for p in raw:
        images = [i for i in p.get('local_images', []) if (SOURCE / i.lstrip('/')).exists()]
        if not images or p['family'] not in family:
            continue
        slug, _ = family[p['family']]
        cpath = f'{ROOT_PATH}{slug}/'
        url = f"{ROOT_PATH}product/{p['slug']}/"
        if url in products:
            continue
        from_shop = 'consumer.' in p['source']
        name = shop_name(p['name']) if from_shop else clean(p['name'])
        sub = shop_sub(p) if from_shop else clean(p['range_name'])
        specs = [{'label': html.escape(RENAME.get(clean(k), clean(k))), 'value': html.escape(clean(v))}
                 for k, v in p['specs'] if clean(v)]
        products[url] = {
            'url': url, 'name': name, 'title': name, 'brand': NAME, 'local': True,
            'description': clean(p['description']), 'images': images, 'thumb': images[0],
            'specs': specs, 'key_specs': key_specs(specs),
            'features': [f"{clean(x['title'])}: {clean(x['text'])}" if x['text'] else clean(x['title']) for x in p['features']],
            'notes': [], 'hotspot': None, 'brochure': None, 'tags': [], 'related': [],
            'cats': [ROOT_PATH, cpath], 'cat_slugs': [slug] + ([slugify(sub)] if sub else []),
            'primary_cat': cpath, 'primary_cat_name': cats[cpath]['name'], 'sub': sub, 'model': clean(p.get('sku')),
        }
        cats[cpath]['count'] += 1
        if sub:
            s = cats[cpath]['subs'].setdefault(slugify(sub), {'slug': slugify(sub), 'name': sub, 'count': 0})
            s['count'] += 1
    for c in cats.values():
        members = [p for p in products.values() if p['primary_cat'] == c['path']]
        c['thumb'] = members[0]['thumb'] if members else None
        c['subs'] = sorted(c['subs'].values(), key=lambda s: -s['count'])
        c['blurb'] = ', '.join(s['name'] for s in c['subs'][:3])
    cats = {k: v for k, v in cats.items() if v['count']}
    groups = [(title, [f'{ROOT_PATH}{s}/' for s in slugs if f'{ROOT_PATH}{s}/' in cats]) for title, slugs in GROUPS]
    return {'products': products, 'categories': cats, 'groups': groups}
