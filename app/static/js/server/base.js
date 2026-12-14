(() => {
    'use strict';

    const sidebar = document.getElementById('server-sidebar');
    const toggle = document.getElementById('sidebar-toggle');
    const close = document.getElementById('sidebar-close');
    const overlay = document.getElementById('sidebar-overlay');
    const workspace = document.getElementById('workspace');
    const desktop = window.matchMedia('(min-width: 1024px)');
    let drawerOpen = false;

    function syncDrawer(open, restoreFocus = false) {
        drawerOpen = open && !desktop.matches;
        sidebar.classList.toggle('is-open', drawerOpen);
        overlay.hidden = !drawerOpen;
        toggle.setAttribute('aria-expanded', String(drawerOpen));
        sidebar.inert = !desktop.matches && !drawerOpen;
        workspace.inert = drawerOpen;
        document.body.classList.toggle('drawer-open', drawerOpen);
        if (drawerOpen) {
            sidebar.setAttribute('role', 'dialog');
            sidebar.setAttribute('aria-modal', 'true');
            close.focus();
        } else {
            sidebar.removeAttribute('role');
            sidebar.removeAttribute('aria-modal');
            if (restoreFocus && !desktop.matches) toggle.focus();
        }
    }

    if (sidebar && toggle && close && overlay && workspace) {
        syncDrawer(false);
        toggle.addEventListener('click', () => syncDrawer(true));
        close.addEventListener('click', () => syncDrawer(false, true));
        overlay.addEventListener('click', () => syncDrawer(false, true));
        desktop.addEventListener('change', () => syncDrawer(false));
        document.addEventListener('keydown', event => {
            if (!drawerOpen) return;
            if (event.key === 'Escape') {
                event.preventDefault();
                syncDrawer(false, true);
            }
            if (event.key === 'Tab') {
                const targets = [...sidebar.querySelectorAll('a[href], button:not([disabled])')].filter(el => el.getClientRects().length);
                const first = targets[0], last = targets[targets.length - 1];
                if (event.shiftKey && document.activeElement === first) {
                    event.preventDefault(); last.focus();
                } else if (!event.shiftKey && document.activeElement === last) {
                    event.preventDefault(); first.focus();
                }
            }
        });
    }

    const account = document.getElementById('account-menu');
    if (account) {
        document.addEventListener('click', event => {
            if (!account.contains(event.target)) account.open = false;
        });
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && account.open) {
                account.open = false;
                account.querySelector('summary').focus();
            }
        });
    }

    // Preserve existing template markup and filter handlers. Only add scroll containers.
    document.querySelectorAll('.legacy-page table').forEach(table => {
        if (table.parentElement.classList.contains('table-scroll')) return;
        const wrapper = document.createElement('div');
        wrapper.className = 'table-scroll';
        wrapper.tabIndex = 0;
        wrapper.setAttribute('role', 'region');
        wrapper.setAttribute('aria-label', 'Scrollable data table');
        table.before(wrapper);
        wrapper.append(table);
    });

    // Dashboard metric links reuse the existing client-side status filters.
    // Their DOMContentLoaded handlers are registered by the page scripts first.
    document.addEventListener('DOMContentLoaded', () => {
        const status = new URLSearchParams(window.location.search).get('status');
        const filter = document.getElementById('status-filter');
        if (status && filter && [...filter.options].some(option => option.value === status)) {
            filter.value = status;
            filter.dispatchEvent(new Event('change', { bubbles: true }));
        }
    });

    document.querySelectorAll('[data-toast-close]').forEach(button => {
        button.addEventListener('click', () => button.closest('.server-toast').remove());
    });
})();
