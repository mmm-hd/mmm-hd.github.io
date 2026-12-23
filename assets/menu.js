document.addEventListener('DOMContentLoaded', () => {
    // 1. Popups: a button opens and closes them, a click outside or Escape closes them
    function setupPopup(button, popup, openClass) {
        const isOpen = () => popup.classList.contains(openClass);

        function setOpen(open) {
            popup.classList.toggle(openClass, open);
            button.setAttribute('aria-expanded', open);
        }

        button.addEventListener('click', () => setOpen(!isOpen()));

        document.addEventListener('click', (event) => {
            if (isOpen() && !popup.contains(event.target) && !button.contains(event.target)) {
                setOpen(false);
            }
        });

        document.addEventListener('keydown', (event) => {
            if (event.key === 'Escape' && isOpen()) {
                setOpen(false);
                button.focus();
            }
        });

        // Links to a heading stay on the page, so close the popup
        popup.querySelectorAll('a[href^="#"]').forEach(link => {
            link.addEventListener('click', () => setOpen(false));
        });
    }

    setupPopup(document.getElementById('menu-icon'), document.getElementById('nav-links'), 'show-menu');

    const tocToggle = document.getElementById('toc-toggle');
    if (tocToggle) { // Only pages with a table of contents have one
        setupPopup(tocToggle, document.getElementById('toc-nav'), 'active');
    }

    // 2. Email links: assemble the address from its two parts.
    // Only stops simple harvesters, the parts are in the page source.
    document.querySelectorAll('[data-user][data-domain]').forEach(link => {
        const user   = link.getAttribute('data-user');
        const domain = link.getAttribute('data-domain');
        if (user && domain) {
            link.href = "mailto:" + user + "@" + domain;
        }
    });

    // 3. Dynamic Header Height Calculation
    const header = document.querySelector('header');

    function updateHeaderHeight() {
        if (header) {
            // Get the exact height of the header in pixels
            const headerHeight = header.offsetHeight;
            // Write it to a CSS variable named --header-height
            document.documentElement.style.setProperty('--header-height', `${headerHeight}px`);
        }
    }

    // Run on load and whenever the window is resized
    updateHeaderHeight();
    window.addEventListener('resize', updateHeaderHeight);
});
