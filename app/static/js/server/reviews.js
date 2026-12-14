(() => {
    'use strict';

    function matchesSearch(row, query) {
        return !query || [row.dataset.code, row.dataset.name, row.dataset.comment].some(value => value.includes(query));
    }

    function setupReviews() {
        const table = document.getElementById('reviews-table');
        if (!table) return;
        const search = document.getElementById('review-search');
        const status = document.getElementById('status-filter');
        const rating = document.getElementById('rating-filter');
        const count = document.getElementById('review-count');
        const empty = document.getElementById('no-filter-results');
        const rows = [...table.querySelectorAll('[data-review-row]')];
        const statusLinks = [...document.querySelectorAll('[data-review-status]')];

        function filter() {
            const query = search.value.trim().toLowerCase();
            let visible = 0;
            rows.forEach(row => {
                const matches = matchesSearch(row, query)
                    && (!status.value || row.dataset.status === status.value)
                    && (!rating.value || row.dataset.rating === rating.value);
                row.hidden = !matches;
                if (matches) visible++;
            });
            table.parentElement.hidden = visible === 0;
            empty.hidden = visible !== 0;
            count.textContent = `Showing ${visible} of ${rows.length} reviews`;
            statusLinks.forEach(link => {
                if (link.dataset.reviewStatus === status.value) link.setAttribute('aria-current', 'true');
                else link.removeAttribute('aria-current');
            });
        }

        function updateStatusUrl() {
            const url = new URL(location.href);
            if (status.value) url.searchParams.set('status', status.value);
            else url.searchParams.delete('status');
            history.replaceState(history.state, '', url);
        }

        search.addEventListener('input', filter);
        rating.addEventListener('change', filter);
        status.addEventListener('change', () => { updateStatusUrl(); filter(); });
        document.getElementById('reset-filters').addEventListener('click', () => {
            search.value = status.value = rating.value = '';
            updateStatusUrl();
            filter();
            search.focus();
        });
        // Retain ordinary navigation for modifier clicks, but apply status shortcuts
        // immediately when the review list is on screen.
        statusLinks.forEach(link => link.addEventListener('click', event => {
            if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.button !== 0) return;
            event.preventDefault();
            status.value = link.dataset.reviewStatus;
            search.value = rating.value = '';
            updateStatusUrl();
            filter();
        }));
        const initialStatus = new URLSearchParams(location.search).get('status');
        if (initialStatus && [...status.options].some(option => option.value === initialStatus)) status.value = initialStatus;
        filter();
    }

    function setupArchive() {
        const table = document.getElementById('deleted-reviews-table');
        if (!table) return;
        const search = document.getElementById('deleted-review-search');
        const count = document.getElementById('deleted-review-count');
        const empty = document.getElementById('no-deleted-results');
        const rows = [...table.querySelectorAll('[data-deleted-review-row]')];

        function filter() {
            const query = search.value.trim().toLowerCase();
            let visible = 0;
            rows.forEach(row => {
                const matches = matchesSearch(row, query);
                row.hidden = !matches;
                if (matches) visible++;
            });
            table.parentElement.hidden = visible === 0;
            empty.hidden = visible !== 0;
            count.textContent = `Showing ${visible} of ${rows.length} reviews`;
        }

        search.addEventListener('input', filter);
        document.getElementById('reset-deleted-review-search').addEventListener('click', () => {
            search.value = '';
            filter();
            search.focus();
        });
        filter();
    }

    document.addEventListener('DOMContentLoaded', () => {
        setupReviews();
        setupArchive();
    });
})();
