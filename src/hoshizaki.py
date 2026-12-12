"""Hoshizaki: ice machines and stainless steel kitchen refrigeration, taken out of the Western capture.

Western sells these Hoshizaki ranges on westernequipments.com, so they are captured with the Western catalogue
(src/extract.py). `split()` removes them from that catalogue and returns them as a dealer brand under /hoshizaki/,
plus a map of old Western URLs to new ones (for links in captured content and for redirects in vercel.json).
"""
import re

NAME = 'Hoshizaki'
ROOT_PATH = '/hoshizaki/'
MENU_TEXT = 'Ice machines & kitchen refrigeration'
TITLE = 'Hoshizaki ice machines & stainless steel refrigeration'
META = 'Hoshizaki ice makers, flakers and storage bins, and stainless steel under counter and upright refrigerators'

# Western category -> (Hoshizaki category slug, sub-range name or None)
SOURCES = {
    '/products/ice-machine/hoshizaki-ice-machine/': ('ice-machines', None),
    '/products/ice-machine/hoshizaki-ice-machine/ice-makers/': ('ice-machines', 'Ice Makers'),
    '/products/ice-machine/hoshizaki-ice-machine/hoshizaki-ice-flakers/': ('ice-machines', 'Ice Flakers'),
    '/products/ice-machine/hoshizaki-ice-machine/ice-cuber-special-series/': ('ice-machines', 'Ice Cuber Special Series'),
    '/products/ice-machine/hoshizaki-ice-machine/storage-bins/': ('ice-machines', 'Storage Bins'),
    '/products/stainless-steel/': ('under-counter-refrigerators', None),
    '/products/stainless-steel/under-counter-product/': ('under-counter-refrigerators', None),
    '/products/stainless-steel/under-counter-product/under-counter-chiller/': ('under-counter-refrigerators', 'Under Counter Chillers'),
    '/products/stainless-steel/under-counter-product/drawers/': ('under-counter-refrigerators', 'Under Counter Drawers'),
    '/products/stainless-steel/under-counter-product/under-counter-freezer/': ('under-counter-refrigerators', 'Under Counter Freezers'),
    '/products/stainless-steel/upright-product/': ('upright-refrigerators', None),
    '/products/stainless-steel/upright-product/upright-chiller/': ('upright-refrigerators', 'Upright Chillers'),
    '/products/stainless-steel/upright-product/upright-combination/': ('upright-refrigerators', 'Upright Combination'),
    '/products/stainless-steel/upright-product/upright-freezer/': ('upright-refrigerators', 'Upright Freezers'),
    '/products/stainless-steel/static-cooling/': ('preparation-tables', None),
    '/products/stainless-steel/static-cooling/preparation-table/': ('preparation-tables', None),
}
CATEGORIES = [('under-counter-refrigerators', 'Under Counter Refrigerators', 'Stainless steel chillers, freezers and drawers'),
              ('upright-refrigerators', 'Upright Refrigerators', 'Stainless steel chillers, freezers and combinations'),
              ('preparation-tables', 'Preparation Tables', 'Refrigerated prep counters'),
              ('ice-machines', 'Ice Machines', 'Ice makers, flakers and storage bins')]
GROUPS = [('Stainless steel refrigerators', ['under-counter-refrigerators', 'upright-refrigerators', 'preparation-tables']),
          ('Ice machines', ['ice-machines'])]
MOVED_ROOTS = ('/products/stainless-steel/', '/products/ice-machine/hoshizaki-ice-machine/')


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def split(cat, key_specs, origin):
    """Move the Hoshizaki ranges out of the Western catalogue `cat` (changed in place).
    Returns (brand catalogue, {old Western path: new path})."""
    wp, wcats = cat['products'], cat['categories']
    cats = {f'{ROOT_PATH}{s}/': {'slug': s, 'name': n, 'path': f'{ROOT_PATH}{s}/', 'count': 0, 'subs': {}, 'blurb': b}
            for s, n, b in CATEGORIES}
    moved = {**{old: f'{ROOT_PATH}{SOURCES[old][0]}/' for old in SOURCES}}
    urls = {u: f"{ROOT_PATH}product/{u.rstrip('/').split('/')[-1]}/" for u, p in wp.items()
            if any(c.startswith(MOVED_ROOTS) for c in p['cats'])}
    products = {}
    for old, url in urls.items():
        p = wp.pop(old)
        slug, sub = SOURCES[p['primary_cat']]
        cpath = f'{ROOT_PATH}{slug}/'
        name = p['name']
        products[url] = {
            'url': url, 'name': name, 'title': name, 'brand': NAME, 'local': p['local'],
            'href': url if p['local'] else origin + old,
            'description': p.get('description', ''), 'images': p['images'], 'thumb': p.get('thumb') or p.get('list_thumb'),
            'specs': p['specs'], 'key_specs': key_specs(p['specs']), 'features': [],
            'notes': p['notes'], 'hotspot': p['hotspot'], 'brochure': p['brochure'], 'tags': [],
            'related': [urls[r] for r in p['related'] if r in urls],
            'cats': [ROOT_PATH, cpath], 'cat_slugs': [slug] + ([slugify(sub)] if sub else []),
            'primary_cat': cpath, 'primary_cat_name': cats[cpath]['name'], 'sub': sub, 'model': name,
        }
        if p['local']:
            moved[old] = url
        cats[cpath]['count'] += 1
        if sub:
            s = cats[cpath]['subs'].setdefault(slugify(sub), {'slug': slugify(sub), 'name': sub, 'count': 0})
            s['count'] += 1
    # Prune the moved categories from the Western tree, and aliases that pointed at them
    for old in SOURCES:
        wcats.pop(old, None)
    cat['tree'] = [n for n in cat['tree'] if n['path'] in wcats]
    for n in wcats.values():
        n['children'] = [c for c in n['children'] if c['path'] in wcats]
    for alias, target in list(cat['aliases'].items()):
        if target in moved:
            moved[alias] = moved[target]
            del cat['aliases'][alias]
    for tag, t in cat['tags'].items():  # Western tags whose models all moved point at the Hoshizaki range instead
        if t['members'] and all(m in urls for m in t['members']):
            moved[tag] = products[urls[t['members'][0]]]['primary_cat']
    for p in wp.values():
        p['related'] = [r for r in p['related'] if r in wp]
    for c in cats.values():
        members = [p for p in products.values() if p['primary_cat'] == c['path']]
        c['thumb'] = next((p['thumb'] for p in members if p['local'] and p['thumb']), members[0]['thumb'] if members else None)
        c['subs'] = sorted(c['subs'].values(), key=lambda s: -s['count'])
    cats = {k: v for k, v in cats.items() if v['count']}
    groups = [(title, [f'{ROOT_PATH}{s}/' for s in slugs if f'{ROOT_PATH}{s}/' in cats]) for title, slugs in GROUPS]
    return {'products': products, 'categories': cats, 'groups': groups}, moved
