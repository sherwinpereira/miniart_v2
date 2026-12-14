(() => {
    'use strict';
    const filter = document.getElementById('category-status-filter');
    const list = document.getElementById('category-bars');
    if (!filter || !list) {
        if (filter) filter.disabled = true;
        return;
    }
    const rows = [...list.querySelectorAll('.bar-row')];
    const caption = document.getElementById('category-chart-caption');

    function updateChart() {
        const status = ['active', 'inactive', 'total'].includes(filter.value) ? filter.value : 'total';
        const counts = rows.map(row => Number(row.dataset[status]) || 0);
        const maximum = counts.reduce((max, count) => Math.max(max, count), 0);
        rows.forEach((row, index) => {
            const count = counts[index];
            const percent = maximum ? count * 100 / maximum : 0;
            row.querySelector('.bar-fill').style.setProperty('--bar-width', percent + '%');
            row.querySelector('.bar-count').textContent = String(count);
        });
        const total = counts.reduce((sum, count) => sum + count, 0);
        const description = status === 'total' ? 'category assignments' : status + ' product category assignments';
        caption.textContent = total + ' ' + description + ' · products may be counted in multiple categories; deleted products excluded';
    }
    filter.addEventListener('change', updateChart);
    updateChart();
})();
