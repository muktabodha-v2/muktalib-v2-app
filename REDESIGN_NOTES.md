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

## Still TODO / Open Items
- Chips-style filtering interface — considering replacing sidenav tradition/genre filters
- Test all disclosure triangles and filter functionality on mobile
