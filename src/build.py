"""Build the static site into dist/ from the captured content in source/.

    python src/build.py           # full build
    python src/build.py --dump    # also write extracted data to build-data.json
"""
import math
import hashlib
import html
import json
import re
import shutil
import sys
import time
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from PIL import Image

import extract as X
import mk_content as MK
import bluestar
import carrier
import hoshizaki
import elanpro
import symphony
from images import Images

ROOT = X.ROOT
SRC = Path(__file__).resolve().parent
DIST = ROOT / 'dist'
ORIGIN = X.ORIGIN

# Industries is hidden at the owner's request (Dec 2026); restore this line and the commented-out
# Industries blocks in base.html and home.html to bring it back.
# PAGE_TITLES = {'/industries/': ('Industries', 'industries')}  # captured pages still published
PAGE_TITLES = {}
# Western's own corporate pages and blog are not published; MK writes its own About and Service pages.
REMOVED_PATHS = ('/factories/', '/research/', '/sustainability/', '/careers/', '/no-gift-policy/',
                 '/cashback-offers/', '/blog/')
SKIP_SECTIONS = {'E-Waste Location'}  # interactive locator that depended on the old server
TYPOS = {'Recommeded products': 'Recommended products', 'Lenght:': 'Length:', 'expIore': 'explore'}
SPEC_PRIORITY = ['gross vol', 'net vol', 'capacity', 'production', 'ice production', 'temperature', 'storage', 'external dimension', 'dimension', 'refrigerant']


def models(n):
    return f"{n} model{'s' if n != 1 else ''}"


def fix_typos(s):
    for a, b in TYPOS.items():
        s = s.replace(a, b)
    return s


def nicedate(d):
    try:
        return date.fromisoformat(d).strftime('%-d %b %Y')
    except ValueError:
        return d


def short(value, limit=26):
    """One-line, plain-text version of a spec value for compact cards."""
    s = re.sub(r'\s+', ' ', re.sub(r'<br\s*/?>', ' / ', value))
    s = html.unescape(re.sub('<[^>]+>', '', s)).strip(' /')
    return s if len(s) <= limit else s[:limit - 1].rstrip(' /,') + '…'


def slug_of(path):
    return path.rstrip('/').split('/')[-1]


class Site:
    def __init__(self):
        self.config = json.loads((SRC / 'site.json').read_text())
        self.images = Images(X.SOURCE, DIST / 'img')
        self._img_cache = {}
        self.pages = {}  # output path -> html
        self.generated = set()
        self.files = set()  # captured files (brochure PDFs) linked from pages, copied into dist/

    # ---------------------------------------------------------------- links
    def link(self, href):
        href = X.local_path(href or '')
        if not href or href.startswith(('#', 'mailto:', 'tel:', 'http://', 'https://', '//', 'javascript:')):
            return href
        path, _, frag = href.partition('#')
        path, _, query = path.partition('?')
        if path and not path.endswith('/') and not re.search(r'\.\w{2,5}$', path):
            path += '/'
        path = self.aliases.get(path, path)
        path = self.moved.get(path, path)
        if path.startswith(REMOVED_PATHS):
            return '/about-us/'
        if path.lower().endswith('.pdf') and (X.SOURCE / path.lstrip('/')).is_file():  # downloaded by fetch-brochures.py
            self.files.add(path)
            return path
        if path in self.generated:
            return path + (f'?{query}' if query else '') + (f'#{frag}' if frag else '')
        return ORIGIN + href

    def is_external(self, href):
        return self.link(href).startswith('http')

    def links(self, s):
        def repl(m):
            target = self.link(html.unescape(m.group(1)))
            extra = ' target="_blank" rel="noopener"' if target.startswith('http') else ''
            return f'href="{html.escape(target)}"{extra}'
        return Markup(re.sub(r'href="([^"]*)"', repl, fix_typos(str(s))))

    def img(self, src, widths=(480, 960)):
        key = (src, tuple(widths))
        if key not in self._img_cache:
            self._img_cache[key] = self.images.get(src, widths)
        return self._img_cache[key]

    # ---------------------------------------------------------------- data
    def load(self):
        t = time.time()
        self.cat = X.catalogue()
        # Models the capture only saw in listings get their own page here too, so no product links to Western's site
        for p in self.cat['products'].values():
            if not p['local']:
                big = re.sub(r'-\d+x\d+(\.\w+)$', r'\1', p['thumb'] or '')
                if big and (X.SOURCE / big.lstrip('/')).exists():
                    p['images'] = [big]
                p.update(local=True, description=f"{p['primary_cat_name']}. Contact us for full specifications, pricing and installation.")
        # Hoshizaki ranges come from the Western capture; move them into their own brand section.
        hz, self.moved = hoshizaki.split(self.cat, self.key_specs, ORIGIN)
        self.home = X.home()
        self.timeline = X.timeline()
        self.posts = []  # Western's blog is not published
        self.contact = X.contact()
        self.menu = [[m for m in col if m['path'] not in self.moved] for col in X.menu_products()]
        self.content = {p: json.loads(MK.rewrite(json.dumps(X.content_page(p), ensure_ascii=False))) for p in PAGE_TITLES}
        self.home = json.loads(MK.rewrite(json.dumps(self.home, ensure_ascii=False)))
        self.aliases = self.cat['aliases']
        # Dealer brands shown alongside the Western catalogue, in menu order.
        self.brands = [dict(hz, mod=hoshizaki)] + [dict(mod.catalogue(), mod=mod) for mod in (symphony, elanpro, bluestar, carrier)]
        self.brands = [b for b in self.brands if b['products']]
        print(f'extracted in {time.time() - t:.1f}s: {len(self.cat["products"])} products, '
              f'{len(self.cat["categories"])} categories, {len(self.posts)} posts, '
              + ', '.join(f"{len(b['products'])} {b['mod'].NAME}" for b in self.brands) + ' products')

        cats = self.cat['categories']
        products = self.cat['products']
        for n in cats.values():
            n['count'] = sum(n['path'] in p['cats'] for p in products.values())
        for t in self.cat['tags'].values():
            t['members'] = [m for m in t['members'] if m in products]
        self.cat['tags'] = {k: t for k, t in self.cat['tags'].items() if t['members']}
        for p in products.values():
            p['tags'] = [t for t in p['tags'] if t['path'] in self.cat['tags']]
        for col in self.menu:  # Western's own ice machines only, so the captured 27-900 kg range no longer fits
            for m in col:
                if m['path'] == '/products/ice-machine/' and m['path'] in cats:
                    m['range'] = models(cats[m['path']]['count'])
        for post in self.posts:
            words = sum(len(re.sub('<[^>]+>', '', b.get('html', '') + ' '.join(b.get('items', []))).split()) for b in post['body'])
            post['minutes'] = max(1, round(words / 200))
            first = next((b['html'] for b in post['body'] if b['type'] == 'p'), '')
            post['excerpt'] = re.sub(r'\s+', ' ', re.sub('<[^>]+>', '', first)).strip()

        # Every URL we will write, so links can be resolved before rendering.
        self.generated = {'/', '/products/', '/contact-us/', '/compare/', '/about-us/', '/service/', *PAGE_TITLES, *cats,
                          *self.cat['tags'], *(p for p, v in products.items() if v['local']),
                          *(post['url'] for post in self.posts), *self.aliases,
                          *(p for b in self.brands for p in (b['mod'].ROOT_PATH, *b['categories'],
                                                               *(u for u, q in b['products'].items() if q.get('local', True))))}

    @staticmethod
    def key_specs(specs, n=2):
        """The `n` most telling specs (capacity, volume, temperature...) of a Western-style spec list."""
        key = []
        for word in SPEC_PRIORITY:
            for s in specs:
                if s['label'] and word in re.sub('<[^>]+>', '', s['label']).lower() and s not in key:
                    key.append(s)
                    break
            if len(key) == n:
                break
        return key

    def card(self, p):
        if p.get('brand'):
            return {
                'name': p['name'], 'url': p['url'], 'href': p.get('href', p['url']), 'local': p.get('local', True), 'thumb': p['thumb'],
                'cat': p.get('sub') or p['primary_cat_name'], 'cat_slugs': p['cat_slugs'], 'brand': p['brand'],
                'key_specs': [{'label': s['label'], 'value': short(s['value'])} for s in p['key_specs']],
                'search': re.sub(r'\s+', ' ', html.unescape(' '.join(
                    [p['brand'], p['name'], p.get('model', ''), p['primary_cat_name'], p.get('sub') or '',
                     *(re.sub('<[^>]+>', ' ', s['label'] + ' ' + s['value']) for s in p['specs'])]))).lower(),
            }
        specs = p['specs']
        key = [{'label': s['label'], 'value': short(s['value'])} for s in self.key_specs(specs)]
        spec_text = ' '.join(re.sub('<[^>]+>', ' ', s['label'] + ' ' + s['value']) for s in specs)
        return {
            'name': p['name'],
            'url': p['url'],
            'href': p['url'] if p['local'] else ORIGIN + p['url'],
            'local': p['local'],
            'thumb': p.get('thumb') or p.get('list_thumb'),
            'cat': p['primary_cat_name'],
            'cat_slugs': sorted({slug_of(c) for c in p['cats']}),
            'key_specs': key,
            'search': re.sub(r'\s+', ' ', f"{p['name']} {p['primary_cat_name']} {spec_text}").lower(),
        }

    @staticmethod
    def page_title(t):
        """Captured Western SEO title without its company suffix, e.g. 'Freezer Archives - Western Refrigeration: ...'."""
        t = re.split(r'\s+[-|–]\s+Western Refrigeration', t)[0]
        return re.sub(r'\s+Archives$', '', t).strip()

    @staticmethod
    def page_description(d, fallback):
        """Captured description, unless it describes Western as the company."""
        return fallback if not d or re.search(r'Western Refrigeration|Hoshizaki Corporation|largest|manufacturer', d, re.I) else d

    def highlights(self, p):
        out = []
        for word in SPEC_PRIORITY:
            for s in p['specs']:
                if s['label'] and word in re.sub('<[^>]+>', '', s['label']).lower() and s not in out:
                    out.append(s)
                    break
            if len(out) == 3:
                break
        return out

    # ---------------------------------------------------------------- content pages
    def prepare_sections(self, path, page_title):
        cats = self.cat['categories']
        products = self.cat['products']
        out = []
        lead = ''
        for sec in self.content[path]['sections']:
            if sec['title'] in SKIP_SECTIONS:
                continue
            body, cards = X.cards_from(sec['blocks'])
            texts = [b for b in body if b['type'] in ('p', 'list', 'h')]
            images = [b for b in body if b['type'] == 'img']
            buttons = [b for b in body if b['type'] == 'button']
            for c in cards:
                c['eyebrow'] = fix_typos(c['eyebrow'])
                if not c['img'] and c['buttons']:
                    # Recommended-product cards without artwork: borrow a product photo.
                    target = self.link(c['buttons'][0]['href'])
                    target = self.aliases.get(target, target)
                    match = next((p for p in products.values() if target in p['cats'] and p['local']), None)
                    if match:
                        c['img'] = {'src': match['thumb'], 'alt': ''}
            if not texts and not images and not cards and not buttons:
                continue
            s = {
                'eyebrow': sec['eyebrow'], 'title': sec['title'], 'anchor': sec['anchor'],
                'text': texts, 'images': images, 'buttons': buttons, 'cards': cards,
                'layout': 'split' if images and len(images) <= 2 and (texts or buttons) else 'stack',
                'numbered': bool(cards) and all(not c['img'] and not c['html'] for c in cards),
                'soft': bool(cards),
            }
            if sec['title'] == 'Journey':
                s['special'] = 'timeline'
            # Intro row that only repeats the page name: use it as the page lead.
            if not out and not lead and not images and not cards and len(texts) <= 2 and \
                    (not sec['title'] or sec['title'].lower() in (page_title.lower(), 'research and development', 'factories', 'industries', 'careers')):
                parts = [f"<strong>{t['text']}</strong>" if t['type'] == 'h' else t.get('html', '') for t in texts]
                lead = ' '.join(parts)
                continue
            out.append(s)
        if path == '/factories/':
            for s in out:
                if s['title'] == 'Crafting Solutions':
                    s['cards'] = [{'title': '', 'eyebrow': '', 'img': None, 'html': [t['html']], 'buttons': []} for t in s['text']]
                    s['text'], s['numbered'], s['soft'] = [], True, True
        if path == '/careers/':
            for s in out:
                for c in s['cards']:
                    c['buttons'] = [b for b in c['buttons'] if not b['href'].startswith('#')]
        return out, lead

    # ---------------------------------------------------------------- rendering
    def env(self):
        env = Environment(loader=FileSystemLoader(SRC / 'templates'), autoescape=select_autoescape(['html']),
                          trim_blocks=True, lstrip_blocks=True)
        env.filters.update(link=self.link, is_external=self.is_external, links=self.links, nicedate=nicedate,
                           logo_name=lambda s: '' if re.search(r'New-Project|^\d', Path(s).stem) else
                           re.sub(r'^\d+-|-\d+$', '', Path(s).stem).replace('-', ' '))
        hashes = {f.name: hashlib.md5(f.read_bytes()).hexdigest()[:8] for f in (SRC / 'assets').glob('*.*')}
        products = self.cat['products']

        def menu_thumb(path):
            target = self.aliases.get(path, path)
            members = [p for p in products.values() if target in p['cats']]
            best = next((p for p in members if p['local']), members[0] if members else None)
            return (best.get('thumb') or best.get('list_thumb')) if best else None

        groups = ['Display & freezing', 'Kitchen & bar', 'Specialty & retail']
        menu_columns = [{'title': groups[i] if i < len(groups) else '',
                         'items': [dict(m, range=fix_typos(m['range']), thumb=menu_thumb(m['path'])) for m in col]}
                        for i, col in enumerate(self.menu)]
        brand_logo = {b['name']: b['img'] for b in self.config.get('brands', [])}
        brand_menu = [
            {'name': 'Western Equipments', 'logo': brand_logo.get('Western'), 'href': '/products/',
             'count': len(products), 'text': 'Commercial refrigeration', 'columns': menu_columns},
        ]
        for b in self.brands:
            mod, bcats = b['mod'], b['categories']
            brand_menu.append(
                {'name': mod.NAME, 'logo': brand_logo.get(mod.NAME), 'href': mod.ROOT_PATH,
                 'count': len(b['products']), 'text': mod.MENU_TEXT,
                 'columns': [{'title': title, 'items': [{'label': bcats[p]['name'], 'path': p, 'thumb': bcats[p]['thumb'],
                                                         'range': models(bcats[p]['count'])} for p in paths]}
                             for title, paths in b['groups'] if paths]})
        for b in brand_menu:  # long columns are split in two, so the menu stays within the screen height
            b['columns'] = [{'title': c['title'] if k == 0 else ' ', 'items': c['items'][k:k + n]}
                            for c in b['columns'] for n in [math.ceil(len(c['items']) / max(1, math.ceil(len(c['items']) / 6)))]
                            for k in range(0, len(c['items']), n)]
        env.globals.update(
            site=self.config, images=self.img, asset=lambda n: f'/assets/{n}?v={hashes[n]}',
            menu_columns=menu_columns, brand_menu=brand_menu, product_total=len(self.cat['products']),
            footer_categories=[{'label': m['label'], 'path': m['path']} for col in self.menu for m in col][:8],
            menu_feature=self.home['intro']['img'],
            year=date.today().year, logo=self.config['logo'], favicon=self.config['favicon'],
            touch_icon=self.config['touch_icon'],
        )
        return env

    def write(self, path, html_text):
        f = DIST / (path.strip('/') + '/index.html' if path.endswith('/') else path.lstrip('/'))
        if path == '/':
            f = DIST / 'index.html'
        f.parent.mkdir(parents=True, exist_ok=True)
        html_text = re.sub(r'\n\s*\n+', '\n', html_text)
        if path != '/404.html':  # canonical URL so Google indexes www.mkengg.in, not vercel.app or mkengg.in
            url = self.config['url'] + path
            html_text = html_text.replace('</title>', f'</title>\n<link rel="canonical" href="{url}">\n<meta property="og:url" content="{url}">', 1)
        f.write_text(html_text, encoding='utf-8')
        self.pages[path] = f

    def render_brand(self, env, b, common):
        mod, bproducts, bcats = b['mod'], b['products'], b['categories']
        name, root = mod.NAME, mod.ROOT_PATH
        cards = {u: self.card(p) for u, p in bproducts.items()}
        tree = [dict(c, children=[]) for c in bcats.values()]
        tree_root = {'name': f'All {name}', 'path': root, 'count': len(bproducts)}
        trail = [{'name': name, 'path': root}]
        range_chips = [{'name': f'All {name}', 'path': root, 'count': len(bproducts)}] + \
                      [{'name': o['name'], 'path': o['path'], 'count': o['count']} for o in bcats.values()]
        self.write(root, env.get_template('catalog.html').render(
            title=mod.TITLE, trail=[{'name': name}],
            lead=f"{len(bproducts)} {name} models across {len(bcats)} ranges. Ask us for pricing, delivery and installation.",
            chips=[{'name': 'All', 'filter': '', 'count': len(bproducts)}] +
                  [{'name': c['name'], 'filter': c['slug'], 'count': c['count']} for c in bcats.values()],
            chips_label='Filter by range', current=root, open_paths=set(), tree=tree, tree_root=tree_root,
            items=list(cards.values()), show_tiles=True, section='products',
            tiles=[{'path': c['path'], 'img': c['thumb'], 'name': c['name'], 'range': f"{c['count']} models"} for c in bcats.values()],
            tiles_title=f'{name} ranges',
            meta_title=f"{mod.TITLE} | {self.config['name']}",
            meta_description=f"{mod.META}: {len(bproducts)} models.", **common))
        for path, c in bcats.items():
            subs = c.get('subs') or []
            chips = ([{'name': 'All', 'filter': '', 'count': c['count']}] +
                     [{'name': s['name'], 'filter': s['slug'], 'count': s['count']} for s in subs]) if len(subs) > 1 else range_chips
            blurb = c.get('blurb')
            self.write(path, env.get_template('catalog.html').render(
                title=f"{name} {c['name']}", trail=trail + [{'name': c['name']}],
                lead=f"{c['count']} model{'s' if c['count'] != 1 else ''}" + (f' · {blurb}' if blurb else '') + '.',
                chips=chips, chips_label='Sub-categories' if len(subs) > 1 else 'Ranges',
                current=path, open_paths=set(), tree=tree, tree_root=tree_root,
                items=[cards[u] for u, p in bproducts.items() if p['primary_cat'] == path], section='products',
                meta_title=f"{name} {c['name']} | {self.config['name']}",
                meta_description=f"{name} {c['name'].lower()}: {c['count']} models" + (f", including {blurb}" if blurb else '') + '.',
                **common))
        for u, p in bproducts.items():
            if not p.get('local', True):
                continue
            same = [o for o, q in bproducts.items() if o != u and q['primary_cat'] == p['primary_cat']]
            rel = [o for o in same if p.get('sub') and bproducts[o].get('sub') == p['sub']]
            rel += [o for o in same if o not in rel]
            p['highlights'] = self.highlights(p) if mod is hoshizaki else \
                (p['key_specs'] + [s for s in p['specs'] if s not in p['key_specs']])[:3]
            self.write(u, env.get_template('product.html').render(
                p=p, related=[cards[r] for r in rel[:4]],
                trail=trail + [{'name': p['primary_cat_name'], 'path': p['primary_cat']}, {'name': p['name']}],
                section='products', meta_title=f"{name} {p['name']} – {p.get('sub') or p['primary_cat_name']} | {self.config['name']}",
                meta_description=f"{name} {p['name']} {(p.get('sub') or p['primary_cat_name']).lower()}. " +
                                 ', '.join(html.unescape(re.sub('<[^>]+>', ' ', f"{s['label']} {s['value']}")).strip()
                                           for s in p['specs'][:3] if s['label']) + f". Available from {self.config['name']} in Madurai and Trichy."))

    def build(self):
        t0 = time.time()
        self.load()
        if DIST.exists():
            for child in DIST.iterdir():
                if child.name != 'img':
                    shutil.rmtree(child) if child.is_dir() else child.unlink()
        DIST.mkdir(exist_ok=True)
        env = self.env()
        cats = self.cat['categories']
        products = self.cat['products']
        cards = {u: self.card(p) for u, p in products.items()}
        ordered = list(products)  # capture order: detail pages first, then listing-only

        def crumbs_for(path):
            trail = []
            n = cats.get(path)
            while n:
                trail.insert(0, {'name': n['name'], 'path': n['path']})
                n = cats.get(n['parent'])
            return [{'name': 'Products', 'path': '/products/'}] + trail

        range_cards = []
        menu_lookup = {m['path']: m for col in self.menu for m in col}
        brand_cats = {path: c for b in self.brands for path, c in b['categories'].items()}
        for rc in self.home['range_cards']:
            if self.link(rc['path']) in brand_cats:
                c = brand_cats[self.link(rc['path'])]
                range_cards.append({'path': c['path'], 'img': rc['img'], 'name': f"Hoshizaki {c['name'].lower()}", 'range': models(c['count'])})
                continue
            target = self.aliases.get(rc['path'], rc['path'])
            m = menu_lookup.get(rc['path']) or menu_lookup.get(target)
            n = cats.get(target)
            range_cards.append({'path': rc['path'] if rc['path'] in self.generated else target, 'img': rc['img'],
                                'name': m['label'] if m else (n['name'] if n else ''),
                                'range': fix_typos(m['range']) if m else (n.get('range') or (f"{n['count']} models" if n else ''))})

        common = dict(range_cards=range_cards)

        # Home
        # industries_links = {'Hotels': '/industries/#foodservice', 'Cafe': '/industries/#foodservice',
        #                     'Retail': '/industries/#retail', 'Bar': '/industries/#beverage'}
        # for ind in self.home['industries']:
        #     ind['href'] = next((v for k, v in industries_links.items() if ind['title'].startswith(k)), '/industries/')
        removed_banners = {'/wp-content/uploads/2026/07/Vending-Machine-Western-Refrigeration.png',
                           '/wp-content/uploads/2025/07/Western-Refrigeration.webp'}
        self.home['banners'] = [b for b in self.home['banners'] if b['img'] not in removed_banners]
        for b in self.home['banners']:
            target = products.get(b['href'] or '')
            b['alt'] = f"{target['name']} – {target['primary_cat_name']}" if target else 'Featured product range'
        self.write('/', env.get_template('home.html').render(
            home=self.home, posts=self.posts,
            mk=MK.HOME, all_products=len(products) + sum(len(b['products']) for b in self.brands),
            meta_title=MK.HOME['meta_title'], meta_description=MK.HOME['meta_description'],
            schema=MK.organization(self.config), **common))

        # Catalogue: all products
        top = self.cat['tree']
        self.write('/products/', env.get_template('catalog.html').render(
            title='All products', trail=[{'name': 'Products'}],
            lead=f'{len(products)} models across {len(top)} categories. Filter instantly, open any model for full specifications, or tick Compare to see models side by side.',
            chips=[{'name': 'All', 'filter': '', 'count': len(products)}] + [{'name': n['name'], 'filter': n['slug'], 'count': n['count']} for n in top],
            chips_label='Filter by category', current='/products/', open_paths=set(), tree=top,
            items=[cards[u] for u in ordered], show_tiles=True, section='products',
            meta_title=f"Products | {self.config['name']}",
            meta_description=f"Browse {len(products)} commercial refrigeration models: visi coolers, deep freezers, stainless steel kitchen refrigeration, ice machines and more.",
            **common))

        # Categories (and the alias URL used by the original menu)
        for path, n in list(cats.items()) + [(a, cats[t]) for a, t in self.aliases.items()]:
            members = [cards[u] for u in ordered if n['path'] in products[u]['cats']]
            open_paths = set()
            m = n
            while m:
                open_paths.add(m['path'])
                m = cats.get(m['parent'])
            if n['children']:
                chips = [{'name': 'All', 'path': n['path'], 'count': n['count']}] + [{'name': c['name'], 'path': c['path'], 'count': c['count']} for c in n['children']]
            elif n['parent']:
                parent = cats[n['parent']]
                chips = [{'name': 'All ' + parent['name'], 'path': parent['path'], 'count': parent['count']}] + [{'name': c['name'], 'path': c['path'], 'count': c['count']} for c in parent['children']]
            else:
                chips = []
            rng = fix_typos(n.get('range', ''))
            lead = f"{n['count']} model{'s' if n['count'] != 1 else ''}" + (f' · {rng}' if rng else '')
            self.write(path, env.get_template('catalog.html').render(
                title=n['name'], trail=crumbs_for(n['path']), lead=lead, chips=chips, chips_label='Sub-categories',
                current=n['path'], open_paths=open_paths, tree=top, items=members,
                section='products', meta_title=f"{self.page_title(n.get('meta_title') or n['name'])} | {self.config['name']}",
                meta_description=self.page_description(n.get('meta_description'), f"Western {n['name']} range from {self.config['name']}: {lead}."),
                **common))

        # Tags
        for path, t in self.cat['tags'].items():
            members = [cards[u] for u in t['members']]
            self.write(path, env.get_template('catalog.html').render(
                title=t['name'][:1].upper() + t['name'][1:], trail=[{'name': 'Products', 'path': '/products/'}, {'name': t['name']}],
                lead=f"{len(members)} model{'s' if len(members) != 1 else ''} tagged “{t['name']}”.", chips=[],
                current=path, open_paths=set(), tree=top, items=members, section='products',
                meta_title=f"{t['name']} | {self.config['name']}", **common))

        # Product detail pages
        for u, p in products.items():
            if not p['local']:
                continue
            rel = [r for r in p['related'] if r in products and r != u]
            if len(rel) < 4:
                rel += [o for o in ordered if o != u and o not in rel and p['primary_cat'] in products[o]['cats']][:4 - len(rel)]
            p['highlights'] = self.highlights(p)
            spec_desc = ', '.join(f"{re.sub('<[^>]+>', '', s['label'])} {re.sub('<[^>]+>', '', s['value'])}" for s in p['specs'][:4] if s['label'])
            self.write(u, env.get_template('product.html').render(
                p=p, related=[cards[r] for r in rel[:4]], trail=crumbs_for(p['primary_cat']) + [{'name': p['name']}],
                section='products', meta_title=f"{p['name']} – {p['primary_cat_name']} | {self.config['name']}",
                meta_description=f"Western {p['name']} {p['primary_cat_name'].lower()}, available from {self.config['name']}. {spec_desc}."))

        # Dealer brands: brand catalogue, range pages and product pages
        for b in self.brands:
            self.render_brand(env, b, common)

        # Content pages
        for path, (title, section) in PAGE_TITLES.items():
            sections, lead = self.prepare_sections(path, title)
            self.write(path, env.get_template('content.html').render(
                title=title, trail=[{'name': title}], lead=lead, eyebrow='', sections=sections, timeline=self.timeline,
                section=section, show_cta=True, meta_title=f"{title} | {self.config['name']}",
                meta_description=f"Refrigeration and cooling equipment for {title.lower()} from {self.config['name']}: "
                                 "hotels, restaurants, cafés, retail, dairy and pharma."))
        brand_menu = env.globals['brand_menu']
        for path, pg in MK.pages(self.config, brand_menu).items():
            self.write(path, env.get_template('content.html').render(
                title=pg['title'], trail=[{'name': pg['title']}], lead=pg['lead'], eyebrow='', sections=pg['sections'],
                timeline=[], section='company', show_cta=True, meta_title=f"{pg['title']} | {self.config['name']}",
                meta_description=pg['lead']))

        # Local landing page: "cooler dealers in Trichy"
        def first_thumb(items, path):
            return next((p['thumb'] for p in items if path in p['cats'] and p.get('thumb')), None)
        sym = next(b for b in self.brands if b['mod'] is symphony)
        ranges = [{'name': f"Symphony {c['name'].lower()}", 'text': c['blurb'] + '.', 'href': c['path'],
                   'img': first_thumb(sym['products'].values(), c['path'])}
                  for c in sym['categories'].values() if 'fan' not in c['slug']]
        for path, text in (('/products/visi-cooler/', 'Glass-door bottle and beverage coolers for shops, bakeries and cafés.'),
                           ('/products/water-cooler/', 'Storage water coolers for offices, schools, factories and public places.'),
                           ('/products/deep-freezer/', 'Hard top and glass top deep freezers for ice cream, dairy and frozen food.')):
            if path in cats:
                ranges.append({'name': f"Western {cats[path]['name'].lower()}", 'text': text, 'href': path,
                               'img': first_thumb(products.values(), path)})
        ranges.append({'name': 'Elanpro refrigeration', 'text': 'Commercial and pharma refrigeration: chillers, freezers and laboratory refrigerators.',
                       'href': '/elanpro/', 'img': next(b for b in brand_menu if b['href'] == '/elanpro/')['logo']})
        pg = MK.trichy_page(self.config, ranges)
        trichy = next(l for l in self.config['locations'] if l['name'] == 'Trichy')
        self.write(trichy['page']['path'], env.get_template('content.html').render(
            title=pg['title'], trail=[{'name': pg['title']}], lead=pg['lead'], eyebrow='', sections=pg['sections'],
            timeline=[], section='company', show_cta=True, meta_title=pg['meta_title'], meta_description=pg['meta_description'],
            schema={'@context': 'https://schema.org', **MK.business(self.config, trichy)}))

        self.write('/contact-us/', env.get_template('contact.html').render(
            schema={'@context': 'https://schema.org', '@graph': [MK.business(self.config, l) for l in self.config['locations']]},
            contact=self.contact, section='contact', meta_title=f"Contact us | {self.config['name']}",
            meta_description=f"Contact {self.config['name']} in Madurai and Trichy for sales, installation and service: "
                             f"{self.config['phones'][0]['display']}."))
        self.write('/compare/', env.get_template('compare.html').render(section='products', meta_title=f"Compare products | {self.config['name']}"))
        self.write('/404.html', env.get_template('404.html').render(meta_title=f"Page not found | {self.config['name']}"))

        # Data files for search and compare
        index = []
        for u in ordered:
            c, p = cards[u], products[u]
            th = self.img(c['thumb'], [160])
            index.append({'t': c['name'], 'u': c['href'], 'k': 'Product', 'c': c['cat'], 'i': th['src'] if th else '',
                          's': ' '.join(re.sub('<[^>]+>', '', s['value']) for s in p['specs'])})
        for b in self.brands:
            for u, p in b['products'].items():
                th = self.img(p['thumb'], [160])
                index.append({'t': f"{p['brand']} {p['name']}", 'u': p.get('href', u), 'k': 'Product', 'c': p.get('sub') or p['primary_cat_name'],
                              'i': th['src'] if th else '', 's': ' '.join(html.unescape(s['value']) for s in p['specs'])})
        for n in cats.values():
            index.append({'t': n['name'], 'u': n['path'], 'k': 'Category', 'c': cats[n['parent']]['name'] if n['parent'] else ''})
        for b in self.brands:
            index.append({'t': b['mod'].TITLE, 'u': b['mod'].ROOT_PATH, 'k': 'Category', 'c': b['mod'].NAME})
            for c in b['categories'].values():
                index.append({'t': f"{b['mod'].NAME} {c['name']}", 'u': c['path'], 'k': 'Category', 'c': b['mod'].NAME})
        for path, (title, _) in PAGE_TITLES.items():
            index.append({'t': title, 'u': path, 'k': 'Page'})
        index += [{'t': 'About us', 'u': '/about-us/', 'k': 'Page'}, {'t': 'Installation & service', 'u': '/service/', 'k': 'Page'},
                  {'t': 'Contact us', 'u': '/contact-us/', 'k': 'Page'}, {'t': 'Cooler dealers in Trichy', 'u': '/cooler-dealers-trichy/', 'k': 'Page'}]
        for post in self.posts:
            th = self.img(post['img'], [160])
            index.append({'t': post['title'], 'u': post['url'], 'k': 'Article', 'c': post['category'], 'i': th['src'] if th else ''})
        (DIST / 'search-index.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')))
        compare = {}
        for u, p in products.items():
            if p['local']:
                th = self.img(p['thumb'], [320])
                compare[u] = {'name': p['name'], 'url': u, 'cat': p['primary_cat_name'], 'img': th['src'] if th else '',
                              'specs': [[s['label'], s['value']] for s in p['specs']]}
        for b in self.brands:
            for u, p in b['products'].items():
                if not p.get('local', True):
                    continue
                th = self.img(p['thumb'], [320])
                compare[u] = {'name': f"{p['brand']} {p['name']}", 'url': u, 'cat': p.get('sub') or p['primary_cat_name'],
                              'img': th['src'] if th else '', 'specs': [[s['label'], s['value']] for s in p['specs']]}
        (DIST / 'products.json').write_text(json.dumps(compare, ensure_ascii=False, separators=(',', ':')))

        # Sitemap and robots.txt for search engines
        urls = ''.join(f"<url><loc>{self.config['url']}{u}</loc></url>\n" for u in sorted(self.pages) if u != '/404.html')
        (DIST / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                          f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', encoding='utf-8')
        (DIST / 'robots.txt').write_text(f"User-agent: *\nAllow: /\n\nSitemap: {self.config['url']}/sitemap.xml\n", encoding='utf-8')

        # Static assets
        shutil.copytree(SRC / 'assets', DIST / 'assets')
        for path in sorted(self.files):
            dst = DIST / path.lstrip('/')
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(X.SOURCE / path.lstrip('/'), dst)
        # Icons and the link-preview image are served as files, not as converted WebP
        for key in ('favicon', 'touch_icon', 'share_image', 'logo', 'hero_video'):
            if not self.config.get(key):
                continue
            f = X.SOURCE / self.config[key].lstrip('/')
            dst = DIST / self.config[key].lstrip('/')
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
        Image.open(X.SOURCE / self.config['favicon'].lstrip('/')).save(DIST / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)])

        made, total, removed = self.images.render()
        print(f'{len(self.pages)} pages, {total} images ({made} converted, {removed} removed) in {time.time() - t0:.1f}s')
        if '--dump' in sys.argv:
            (ROOT / 'build-data.json').write_text(json.dumps(
                {'catalogue': {k: v for k, v in self.cat.items() if k != 'tree'}, 'home': self.home, 'posts': self.posts},
                default=list, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    Site().build()
