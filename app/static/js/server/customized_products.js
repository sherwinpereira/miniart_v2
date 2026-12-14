(() => {
    'use strict';

    function matchesSearch(row, query) {
        return !query || [row.dataset.name, row.dataset.code, row.dataset.slug].some(value => value.includes(query));
    }

    function setupCatalogue() {
        const table = document.getElementById('customized-products-table');
        if (!table) return;
        const search = document.getElementById('customized-product-search');
        const status = document.getElementById('status-filter');
        const featured = document.getElementById('featured-filter');
        const results = document.getElementById('customized-result-count');
        const empty = document.getElementById('no-filter-results');
        const rows = [...table.querySelectorAll('[data-customized-product-row]')];

        function filter() {
            const query = search.value.trim().toLowerCase();
            let count = 0;
            rows.forEach(row => {
                const matches = matchesSearch(row, query)
                    && (!status.value || row.dataset.status === status.value)
                    && (!featured.value || row.dataset.featured === featured.value);
                row.hidden = !matches;
                if (matches) count++;
            });
            results.textContent = `Showing ${count} of ${rows.length} products`;
            table.parentElement.hidden = count === 0;
            empty.hidden = count > 0;
        }

        search.addEventListener('input', filter);
        [status, featured].forEach(control => control.addEventListener('change', filter));
        document.getElementById('reset-customized-filters').addEventListener('click', () => {
            search.value = status.value = featured.value = '';
            const url = new URL(location.href);
            if (url.searchParams.has('status')) {
                url.searchParams.delete('status');
                history.replaceState(history.state, '', url);
            }
            filter();
            search.focus();
        });
        // Honour the Active customized products link from the dashboard.
        const initialStatus = new URLSearchParams(location.search).get('status');
        if (initialStatus && [...status.options].some(option => option.value === initialStatus)) status.value = initialStatus;
        filter();
    }

    function setupArchive() {
        const table = document.getElementById('deleted-customized-products-table');
        if (!table) return;
        const search = document.getElementById('deleted-customized-search');
        const results = document.getElementById('deleted-customized-count');
        const empty = document.getElementById('no-deleted-results');
        const rows = [...table.querySelectorAll('[data-deleted-customized-row]')];

        function filter() {
            const query = search.value.trim().toLowerCase();
            let count = 0;
            rows.forEach(row => {
                const matches = matchesSearch(row, query);
                row.hidden = !matches;
                if (matches) count++;
            });
            results.textContent = `Showing ${count} of ${rows.length} products`;
            table.parentElement.hidden = count === 0;
            empty.hidden = count > 0;
        }

        search.addEventListener('input', filter);
        document.getElementById('reset-deleted-customized-search').addEventListener('click', () => {
            search.value = '';
            filter();
            search.focus();
        });
        filter();
    }

    document.addEventListener('DOMContentLoaded', () => {
        setupCatalogue();
        setupArchive();
    });
})();
