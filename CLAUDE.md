# CLAUDE.md (muktalib-v2-app)

Guidance for Claude Code when working in this repository. See `README.md` for setup/build
details, and the parent `../CLAUDE.md` (outside any git repo, not version-controlled — just
a local index) for how this repo relates to `muktalib-v2-data` and `KSTS_files`.

## Stack

Python 3.11 + Flask 3.1 + Gunicorn, containerized with Docker. No database — metadata lives
in JSON files (loaded from the mounted data repo). Geolocation via `ipinfo.io`.

## Docker / Make Commands

```bash
# Build dev image and run with local data mounted (dev workflow)
make run     # builds Dockerfile.dev, exposes port 5052

# Run an officially tagged image
VERSION=X.Y.Z make run-official   # exposes port 5050

# Build production image
docker build -t muktabodha/mb-v2-app:VERSION .
```

Local data paths default to sibling directories (`../muktalib-v2-data`, `../KSTS_files`).
Override with `LOCAL_DATA_PATH` / `LOCAL_PDF_PATH` / `LOCAL_VIDEO_PATH` env vars.

Local dev without Docker: `./launch.sh` — runs Flask on port 5052 using whatever dummy
data is in `static/data/`.

## Application Structure

- `flask_app.py` — Routes and app entry point
- `utils.py` — Data loading, geolocation, logging helpers (transliteration is no longer
  handled here — see below)
- `templates/index.html` — Main Jinja2 template (sidebar + content layout); also where the
  client-side search/filter/transliteration JS lives (see below)
- `templates/components/sidenav.html` — Filter sidebar component
- `static/web/style.css` — All CSS (redesigned to match muktabodha.org)
- `static/web/logo_left.png` / `logo_right.png` / `logo.png` — Split logo assets
- `static/data/text_data/` — Mount point for `muktalib-v2-data`
- `templates/components/source_scans.html` — The "Source scans:" line of each e-text: own PDFs of
  KSTS and Devakottai volumes (metadata fields `KSTS vols`, `Devakottai vols`) plus links to scans
  held elsewhere (`Source scans`, parsed by `parse_source_scans()` in `utils.py`)
- `static/data/PDFs/KSTS/` — Mount point for `KSTS_files` (`KSTSNNN.pdf`)
- `static/data/PDFs/Devakottai/` — Devakottai series PDFs (`DevakottaiNNN.pdf`), in a folder beside
  `KSTS` on the server. `make run` mounts only `KSTS_files`, so these links are dead locally.
- `static/data/video/` — Mount point for `muktalib-v2-video` (About page video tour,
  `muktabodha-tour.mp4` and optional `muktabodha-tour-poster.jpg`; on the server
  `/home/tyler/muktalib-v2-video`, see `redeploy.sh`). Not in the repo or the image.
- `logging/app.log` — Application log
- `logging/downloads.json` — Structured download stats (JSON array)

## Routes

| Route | Description |
|-------|-------------|
| `GET /` | Main library index page |
| `POST /download` | Generate + serve ZIP bundle for a scheme (`DEV`/`HK`/`IAST`/`VH`) |
| `GET /texts/<scheme>/<catalog_number>` | View single text inline |
| `GET /texts/<scheme>/<catalog_number>/download` | Download single text as attachment |
| `GET /metadata/download/<csv\|json>` | Download full metadata export (with download logging) |
| `GET /static/data/<path>` | Static files incl. KSTS and Devakottai PDFs, served by Flask's built-in `/static` handler (no download logging) |

Bulk data downloads (ZIP bundles, metadata exports) carry `DATA_VERSION` in the filename
(`with_data_version()` in `flask_app.py`); single-text downloads deliberately do not.

ZIP bundles are cached in-memory keyed by `scheme + DATA_VERSION`.

## Frontend / Design

- Sidebar + content layout; no SPA framework — plain HTML/CSS/JS in Jinja2 templates
- Design palette matches muktabodha.org WordPress site: green `#05533e` headings,
  gold `#e0b568` accents, warm off-white `#f7f4ee` sidenav, purple `#4B0082` links
- Fonts: Cormorant Upright (headings), Cabin (nav/UI), Noto Sans (body — chosen for
  full Latin Extended Additional coverage needed for IAST diacritics)
- Mobile: slide-in sidenav with burger menu, floating back-to-top button
- All disclosure sections use CSS `max-height` transitions (no `display:none/block` flicker)
- Description open/closed state persisted in `sessionStorage`

## Transliteration architecture (as of v0.10.0 / PR #33)

Two separate transliteration paths — don't conflate them:

1. **Server-side, pre-baked (unchanged).** `/texts/<scheme>/<catalog_number>` view/download
   routes and the `/download` ZIP bundler read already-transliterated static fragments from
   the data repo's `content/DEV|HK|IAST|VH/` directories via `combine()` in `utils.py`. There
   is no server-side transliteration library anymore — `skrutable` (Python) was removed from
   `requirements.txt`/`requirements.in` in PR #33. If you're looking for where DEV/HK/VH text
   content comes from, it's the data repo, not this app.

2. **Client-side, live (new in PR #33).** The main index page (`templates/index.html`)
   transliterates titles/authors and normalizes search queries in the browser, so the scheme
   selector, search bar, and filter autocomplete all work without a page reload. This is
   powered by `skrutable-js`, loaded from a CDN:
   ```
   <script src="https://cdn.jsdelivr.net/npm/skrutable-js@2.1.4/dist/skrutable.bundle.js"></script>
   ```
   Key functions (all in `templates/index.html`, inline `<script>` near the bottom):
   - `tokenizeTitle(s)` — splits a string into `{kind: 'sanskrit'|'english', text}` tokens on
     `<...>` markers (see below).
   - `transliterateField(s)` / `applyScheme(toScheme)` — re-renders visible titles/authors
     when the scheme selector changes.
   - `queryToIAST(raw)` / `normalizeFieldForSearch(...)` — round-trip a search query or field
     value through IAST so both sides compare in the same representation.
   - Fallback stubs (`window.transliterateField = window.transliterateField || ((s) => s)`
     etc.) exist in case the CDN script hasn't loaded yet when the main inline script runs —
     if the CDN is unreachable, these stay as no-op passthroughs with no user-visible error,
     silently degrading search/scheme-switching to IAST-only. There is currently no SRI
     (`integrity=`) hash on the CDN `<script>` tag.

   This client-side engine only affects the index page's live UI (search, sort, filter,
   scheme selector). It does not touch the actual served text content, which always comes
   from the pre-baked path above.

## `<...>` English-holdout markup

Metadata fields (`Uniform title`, `Author`, etc. in the data repo's `metadata.json`) may
contain `<...>`-wrapped English editorial text that should never be transliterated or
diacritic-reduced — e.g. `"Mṛgendrāgama <with> Vṛtti <by> Bhaṭṭa Nārāyaṇakaṇṭha"`. Handling:

- `tokenizeTitle()` (client-side JS, see above) splits on this markup for
  transliteration/search purposes.
- The `strip_brackets` Jinja filter (`flask_app.py`) strips the `<`/`>` characters for
  display, since they're a data-authoring convention, not user-facing punctuation.
- Search supports typing `<english>` directly in the query box to match holdout text even
  when the active scheme is DEV/HK/VH (see `queryToIAST` and the no-results hint text in
  `templates/index.html`).

## Frontend conventions specific to search/filter (PR #33)

- `window.getCurrentScheme()` is the single source of truth for the active scheme — always
  read from the `#scheme-select` DOM element, never cache it in a module-level variable
  (a prior bug had it desync from a stale global; fixed in commit `75fbb85`).
- The filter builder (Tradition/Genre/Author/Subcollection) builds an in-memory index
  (`filterIndex`) from each `.file-item`'s `data-*` attributes on page load, then filters via
  `activeFilters` (array of `{type, value}`) — no server round-trip.
- Prefer `createElement` + `textContent` over string-concatenated `innerHTML` when rendering
  filter values (author/tradition/genre names) — those values come from data-repo content
  which now legitimately contains `<...>` markup, so unescaped `innerHTML` concatenation is
  a latent risk. `addFilterRow`'s committed-row rendering does this correctly; some other
  spots (autocomplete dropdown, multi-filter description heading) still use `innerHTML` and
  should eventually be brought in line.
