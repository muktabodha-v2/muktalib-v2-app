// Hooks that page-specific scripts can set to extend shared behavior.
// Must be set before DOMContentLoaded fires.
window.expandableHooks = {};

// The "Arrows ( > ) expand for more info." hint. Kept here as the single source
// of truth because the E-Texts hint is re-rendered whenever filters change.
window.DISCLOSURE_HINT_HTML =
    '<em>Arrows</em>&nbsp;(<span class="hint-caret" aria-hidden="true"></span>)&nbsp;<em>expand for more info.</em>';

// Per-scope "Expand All" preference. Only scopes listed here are remembered;
// the What's New hint is deliberately session-local to that section.
const EXPAND_ALL_STORAGE_KEYS = {
    '#e-texts': 'eTextsExpandAll'
};

function setExpandAllState(scopeSelector, expanded) {
    const scope = document.querySelector(scopeSelector);
    if (!scope) return;

    scope.querySelectorAll('.file-item.expandable').forEach(item => {
        item.classList.toggle('open', expanded);
        const details = item.querySelector('.caret-details');
        if (details) details.open = expanded;
        if (expanded && window.expandableHooks.onToggle) {
            // Populates the dynamic traditions/genre rows for newly opened items.
            window.expandableHooks.onToggle(item, null);
        }
    });

    scope.querySelectorAll('.expand-all-link').forEach(link => {
        link.textContent = expanded ? 'Collapse All' : 'Expand All';
        link.dataset.expanded = expanded ? 'true' : 'false';
    });
}
window.setExpandAllState = setExpandAllState;

// Keeps a section's link label honest when items are toggled one at a time.
function syncExpandAllLinks(changedItem) {
    Object.keys(EXPAND_ALL_STORAGE_KEYS).concat(['.whats-new-section']).forEach(scopeSelector => {
        const scope = document.querySelector(scopeSelector);
        if (!scope || !scope.contains(changedItem)) return;

        const items = scope.querySelectorAll('.file-item.expandable');
        if (!items.length) return;
        const allOpen = Array.from(items).every(item => item.classList.contains('open'));

        scope.querySelectorAll('.expand-all-link').forEach(link => {
            link.textContent = allOpen ? 'Collapse All' : 'Expand All';
            link.dataset.expanded = allOpen ? 'true' : 'false';
        });

        const storageKey = EXPAND_ALL_STORAGE_KEYS[scopeSelector];
        if (storageKey) localStorage.setItem(storageKey, allOpen);
    });
}

// Re-applies a remembered "Expand All" choice to freshly rendered items.
function restoreExpandAllState(scopeSelector) {
    const key = EXPAND_ALL_STORAGE_KEYS[scopeSelector];
    if (!key) return;
    if (localStorage.getItem(key) === 'true') setExpandAllState(scopeSelector, true);
}
window.restoreExpandAllState = restoreExpandAllState;

document.addEventListener("DOMContentLoaded", function() {

    // === Click delegation for expandable items ===
    document.body.addEventListener("click", function(event) {
        // "Expand All" / "Collapse All" toggles every item within its own section
        const expandAllLink = event.target.closest(".expand-all-link");
        if (expandAllLink) {
            event.preventDefault();
            const scopeSelector = expandAllLink.dataset.scope;
            const expanded = expandAllLink.dataset.expanded !== 'true';
            setExpandAllState(scopeSelector, expanded);
            const storageKey = EXPAND_ALL_STORAGE_KEYS[scopeSelector];
            if (storageKey) localStorage.setItem(storageKey, expanded);
            return;
        }

        // Clicking "Hide" collapses the description section
        const hideLink = event.target.closest(".description-hide-link");
        if (hideLink) {
            event.preventDefault();
            event.stopPropagation();
            const expandable = document.getElementById('descriptionSection');
            if (expandable) {
                expandable.classList.remove('open');
                if (window.expandableHooks.onToggle) {
                    window.expandableHooks.onToggle(expandable, hideLink);
                }
                expandable.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
            return;
        }

        // Clicking on a partly-obscured collapsed description opens it
        const collapsedContent = event.target.closest("#description-content.description-collapsed");
        if (collapsedContent && !event.target.closest(".file-item .toggle-caret")) {
            if (window.expandableHooks.onCollapsedContentClick) {
                window.expandableHooks.onCollapsedContentClick(collapsedContent);
            }
            return;
        }

        const toggle = event.target.closest(".toggle-caret, .description-toggle, .description-header-toggle");
        if (toggle) {
            // Inside a native <summary>: let the browser handle <details> toggling
            if (toggle.closest('summary')) return;

            event.preventDefault();
            const expandable = toggle.closest(".expandable");

            if (toggle.id === 'more-traditions-link') {
                if (expandable) expandable.classList.add('open');
                toggle.style.display = 'none';
            } else if (expandable) {
                expandable.classList.toggle("open");
                if (window.expandableHooks.onToggle) {
                    window.expandableHooks.onToggle(expandable, toggle);
                }
                syncExpandAllLinks(expandable);
            }
        }
    });

    // === Burger menu ===
    const burger = document.getElementById('burger-menu');
    const sidenav = document.querySelector('.sidenav');
    const overlay = document.getElementById('sidenav-overlay');
    const floatingBurger = document.getElementById('floating-burger');

    if (burger && sidenav && overlay && floatingBurger) {
        function toggleMenu() {
            sidenav.classList.toggle('open');
            burger.classList.toggle('open');
            floatingBurger.classList.toggle('open');
            overlay.classList.toggle('open');
        }

        burger.addEventListener('click', toggleMenu);
        floatingBurger.addEventListener('click', toggleMenu);
        overlay.addEventListener('click', toggleMenu);

        // Auto-close menu when clicking non-filter nav links on mobile
        sidenav.querySelectorAll('a[href^="#"]').forEach(link => {
            if (link.classList.contains('tradition-link') ||
                link.classList.contains('genre-link') ||
                link.id === 'show-all-traditions' ||
                link.id === 'show-all-genres' ||
                link.id === 'more-traditions-link' ||
                link.classList.contains('toggle-caret')) {
                return;
            }
            link.addEventListener('click', function() {
                if (window.innerWidth <= 800 && sidenav.classList.contains('open')) toggleMenu();
            });
        });
        sidenav.querySelectorAll('a[href^="http"]').forEach(link => {
            link.addEventListener('click', function() {
                if (window.innerWidth <= 800 && sidenav.classList.contains('open')) toggleMenu();
            });
        });
    }

    // === Back-to-top button ===
    const backToTop = document.getElementById('back-to-top');
    if (backToTop) {
        window.addEventListener('scroll', function() {
            const visible = window.scrollY > 400;
            backToTop.classList.toggle('visible', visible);
            if (floatingBurger) floatingBurger.classList.toggle('visible', visible);
        });
        backToTop.addEventListener('click', function() {
            window.scrollTo({ top: 0, behavior: 'smooth' });
        });
    }
});
