# Brands and catalogue

## Western Equipments (Western Refrigeration)

- **Source:** a full capture of https://westernequipments.com in `source/`, made with `mirror.py` and repaired by `finalize.py` and `repair-assets.py`. These are one-off tools, not part of the build.
- **Extraction:** `src/extract.py` parses the captured WordPress/WooCommerce pages with BeautifulSoup.
- **Products:** 192 in total.
  - 140 have captured detail pages (`local: True`).
  - 52 were only captured as listing entries. Their cards link to the original site and show "Details on original site".
- **URLs:** Categories live under `/products/...` (52, nested) and product pages under `/product/...`. One alias exists: `/products/stainless-steel/under-counter-product/preparation-table/` points to the static-cooling path.
- **Pages:**
  - The About, Factories, R&D, Sustainability, Careers, Industries and Service pages, plus the blog (5 posts), still contain Western's own company content.
  - The Company, Service and Blog nav links are hidden in `base.html`, but the pages are still generated and linked from elsewhere.
- **FAQs:** category FAQs were removed on request. The data still exists in the capture, but the template no longer renders it.

## Hoshizaki

- **Source:** no fetch of its own. Western sells Hoshizaki's ice machines and stainless steel kitchen refrigeration, so they are in the Western capture. `hoshizaki.split()` (called first in `Site.load()`) takes every product under `/products/stainless-steel/` and `/products/ice-machine/hoshizaki-ice-machine/` out of the Western catalogue (products, categories, tree, aliases) and returns them as a brand under `/hoshizaki/` with four ranges: Ice Machines, Under Counter Refrigerators, Upright Refrigerators, Preparation Tables. Western keeps its own 4 ice machines.
- **Shape:** products keep Western's specs, images and brochure; listing-only models (no detail page in the capture) have `local: False` and link to westernequipments.com, as they did under Western.
- **Old URLs:** `Site.moved` maps the old Western paths to the new ones; `link()` applies it to captured content, and `vercel.json` has a permanent redirect for each (generated from `Site.moved`; regenerate if the capture changes).
- **Logo:** the penguin badge from Hoshizaki Europe's logo, in `source/wp-content/uploads/mk/brands/hoshizaki.png`.

## Symphony

The Symphony section shows Symphony's commercial and industrial range from **symphonyventicool.com**. It replaced the earlier capture of home air coolers and tower fans from `shop.symphonylimited.com` (December 2026, at the owner's request).

- **Fetch:** `fetch-symphony.py` reads the WordPress product list (`/wp-json/wp/v2/product` and `/product_cat`), then each product page, and saves:
  - `source/symphony/products.json`: name, category, tagline, description, headline stats (`.top-feature-box`), features (`.feature-box .fdesc`), spec rows (`.tech-table table`), footnote, image URLs
  - every gallery photo as WebP (1400px) in `source/symphony/img/`, replacing the old photos. Gallery images are lazy-loaded, so the real address is in `data-src`.
  - The site's firewall rejects a bare `Mozilla/5.0` user agent; the script sends a full browser one.
- **Module:** `src/symphony.py`. Constants: `NAME`, `ROOT_PATH='/symphony/'`, `MENU_TEXT`, `TITLE`, `META`, `CATEGORIES`.
- **Ranges:** Symphony's own two categories: Commercial Portable Coolers (`/symphony/commercial-coolers/`) and Industrial Ducting Coolers (`/symphony/industrial-coolers/`).
- **Specs:** taken as-is from the spec tables. Products with two variant tables (SPS75 / SPU75) get one merged table with "a / b" values. "Minimum order quantity" is dropped. The headline stats become the card and highlight figures.
- **Description:** shown under the product name (`p.description` in `product.html`; other brands don't set it).
- **Old URLs:** `vercel.json` redirects the retired range pages (desert, tower, personal coolers, tower fans) to `/symphony/`. Old product pages now return the 404 page.

## Elanpro

- **Fetch:** `fetch-elanpro.py` reads the public WooCommerce Store API (`elanpro.net/wp-json/wc/store/v1/products` and `/products/categories`) and saves:
  - `source/elanpro/products.json` and `categories.json`
  - up to 6 photos per product in `source/elanpro/img/`
- **Fetch etiquette:** the script fetches politely, with 3 threads and pauses. Elanpro's robots.txt restricts AI collection; MK Engineering is an authorised Elanpro dealer and chose to proceed. Keep refreshes infrequent and polite.
- **Module:** `src/elanpro.py`.
- **Ranges:** the 14 top-level WooCommerce categories. Each product's deepest category becomes `sub`, which feeds the sub-category chips on its range page.
- **Menu:** columns are set by `GROUPS`: Retail & display, Kitchen & bar, Specialty.
- **Specs:** the rows of the description's spec table. Features are the short description's `<p>`/`<li>` text.
- **Placeholder photos:** 34 products only have Elanpro's "IMAGE coming soon" artwork (`comingSoon.png`).
  - They are flagged `no_photo` and sorted last.
  - They are never used as range thumbnails.
  - Replace them if the dealer gets real photos.
- **Prices:** Elanpro lists none (all 0). Nothing to hide.
- **Logo:** Elanpro's site only has a white logo. It was recoloured to Elanpro blue `#005FAF` and saved as `source/wp-content/uploads/mk/brands/elanpro.png`.

## Blue Star

- **Fetch:** `fetch-bluestar.py` reads two sources into `source/bluestar/products.json` and `img/` (up to 6 photos each, reused between runs):
  - **bluestarindia.com/products:** a breadth-first crawl of the product tree. Each series page's `__NEXT_DATA__` holds `pageProps.product` (a dict on 4-level pages, a one-item list on 5-level pages): `Product_Name`, `Product_Description`, `Product_Image`, `Product_Features.Title_Desc`, `Product_Range`. Room ACs and air coolers there only link to the shop, so they are skipped.
  - **consumer.bluestarindia.com (Shopify):** `products.json` for room ACs and air coolers; field-trial and test items (`exclude-from-search`) and duplicate titles are dropped. Features come from the `.rich-text` blocks, specs from `#mx_t_s_dams_metafields` rows, labelled with Blue Star's two spec-label JSON files on the Shopify CDN. Prices are not captured.
  - Also saves the Blue Star logo to `source/wp-content/uploads/mk/brands/bluestar.png`.
- **Module:** `src/bluestar.py`, `ROOT_PATH='/blue-star/'`. Seven ranges in two menu columns; `sub` is Blue Star's second-level range (site) or AC/cooler type from the title (shop). Shop titles are tidied by `shop_name()`.

## Carrier

- **Source:** the **US** site (carrier.com/us/en), residential and commercial equipment, as the owner asked. Commercial controls, sensors, building automation and software are left out. VRF pages use a different layout and are not captured.
- **Fetch:** `fetch-carrier.py` takes product URLs from `carrier.com/us/en/sitemap.xml` for the categories in `CATEGORIES`, and reads each page's hero (`.cmp-pdp-hero-benefits__card`: name, tagline, feature tags), overview (`.cmp-overview__text`), headline stats (`.cmp-stat-basic`) and model (JSON-LD, parsed leniently because some pages have malformed JSON). One photo per product. Earlier captures are reused; `--fresh` refetches all.
- **Module:** `src/carrier.py`, `ROOT_PATH='/carrier/'`. Stats become the spec table (repeated labels merged as "a / b"); three menu columns: home heating & cooling, home air quality & controls, commercial.

## Adding another dealer brand

1. **Write `fetch-<brand>.py`.** It should save the raw data plus WebP photos into `source/<brand>/`. Prefer an official JSON feed (Shopify `products.json` or WooCommerce Store API) over HTML scraping, and keep the request rate low.
2. **Write `src/<brand>.py`** with:
   - the constants `NAME`, `ROOT_PATH`, `MENU_TEXT`, `TITLE` and `META`
   - a `catalogue()` function that returns `{'products': {...}, 'categories': {...}, 'groups': [(title, [paths])]}`
   - Products follow the shape in `docs/architecture.md`. Categories need `slug`, `name`, `path`, `count`, `thumb`, and optionally `blurb` and `subs`. The two existing modules are the templates to copy.
3. **Register it:** add the module to the tuple in `Site.load()` (`for mod in (symphony, elanpro)`), in the order it should appear in the menu.
4. **Add the logo:** put it in `source/wp-content/uploads/mk/brands/` and add `{"name": NAME, "img": ...}` to `site.json` → `brands`. The name must match `NAME`.
5. **Build, validate and check** the menu, the brand page, a range page and a product page.

## Search and compare

`search-index.json` entries look like `{t: title, u: url, k: kind, c: context, i: thumb, s: spec text}`. Their kinds are Product, Category, Page and Article.

Dealer-brand products are prefixed with the brand name, e.g. "Symphony Venti Cool 20U". `products.json` (compare) holds every product that has a detail page.
