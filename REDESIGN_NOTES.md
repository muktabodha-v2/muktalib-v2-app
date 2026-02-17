# Redesign: Visual Alignment with muktabodha.org

Rebased on `double-filtering-and-individual-download`. This branch reskins the Flask app to match the muktabodha.org WordPress site while preserving the same sidebar+content layout and all filtering/download functionality from the base branch.

## Summary of Changes

### New Design System

Replaces the old cream/slate (`#FAF3DD`, `#2F4F4F`, `#DAA520`) palette with colors and typography drawn from muktabodha.org:

| Element | Old | New |
|---------|-----|-----|
| Headings | — | Cormorant Upright 700, green `#05533e` |
| Nav/UI | — | Cabin 600 |
| Body text | `#2F4F4F`, default font | Noto Sans 400, `#252b29` |
| Sidenav bg | `#FAF3DD` | `#f7f4ee` (warm off-white) |
| Header bg | `#2F4F4F` (dark slate) | `#ffffff` with gold bottom border |
| Links | `#4B0082` | `#4B0082` (kept — reads better than green) |
| Hover bg | `#DAA520` (goldenrod) | `rgba(224, 181, 93, 0.25)` (translucent gold) |
| Carets/accents | `#4B0082` | `#e0b568` (gold) |
| Active filter | `#2F4F4F` border, `#EDE7CC` bg | `#05533e` border, gold-tinted bg |
| HR | default | gold `#e0b568` |

All font sizes flattened to `17px` to prevent `em` compounding in nested lists.

### Logo Split

Original `logo.png` split into `logo_left.png` (droplet icon) and `logo_right.png` (text only):
- **Desktop**: `logo_right.png` in header, `logo_left.png` in sidenav top (180px, gold border, links to `/`)
- **Mobile**: full `logo.png` in header (swapped via `.logo-desktop` / `.logo-mobile` classes)
- "Digital Library" subtitle added below header in italic Cormorant Upright

### Mobile Responsive Overhaul

The base branch used a stacked layout (sidenav below header). This branch replaces it with a proper mobile nav:

- **Burger menu**: three-line icon in header top-right, animates to X when open
- **Slide-in sidenav**: slides in from left (`left: -300px` → `left: 0`), overlaid on content
- **Overlay**: semi-transparent backdrop, click to close
- **Auto-close logic**: menu closes for nav links (E-Texts, Download, License) but stays open for filter links (tradition, genre)
- **Floating burger**: appears after scrolling 400px, matching back-to-top button style
- **Back-to-top button**: fixed bottom-right, rounded square with gold caret, fades in after 400px scroll
- **Sidenav logo**: `logo_left.png` at 80px with gold border and rounded corners

### Slide Animations

All disclosure sections now use CSS `max-height` transitions instead of instant `display: none/block`:

- **File item extra-links**: `max-height: 0` → `max-height: 500px`
- **Sidenav expandable sections**: `max-height: 0` → `max-height: 2000px`
- **Description toggle**: full content always in DOM, CSS `max-height: 5.6em` handles visual truncation with a white fade-out gradient at the bottom; JS no longer swaps `innerHTML`
- **Pinned filter slots**: CSS `max-height` transition with `0.3s` delay so the pinned filter appears only after the collapse animation finishes (prevents flicker/duplication)

Required fixes for `max-height` approach:
- `margin: 0` on `.extra-links` to prevent gap from browser default `<ul>` margin
- `-webkit-text-size-adjust: 100%` on body to prevent mobile font autosizing inconsistencies
- `.description-toggle span` given `min-width: 10em` so the gold caret doesn't shift when text changes between "Show full description" / "Hide full description"

### Description State Persistence

Description open/closed state is now persisted in `sessionStorage` so it survives filter changes — previously, changing a filter would collapse the description back to truncated.

### Minor Fixes on Top of Base Branch

- Pinned filter slots use CSS `max-height` transition delay instead of JS-based timing (fixes flicker)
- "Remove Filter" links: wording changed from "Total" to "All", given grey background (`rgba(0, 0, 0, 0.06)`) to visually distinguish from filter choices
- Cross-filter popup: `white-space: normal` and `max-width: 90vw` on mobile to prevent overflow
- `.extra-links li`: `flex-wrap: nowrap` to prevent line items from wrapping awkwardly
- Link underlines in `.main p a`: use `text-decoration` with gold `text-decoration-color` instead of `border-bottom` (sits closer to text)
- Renamed `description-header-row` → `introduction-header-row` and "Description" → "Introduction" in header text

## What Was Tried and Reverted

- **All-white sidenav** (no background color): too bare, brought back warm off-white `#f7f4ee`
- **Green links** (matching muktabodha.org exactly): too glaring on white; purple `#4B0082` reads better
- **Martel Sans** (body font from muktabodha.org): lacked proper glyphs for IAST dot-below diacritics (ṣ, ṭ, ṛ, ṃ, ṇ, ḍ); switched to Noto Sans for full Latin Extended Additional coverage
- **Tooltip above link** (cross-filter hint): blocked the line above; moved to right of link
- **Popup inside `.sidenav`**: clipped by `overflow-y: auto`; moved outside and used `position: fixed`
- **JS-based pinned slot timing**: both "delay all slots" and "delay only collapsing section's slot" caused worse flicker; replaced with CSS `max-height` transition delay

## Files Changed

| File | What |
|------|------|
| `static/web/style.css` | Complete restyle (~570 lines changed) |
| `templates/index.html` | Header restructure, burger/overlay/back-to-top elements, simplified description JS, slide animation JS |
| `templates/components/sidenav.html` | Added logo, "All" wording |
| `static/web/logo_left.png` | New (droplet icon) |
| `static/web/logo_right.png` | New (text-only banner) |
| `VERSION` | Bumped |
