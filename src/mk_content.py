"""MK Engineering's own copy: home hero, About and Service pages, and rewording of
captured Western text that described Western as the company.

Keep claims factual: MK Engineering supplies, installs and services equipment
from the brands it deals in. Don't add years, numbers or certifications that
the owner hasn't confirmed.
"""
import re

COMPANY = 'MK Engineering'
PRODUCTS_IMG = '/wp-content/uploads/2026/10/Western-Refrigeration-Products.jpg'

HOME = {
    'eyebrow': 'MK Engineering · Madurai & Trichy',
    'title_html': 'Cooling equipment, <span>supplied</span> and serviced',
    'lead': 'MK Engineering helps businesses across Tamil Nadu choose, install and look after commercial '
            'refrigeration and cooling equipment from <strong>Western, Symphony and Elanpro</strong>, '
            'with local support from our offices in Madurai and Trichy.',
    'meta_title': 'MK Engineering | Cooler & refrigeration dealers in Trichy and Madurai',
    'meta_description': 'MK Engineering, Trichy and Madurai: dealers for Symphony air coolers, Western visi coolers '
                        'and deep freezers, and Elanpro commercial refrigeration, with installation and service across Tamil Nadu.',
}


def p(html):
    return {'type': 'p', 'html': html}


def card(title, text, eyebrow='', img=None, buttons=()):
    return {'title': title, 'eyebrow': eyebrow, 'img': {'src': img, 'alt': title} if img else None,
            'html': [text] if text else [], 'buttons': list(buttons)}


def section(title, eyebrow='', text=(), images=(), buttons=(), cards=(), numbered=False, anchor=''):
    images = [{'src': s, 'alt': title} for s in images]
    return {'title': title, 'eyebrow': eyebrow, 'anchor': anchor, 'text': list(text), 'images': images,
            'buttons': list(buttons), 'cards': list(cards), 'numbered': numbered, 'soft': bool(cards),
            'layout': 'split' if images and len(images) <= 2 and text else 'stack'}


def pages(site, brands):
    """About and Service pages. `brands` is the brand menu (name, href, count, logo)."""
    offices = [card(l['name'], l['address'], eyebrow='Office', buttons=[{'text': 'Get directions', 'href': l['maps_url']}])
               for l in site['locations']]
    brand_cards = [card(b['name'], f"{b['text']}: {b['count']} models in our catalogue.", img=b['logo'],
                        buttons=[{'text': f"Browse {b['name']}", 'href': b['href']}]) for b in brands]
    for c in brand_cards:
        c['cover'] = False
    clients = ', '.join(c['name'] for c in site.get('clients', []))
    about = {
        'title': 'About us',
        'lead': f'{COMPANY} supplies, installs and services commercial refrigeration and cooling equipment '
                'for businesses across Tamil Nadu, from our offices in Madurai and Trichy.',
        'sections': [
            section('Cooling equipment, and the people behind it', 'Who we are', images=[PRODUCTS_IMG], text=[
                p('Shops, restaurants, hotels, bakeries, dairies, hospitals and factories all depend on equipment that '
                  'keeps things cold. We help them pick the right model for their space and daily use, deliver and '
                  'install it, and keep it running afterwards.'),
                p('We deal in trusted brands, so you can compare options in one place and get honest advice on what '
                  'fits your requirement and budget.'),
            ], buttons=[{'text': 'Browse products', 'href': '/products/'}, {'text': 'Contact us', 'href': '/contact-us/'}]),
            section('What we do', 'Our services', numbered=True, cards=[
                card('Advice', 'Tell us what you need to store, display or serve. We suggest the models that fit.'),
                card('Supply', 'Equipment from Western, Symphony, Elanpro and the other brands we deal with.'),
                card('Installation', 'Delivery and installation at your site, so the equipment works as it should from day one.'),
                card('Service', 'Support and service after installation. Call either office when you need us.'),
            ]),
            section('Brands we deal with', 'Our catalogue', cards=brand_cards),
            *([section('Businesses we work with', 'Our clients', text=[p(f'Our clients include {clients}.')])] if clients else []),
            section('Visit or call us', 'Our offices', cards=offices),
        ],
    }
    service = {
        'title': 'Installation & service',
        'lead': 'Buying cooling equipment is only the start. We install it properly and support you afterwards, '
                'across Tamil Nadu from Madurai and Trichy.',
        'sections': [
            section('How we work', 'From enquiry to running equipment', numbered=True, cards=[
                card('Understand your requirement', 'Space, capacity, daily use and budget. We help you narrow down the options.'),
                card('Clear quote', 'Model, availability, delivery and installation for your location.'),
                card('Delivery and installation', 'We deliver and install the equipment at your site.'),
                card('After-sales service', 'Contact us for service and support with your installation.'),
            ]),
            section('Need service?', 'Support', text=[
                p('Call either office or send an enquiry with your equipment model and location, and our team will get back to you.'),
            ], buttons=[{'text': 'Contact us', 'href': '/contact-us/'}]),
            section('Our offices', 'Madurai & Trichy', cards=offices),
        ],
    }
    return {'/about-us/': about, '/service/': service}


def trichy_page(site, ranges):
    """Landing page for people searching for cooler dealers in Trichy. `ranges`: name, text, href, img."""
    office = next(l for l in site['locations'] if l['name'] == 'Trichy')
    others = [l for l in site['locations'] if l['name'] != 'Trichy']
    phones = ' or '.join(f'<a href="tel:{ph["tel"]}">{ph["display"]}</a>' for ph in site['phones'])
    range_cards = [card(r['name'], r['text'], img=r['img'], buttons=[{'text': 'See models', 'href': r['href']}]) for r in ranges]
    return {
        'title': 'Cooler dealers in Trichy',
        'meta_title': f'Cooler dealers in Trichy | Air coolers, visi coolers & freezers | {COMPANY}',
        'meta_description': f'{COMPANY} is a cooler dealer in Trichy (Tiruchirappalli): Symphony air coolers, Western visi '
                            f'coolers, water coolers and deep freezers, and Elanpro refrigeration. Visit us at {office["address"]}.',
        'lead': f'{COMPANY} sells, installs and services air coolers and commercial coolers in Trichy, from our office '
                'in Tharanallur, Old Palpannai.',
        'sections': [
            section('Air coolers and commercial coolers in Trichy', f'{COMPANY} · Trichy', images=[PRODUCTS_IMG], text=[
                p(f'Looking for a cooler dealer in Trichy? {COMPANY} deals in <strong>Symphony</strong> air coolers, '
                  '<strong>Western</strong> visi coolers, water coolers and deep freezers, and <strong>Elanpro</strong> '
                  'commercial and pharma refrigeration.'),
                p('Homes, shops, offices, restaurants, bakeries, hotels and factories in Trichy and nearby towns can come '
                  'to us for advice, supply, installation and after-sales service.'),
                p(f'Call {phones}, or visit our Trichy office.'),
            ], buttons=[{'text': 'Get directions', 'href': office['maps_url']}, {'text': 'Contact us', 'href': '/contact-us/'}]),
            section('Coolers we supply in Trichy', 'Our range', cards=range_cards),
            section('Buying a cooler from us', 'How it works', numbered=True, cards=[
                card('Tell us what you need', 'Room or shop size, what you need to cool or store, and your budget.'),
                card('Pick the right model', 'We suggest models that fit and share a clear quote.'),
                card('Delivery and installation', 'We deliver and install the cooler at your home, shop or site.'),
                card('Service afterwards', 'Call our Trichy office whenever you need service or support.'),
            ]),
            section('Visit our Trichy office', 'Address', cards=[
                card(f'{COMPANY}, Trichy', office['address'], eyebrow='Office',
                     buttons=[{'text': 'Get directions', 'href': office['maps_url']}]),
                *[card(f'{COMPANY}, {l["name"]}', l['address'], eyebrow='Also at',
                       buttons=[{'text': 'Get directions', 'href': l['maps_url']}]) for l in others],
            ]),
        ],
    }


def business(site, loc):
    """schema.org LocalBusiness for one office."""
    b = {'@type': ['Store', 'HVACBusiness'], '@id': f"{site['url']}/#{loc['name'].lower()}",
         'name': f"{COMPANY} {loc['name']}", 'url': site['url'] + (loc['page']['path'] if loc.get('page') else '/'),
         'image': site['url'] + site['logo'], 'telephone': [ph['tel'] for ph in site['phones']], 'email': loc['email'],
         'address': {'@type': 'PostalAddress', 'streetAddress': loc['street'], 'addressLocality': loc['city'],
                     'postalCode': loc['postcode'], 'addressRegion': 'Tamil Nadu', 'addressCountry': 'IN'},
         'hasMap': loc['maps_url'], 'areaServed': loc['city'],
         'brand': [{'@type': 'Brand', 'name': n} for n in ('Symphony', 'Western', 'Elanpro')],
         'parentOrganization': {'@id': f"{site['url']}/#org"}}
    return b


def organization(site):
    """schema.org Organization + WebSite for the home page (helps Google show the brand name)."""
    return {'@context': 'https://schema.org', '@graph': [
        {'@type': 'Organization', '@id': f"{site['url']}/#org", 'name': COMPANY, 'alternateName': site['alternate_names'],
         'url': site['url'] + '/', 'logo': site['url'] + site['logo'], 'email': site['email'],
         'telephone': site['phones'][0]['tel'], 'sameAs': [s['url'] for s in site['social']],
         'description': site['tagline'] + '.',
         'department': [business(site, l) for l in site['locations']]},
        {'@type': 'WebSite', '@id': f"{site['url']}/#website", 'name': COMPANY, 'alternateName': site['alternate_names'][0],
         'url': site['url'] + '/', 'publisher': {'@id': f"{site['url']}/#org"}},
    ]}


# Captured Western text that speaks as the company -> MK Engineering wording.
REWRITES = [
    (r'Western takes pride in its role as an innovative partner', f'{COMPANY} takes pride in being a reliable partner'),
    (r'At Western, we pride ourselves', f'At {COMPANY}, we pride ourselves'),
    (r'with Western\.', f'with {COMPANY}.'),
    (r'Western offers', 'We supply'),
]


def rewrite(s):
    for pat, rep in REWRITES:
        s = re.sub(pat, rep, s)
    return s
