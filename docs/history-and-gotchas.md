# History, known issues and gotchas

## How the project got here

1. **Capture:** westernequipments.com was captured into the repo. Tag `original-replica` (commit `98bd6a9`) is that untouched copy.
2. **Redesign** (commits `36a4846`, `5c40b38`): the WordPress pages were replaced by this static generator.
   - Fast WebP images, one CSS file and one JS file. Output went from 234 MB to 68 MB at the time.
   - Added instant search, catalogue filters, compare, enquiry forms and the mega menu.
3. **MK branding** (by the owner, plus `9156dbc`):
   - MK logo and icon (the original ribbon "MK Engineering" design, not the "v2" oval).
   - Phones, emails, Madurai and Trichy addresses with Google Maps links.
   - "Brands we deal with" and clients strips.
   - Company nav hidden, footer Company column removed.
4. **Dealer brands** (`9156dbc`):
   - Symphony and Elanpro catalogues, with prices removed on request.
   - The Products menu became brand-based: Western Equipments → Symphony → Elanpro.
   - Category FAQs removed.
5. **Launch:** PR #1 merged `redesign` into `main` (`c9058a0`), then `vercel.json` was added (`f85a219`). `mkengg.in` went live on Vercel.

`brand/logo-options/` holds the logo concepts made along the way (A–J, symbolic S1–S4). None of them is used yet.

## Known issues / to-do

- **MK identity is done; product content stays Western's.**
  - `site.json` → `name` is `MK Engineering`, so every title ends in "| MK Engineering".
  - MK's own copy lives in `src/mk_content.py`: home hero, About, Service, and the `REWRITES` that reword captured "Western offers…" text.
  - Western's corporate pages and blog are no longer published (`REMOVED_PATHS` in `build.py`; any link to them goes to `/about-us/`).
  - Product and category text still names Western as the *product brand*, which is correct.
- **No links to Western's product pages:** 52 models (Western and Hoshizaki) were only captured from listings, with a name, category and one photo. `Site.load()` marks them local and gives them a page with a "contact us for specifications" line; the full-size photo is used when it was captured. Brochure PDFs: `fetch-brochures.py` downloads them into `source/wp-content/uploads/...`; `link()` serves any PDF present there from the site (copied into dist/ by the build), and the rest still link to westernequipments.com. Western's server blocks quick repeat downloads (403), so the script stops at the first refusal; rerun it later to resume.
- **Meta keywords:** built in `base.html` from the page context: a product page lists its brand, model and range; catalogue pages list every product on them; other pages list every brand and range. Each also gets MK Engineering and the Trichy/Madurai dealer phrases. Google ignores this tag for ranking; titles, descriptions and the sitemap carry the real weight. No Product structured data: Google requires a price for it, and prices are not published.
- **Icons and link previews:** `site.json` `favicon`, `touch_icon` and `share_image` (1200×630, used as `og:image`) are MK's own files in `source/wp-content/uploads/mk/`; the build copies them, plus `logo`, as plain files and writes `/favicon.ico`. They must not point at Western files: WhatsApp and Google fall back to the touch icon when `og:image` is missing.
- **Industries is hidden (Dec 2026, owner's request):** the nav tab, drawer entry, home "Industries we serve" section and the `/industries/` page are commented out (`{# ... #}` in `base.html`/`home.html`, `PAGE_TITLES` in `build.py`); `vercel.json` sends `/industries/` to `/products/`. Uncomment those to restore it and drop the redirect.
- **Products mega menu:** opens as the brand list only; hovering a brand widens it and fades in that brand's ranges (`site.js`, `.menu--mega` in `site.css`). Columns over 6 ranges are split in two in `build.py`.
- **Industries page (when shown):** still Western's captured content, reworded via `mk_content.REWRITES`. Check new sentences there if the capture changes.
- **Analytics and email:** not set up; see `docs/deployment.md`.
- **Local SEO:** `/cooler-dealers-trichy/` targets "cooler dealers in Trichy"; its text is `mk_content.trichy_page`, schema is `mk_content.business`/`organization`. A Madurai page could follow the same pattern.
- **Western listing-only products:** 52 products and the brochure PDFs link to westernequipments.com.

## Gotchas (learned the hard way)

- **`dist/` is rebuilt from scratch on every build** (except `dist/img/`). Anything hand-placed in `dist/` disappears, as the logo preview page once did. Generate everything from `src/`.
- **Every page shares `base.html`.** Changing the header, menu or footer changes all 500+ pages, so check several page types.
- **Hidden elements** need explicit `[hidden] { display: none }` rules when the component sets `display` (see `docs/architecture.md`). Without them, the catalogue filters counted results but never hid cards. That has been fixed.
- **Filter chips sit outside `[data-catalog]`**, in the page header. Query them document-wide.
- **No network at build time.** Never make the build fetch from the internet. Fetch scripts write to `source/`, and the build reads only local files.
- **Large repo.** `source/` and `dist/` hold hundreds of MB of images. Avoid tools that rewrite the whole history. Once, a corrupted object in the local git pack broke checkouts; it was repaired by restoring the blob from GitHub, unpacking the rest and repacking. If git reports `packed object … is corrupt`, recover the object from the remote rather than recloning blindly.
- **`html.escape` captured text** before it reaches a template field that is rendered with `|safe` (spec labels and values, notes).
- **Merging to `main` needs a review.** Claude Code's auto mode blocks merging a PR nobody has reviewed. The owner reviews it, then merges with `gh pr merge <n> --merge`.

- **Building on Windows:** set `PYTHONUTF8=1` (some files are read without an encoding). Paths that feed URLs or image names must use `.as_posix()`; backslashes once renamed every image and dropped a category page.

## The owner's preferences (from working with them)

- Wants a modern, clean, fast UI and asks for things to "keep the design language" when changing content.
- Non-technical about hosting and DNS: give step-by-step instructions with exact field values, and flag upsell popups.
- Wants changes pushed to GitHub when a piece of work is done. Commit messages follow the style of the existing history.
