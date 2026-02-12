# Redesign Session Notes

## Goal
Bring the Flask-based muktalib-v2-app visually in line with the muktabodha.org WordPress site, while keeping the same sidebar+content layout geometry.

## Design System (from muktabodha.org)
- **Fonts**: Cormorant Upright (headings), Cabin (nav/UI), Noto Sans (body) — all via Google Fonts
  - Martel Sans was original body font but lacked proper glyphs for IAST diacritics with dots below (ṣ, ṭ, ṛ, ṃ, ṇ, ḍ); switched to Noto Sans for full Latin Extended Additional coverage
- **Colors**:
  - Primary green: `#05533e` (headings)
  - Purple: `#4B0082` (links — kept from original, reads better than green-on-white)
  - Gold: `#e0b568` (accents: carets, borders, hr, hover backgrounds)
  - Body text: `#252b29`
  - Sidenav background: `#f7f4ee` (warm off-white)
  - Page background: `#ffffff`
  - Link hover: `#2F4F4F` with `rgba(224, 181, 93, 0.25)` background
- **Font weights**: body 400, headings 700, nav 600

## Changes Made

### CSS (`static/web/style.css`)
- Replaced old cream/slate/indigo palette with muktabodha.org design system
- Google Fonts import for Cormorant Upright, Cormorant SC, Cabin, Noto Sans (previously Martel Sans)
- All font sizes set to flat `17px` (no relative `em` compounding in nested lists)
- Headings: Cormorant Upright, 2rem, weight 700, green `#05533e`
- Sidebar: white border replaced with gold `#e0b568`, warm background `#f7f4ee`
- Carets/disclosure arrows: gold `#e0b568`
- Links: purple `#4B0082`, hover to dark slate `#2F4F4F`
- Link underlines in paragraphs: `text-decoration: underline` with `text-decoration-color: #e0b568` (not border-bottom, which sits too far from text)
- HR: gold `#e0b568`
- Header spacing tightened: `padding: 10px 15px 5px`
- Main content top padding reduced: `15px 40px 40px`
- h2 margin-top reduced from 2rem to 1rem

### Logo Split
- Original `logo.png` split manually into `logo_left.png` (droplet icon) and `logo_right.png` (text)
- `logo_left.png` → sidenav top (180px wide, centered, links to `/`)
- `logo_right.png` → header banner
- "Digital Library" subtitle added below banner in italic Cormorant Upright

### HTML (`templates/index.html`)
- Header now uses `logo_right.png` instead of full `logo.png`
- Added `<h1 class="header-subtitle">Digital Library</h1>` in header
- Added burger menu button between header and main content (not fixed/overlapping)
- Added sidenav overlay for mobile
- Burger JS: toggles sidenav open/closed
- Auto-close logic: closes menu for nav links (E-Texts, Cumulative Download, License, etc.) but stays open for filter links (tradition, genre)

### Sidenav (`templates/components/sidenav.html`)
- Added `<a href="/" class="sidenav-logo">` with `logo_left.png` at top of sidenav
- Sidenav padding-top reduced from 200px to 20px (logo fills the space)

### Mobile / Responsive (`@media max-width: 800px`)
- Sidenav: hidden off-screen left (`left: -300px`), slides in on burger tap
- Burger button: clean three-line hamburger icon in header top-right (dark green `#05533e`), animates to X when open
- Header: flex row with full `logo.png` on left, burger on right; `logo_right.png` (text-only) on desktop
- Overlay: semi-transparent black backdrop when menu is open
- Subtitle scales to 1.6rem
- Main: no left margin, tighter padding
- Sidenav logo (`logo_left.png`): 80px with gold border, rounded corners, white background
- Back-to-top button: fixed bottom-right, rounded square, gold caret pointing up, fades in after 400px scroll

### Slide Animations
- All disclosure sections (file item extra-links, sidenav expandable sections, description toggle) now use `max-height` transitions instead of instant `display: none/block`
- Required `margin: 0` on `.extra-links` to prevent gap from browser default `<ul>` margin (visible with `max-height: 0; overflow: hidden` but not with `display: none`)
- Required `-webkit-text-size-adjust: 100%` on body to prevent mobile browser font autosizing from inconsistently boosting text in blocks with hidden content
- Description toggle: JS no longer swaps innerHTML; full content always in DOM, CSS `max-height: 5.6em` handles visual truncation

### Description Toggle Arrow Fix
- `.description-toggle span` given `min-width: 10em` so the gold caret stays fixed when text changes between "Show full description" / "Hide full description"

## What Was Tried and Reverted
- **All-white design** (no sidenav background): too naked, brought back warm off-white
- **Green links** (matching muktabodha.org exactly): too glaring on white, purple reads better
- **Martel Sans** (body font): lacked proper glyphs for IAST dot-below diacritics (ṣ, ṭ, ṛ, ṃ); switched to Noto Sans

### Cross-Filter UX Overhaul (`fix-double-filtering` branch, merged into redesign)

**Problem**: Users could accidentally cross-filter (tradition + genre simultaneously) without realizing it, leading to confusion about library size.

**Single-filter default**: Left-clicking a filter of a different type **replaces** the current filter. No accidental cross-filtering.

**Active filter visual cue**: Selected filter gets a green top-border bar (`#05533e`) + gold-tinted background (`rgba(224, 181, 93, 0.15)`). Remains visible via "pinned filter slot" even when its sidenav section is collapsed.

**Cross-filter opt-in (desktop)**: Right-click (or Cmd/Ctrl+click) a filter link when another type is active → popup appears to the right offering to apply both. Tooltip on hover explains "Right-click to cross-filter by {type}".

**Cross-filter opt-in (mobile)**: Long-press (500ms) shows the same popup centered below the link. Required `window.getSelection().removeAllRanges()` and `contextmenu` preventDefault to suppress Chrome's native behaviors during long-press.

**Cross-filter header**: `E-Texts: X (tradCount) × Y (genreCount) ⇒ N items` — uses multiplication sign and double arrow to show the intersection math.

**Description pill toggle**: When both filters active, a pill-style toggle (`desc-type-pills`) appears beside the "Description:" header, letting the user switch between tradition and genre descriptions. Pills use the design system green for active state, white for inactive.

**Pinned filter slots**: When a sidenav filter section is collapsed but has an active filter, the selected filter remains visible below the collapsed header. Uses CSS `max-height` transition with a `0.3s` delay to appear only after the collapse animation finishes, preventing flicker/duplication. Clicking the pinned filter re-opens its section.

**"Remove Filter" links**: `(Remove Filter, All N)` with grey background (`rgba(0, 0, 0, 0.06)`) to distinguish from filter choices.

**Popup/tooltip positioning**: Both use `position: fixed` and are appended to `document.body` (popup is outside `.sidenav` in HTML) to avoid being clipped by the sidenav's `overflow-y: auto`.

**Mobile touch handling**: `longPressFired` flag with careful reset logic — reset at `touchstart`, `setTimeout` reset at `touchend` — to prevent post-cross-filter click deadlock. `touchend` calls `preventDefault()` only when long-press fired.

#### What Was Tried and Reverted (Cross-Filter)
- **Tooltip above link**: Blocked the line above; moved to right of link instead
- **Popup inside `.sidenav`**: Clipped by `overflow-y: auto` on 280px width; moved outside and used `position: fixed`
- **Delay-based pinned slot timing**: Both "delay all slots" and "delay only collapsing section's slot" caused worse flicker; replaced with CSS `max-height` transition delay
- **Martel Sans body font** (already noted above): lacked IAST diacritics

## Still TODO / Open Items
- Test pinned filter flicker fix across browsers
- Test all disclosure triangles and filter functionality on mobile
