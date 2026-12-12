"""Carrier residential and commercial equipment, read from the capture made by fetch-carrier.py
(carrier.com, US site).

Products come out in the same shape as the other dealer brands (see elanpro.py). Carrier
product pages have one main photo, an overview, feature tags and headline stats; the stats
become the specification table.
"""
import html
import json
import re

from extract import SOURCE

NAME = 'Carrier'
ROOT_PATH = '/carrier/'
MENU_TEXT = 'Residential & commercial HVAC'
TITLE = 'Carrier residential & commercial HVAC'
META = 'Carrier air conditioners, heat pumps, ductless mini-splits, furnaces, air quality products, chillers, rooftop units and VRF'
CATEGORIES = [  # source category, our slug, name, menu group
    ('residential/air-conditioners', 'air-conditioners', 'Air Conditioners', 'home'),
    ('residential/ductless-mini-splits', 'ductless-mini-splits', 'Ductless Mini-Splits', 'home'),
    ('residential/heat-pumps', 'heat-pumps', 'Heat Pumps', 'home'),
    ('residential/combined-heating-cooling', 'packaged-systems', 'Packaged Systems', 'home'),
    ('residential/air-handlers', 'air-handlers', 'Air Handlers', 'home'),
    ('residential/evaporator-coils', 'evaporator-coils', 'Evaporator Coils', 'home'),
    ('residential/variable-refrigerant-flow', 'residential-vrf', 'Residential VRF', 'home'),
    ('residential/furnaces', 'furnaces', 'Furnaces', 'home'),
    ('residential/boilers', 'boilers', 'Boilers', 'home'),
    ('residential/geothermal-heat-pumps', 'geothermal-heat-pumps', 'Geothermal Heat Pumps', 'home'),
    ('residential/crossover-solutions', 'crossover-solutions', 'Crossover Solutions', 'home'),
    ('residential/air-purifiers', 'air-purifiers', 'Air Purifiers', 'air'),
    ('residential/humidifiers', 'humidifiers', 'Humidifiers', 'air'),
    ('residential/indoor-air-quality', 'dehumidifiers', 'Dehumidifiers', 'air'),
    ('residential/ventilators', 'ventilators', 'Ventilators', 'air'),
    ('residential/uv-lights', 'uv-lights', 'UV Lights', 'air'),
    ('residential/smart-thermostats', 'smart-thermostats', 'Smart Thermostats', 'air'),
    ('commercial/chillers', 'chillers', 'Chillers', 'commercial'),
    ('commercial/packaged-outdoor', 'rooftop-units', 'Packaged Outdoor (Rooftop)', 'commercial'),
    ('commercial/packaged-indoor', 'packaged-indoor', 'Packaged Indoor', 'commercial'),
    ('commercial/split-systems-and-condensers', 'commercial-split-systems', 'Split Systems & Condensers', 'commercial'),
    ('commercial/airside', 'airside', 'Airside (AHUs & Fan Coils)', 'commercial'),
    ('commercial/variable-refrigerant-flow', 'commercial-vrf', 'Commercial VRF', 'commercial'),
]
GROUPS = [('Home heating & cooling', 'home'), ('Home air quality & controls', 'air'), ('Commercial', 'commercial')]


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(s or '')).strip()


def merge(rows):
    """Headline stats; a label that repeats (e.g. capacity in tons and in kW) becomes one 'a / b' row."""
    out = {}
    for label, value in rows:
        label, value = clean(label), clean(value)
        if label and value and value not in out.setdefault(label, []):
            out[label].append(value)
    return [{'label': html.escape(k), 'value': html.escape(' / '.join(v))} for k, v in out.items()]


def catalogue():
    f = SOURCE / 'carrier' / 'products.json'
    if not f.exists():
        return {'products': {}, 'categories': {}, 'groups': []}
    raw = json.loads(f.read_text(encoding='utf-8'))
    by_src = {src: (slug, name, group) for src, slug, name, group in CATEGORIES}
    cats = {f'{ROOT_PATH}{slug}/': {'slug': slug, 'name': name, 'group': group, 'path': f'{ROOT_PATH}{slug}/', 'count': 0}
            for _, slug, name, group in CATEGORIES}
    products = {}
    for p in raw:
        images = [i for i in p.get('local_images', []) if (SOURCE / i.lstrip('/')).exists()]
        if not images or p['category'] not in by_src:
            continue
        slug, cname, _ = by_src[p['category']]
        cpath = f'{ROOT_PATH}{slug}/'
        url = f"{ROOT_PATH}product/{p['slug']}/"
        if url in products:  # same model listed in two categories
            continue
        stats = merge(p['stats'])
        model = clean(p['model'])
        specs = ([{'label': 'Model', 'value': html.escape(model)}] if model else []) + stats
        products[url] = {
            'url': url, 'name': clean(p['name']), 'title': clean(p['name']), 'brand': NAME, 'local': True,
            'description': clean(p['description']) or clean(p['tagline']), 'images': images, 'thumb': images[0],
            'specs': specs, 'key_specs': stats[:2], 'features': [clean(t) for t in p['tags']],
            'notes': [], 'hotspot': None, 'brochure': None, 'tags': [], 'related': [],
            'cats': [ROOT_PATH, cpath], 'cat_slugs': [slug], 'primary_cat': cpath, 'primary_cat_name': cname,
            'model': model,
        }
        cats[cpath]['count'] += 1
    for c in cats.values():
        members = [p for p in products.values() if p['primary_cat'] == c['path']]
        c['thumb'] = members[0]['thumb'] if members else None
        c['blurb'] = 'Residential' if c['group'] != 'commercial' else 'Commercial'
    cats = {k: v for k, v in cats.items() if v['count']}
    groups = [(title, [p for p, c in cats.items() if c['group'] == key]) for title, key in GROUPS]
    return {'products': products, 'categories': cats, 'groups': groups}
