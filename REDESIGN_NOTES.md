# Redesign Session Notes

## Goal
Bring the Flask-based muktalib-v2-app visually in line with the muktabodha.org WordPress site, while keeping the same sidebar+content layout geometry.

## Design System (from muktabodha.org)
- **Fonts**: Cormorant Upright (headings), Cabin (nav/UI), Martel Sans (body) — all via Google Fonts
- **Colors**:
  - Primary green: `#05533e` (headings)
  - Purple: `#4B0082` (links — kept from original, reads better than green-on-white)
  - Gold: `#e0b568` (accents: carets, borders, hr, hover backgrounds)
  - Body text: `#252b29`
  - Sidenav background: `#f7f4ee` (warm off-white)
  - Page background: `#ffffff`
  - Link hover: `#2F4F4F` with `rgba(224, 181, 93, 0.25)` background
- **Font weights**: body 600, headings 700, nav 600

## Changes Made

### CSS (`static/web/style.css`)
- Replaced old cream/slate/indigo palette with muktabodha.org design system
- Google Fonts import for Cormorant Upright, Cormorant SC, Cabin, Martel Sans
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
- Burger button: inline below header, shows "Menu" label, styled with gold border
- Overlay: semi-transparent black backdrop when menu is open
- Header: no left margin, subtitle scales to 1.6rem
- Main: no left margin, tighter padding

## What Was Tried and Reverted
- **Show/hide animation** (max-height transition on extra-links): reverted — didn't work well, plan to retry later
- **Description toggle min-width** (to keep arrow in place): reverted — plan to retry later
- **All-white design** (no sidenav background): too naked, brought back warm off-white
- **Green links** (matching muktabodha.org exactly): too glaring on white, purple reads better

## Still TODO / Open Items
- Burger menu placement still needs refinement (currently inline between header and body)
- Show/hide description animation — want sliding animation, didn't work on first attempt
- Description toggle text width — arrow jumps when text changes between "Show"/"Hide"
- Chips-style filtering interface — considering replacing sidenav tradition/genre filters
- Mobile: burger menu positioning and interaction polish
- Test all disclosure triangles and filter functionality on mobile
