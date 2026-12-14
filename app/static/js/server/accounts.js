(() => {
    'use strict';
    const list = document.querySelector('[data-staff-list]');
    if (list) {
        const rows = [...list.querySelectorAll('[data-staff-row]')];
        const search = list.querySelector('[data-staff-search]');
        const role = list.querySelector('[data-staff-role]');
        const status = list.querySelector('[data-staff-status]');
        const count = list.querySelector('[data-staff-count]');
        const empty = list.querySelector('[data-staff-empty]');
        const stats = [...document.querySelectorAll('[data-staff-stat]')];
        function apply() {
            const term = search.value.trim().toLocaleLowerCase();
            let visible = 0;
            rows.forEach(row => {
                const match = row.dataset.search.toLocaleLowerCase().includes(term)
                    && (!role?.value || row.dataset.role === role.value)
                    && (!status?.value || row.dataset.status === status.value);
                row.hidden = !match;
                if (match) visible++;
            });
            count.textContent = `Showing ${visible} of ${rows.length} users`;
            if (empty) empty.hidden = visible !== 0;
            const selected = term ? '' : role?.value === 'operator' && !status?.value ? 'operators'
                : !role?.value && status?.value ? status.value : !role?.value && !status?.value ? 'total' : '';
            stats.forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.staffStat === selected)));
        }
        function reset() {
            search.value = '';
            if (role) role.value = '';
            if (status) status.value = '';
        }
        search.addEventListener('input', apply);
        role?.addEventListener('change', apply);
        status?.addEventListener('change', apply);
        list.querySelector('[data-staff-reset]').addEventListener('click', () => { reset(); apply(); search.focus(); });
        stats.forEach(btn => btn.addEventListener('click', () => {
            reset();
            const key = btn.dataset.staffStat;
            if (key === 'operators') role.value = 'operator';
            if (key === 'active' || key === 'inactive') status.value = key;
            apply();
        }));
        apply();
    }

    document.querySelectorAll('[data-password-toggle]').forEach(button => {
        const input = document.getElementById(button.dataset.passwordToggle);
        const showLabel = button.getAttribute('aria-label');
        button.addEventListener('click', () => {
            const show = input.type === 'password';
            input.type = show ? 'text' : 'password';
            button.textContent = show ? 'Hide' : 'Show';
            button.setAttribute('aria-pressed', String(show));
            button.setAttribute('aria-label', show ? showLabel.replace('Show', 'Hide') : showLabel);
        });
    });
    document.querySelectorAll('[data-password-form]').forEach(form => {
        const password = form.elements.new_password || form.elements.password;
        const confirm = form.elements.confirm_password;
        const current = form.elements.current_password;
        const validate = () => {
            confirm.setCustomValidity(confirm.value && password.value !== confirm.value ? 'Passwords do not match.' : '');
            password.setCustomValidity(current?.value && password.value === current.value ? 'Choose a different password.' : '');
        };
        [password, confirm, current].filter(Boolean).forEach(input => {
            input.addEventListener('input', validate);
            input.addEventListener('change', validate);
        });
        // The shared confirmation listener runs on submit capture, so native
        // validation (including these custom validity messages) runs first.
        validate();
    });
})();
