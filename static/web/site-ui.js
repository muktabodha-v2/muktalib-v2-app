// Hooks that page-specific scripts can set to extend shared behavior.
// Must be set before DOMContentLoaded fires.
window.expandableHooks = {};

document.addEventListener("DOMContentLoaded", function() {

    // === Click delegation for expandable items ===
    document.body.addEventListener("click", function(event) {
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
