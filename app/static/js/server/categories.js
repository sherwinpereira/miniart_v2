(() => {
    'use strict';

    function setupSearch() {
        const search = document.getElementById('category-search');
        const table = document.getElementById('categories-table');
        const status = document.getElementById('category-status-filter');
        status?.addEventListener('change', () => status.form.requestSubmit());
        if (!search || !table) return;
        const region = document.getElementById('category-table-region');
        const result = document.getElementById('category-result-count');
        const empty = document.getElementById('category-no-results');
        const rows = [...table.querySelectorAll('[data-category-row]')];

        function filter() {
            const query = search.value.trim().toLowerCase();
            let count = 0;
            rows.forEach(row => {
                const matches = [row.dataset.name, row.dataset.code, row.dataset.slug].some(value => value.includes(query));
                row.hidden = !matches;
                if (matches) count++;
            });
            result.textContent = `Showing ${count} of ${rows.length} categories`;
            region.hidden = count === 0;
            empty.hidden = count !== 0;
        }

        search.addEventListener('input', filter);
        document.getElementById('reset-category-search')?.addEventListener('click', () => {
            search.value = '';
            filter();
            search.focus();
        });
        filter();
    }

    function setupFallbacks() {
        document.querySelectorAll('img[data-category-fallback]').forEach(image => {
            function fallback() {
                const url = image.dataset.categoryFallback;
                if (url && image.getAttribute('src') !== url) image.src = url;
            }
            image.addEventListener('error', fallback);
            if (image.complete && !image.naturalWidth) fallback();
        });
    }

    function setupForm() {
        const form = document.getElementById('category-form');
        if (!form) return;
        const fileInput = document.getElementById('image');
        const urlInput = document.getElementById('image_url');
        const remove = document.getElementById('remove-image');
        const current = document.getElementById('category-current-image');
        const preview = document.getElementById('category-image-preview');
        const previewImage = document.getElementById('imagePreview');
        const filename = document.getElementById('category-preview-filename');
        const feedback = document.getElementById('category-image-error');
        const submit = document.getElementById('submit-category');
        const maxBytes = Number(form.dataset.maxImageSize || 5242880);
        let objectUrl = null;
        let submitted = false;

        function fileError(file) {
            if (!file) return '';
            if (!/\.(jpe?g|png|webp)$/i.test(file.name)) return 'Only JPG, JPEG, PNG and WebP images are allowed.';
            if (!file.size) return 'The selected image is empty.';
            if (file.size > maxBytes) return `The image exceeds the maximum size of ${maxBytes / 1048576} MB.`;
            return '';
        }

        function validate() {
            const file = fileInput.files[0];
            const typedUrl = urlInput.value.trim();
            const count = Number(Boolean(file)) + Number(Boolean(typedUrl)) + Number(Boolean(remove?.checked));
            const errors = [];
            if (fileError(file)) errors.push(fileError(file));
            if (count > 1) errors.push('Choose only one image operation: upload, image URL or removal.');
            if (typedUrl) {
                try {
                    const parsed = new URL(typedUrl);
                    if (parsed.protocol !== 'https:' || !parsed.hostname) throw new Error();
                } catch { errors.push('Enter a valid HTTPS image URL.'); }
            }
            feedback.textContent = errors.join(' ');
            current?.classList.toggle('is-removed', Boolean(remove?.checked));
            fileInput.setAttribute('aria-invalid', String(Boolean(fileError(file) || (file && count > 1))));
            urlInput.setAttribute('aria-invalid', String(Boolean(typedUrl && (count > 1 || errors.some(error => error.includes('HTTPS'))))));
            if (remove) remove.setAttribute('aria-invalid', String(Boolean(remove.checked && count > 1)));
            return errors.length === 0;
        }

        function releasePreview() {
            if (objectUrl) URL.revokeObjectURL(objectUrl);
            objectUrl = null;
        }

        function renderPreview() {
            releasePreview();
            const file = fileInput.files[0];
            preview.hidden = !file;
            const valid = Boolean(file && !fileError(file));
            previewImage.hidden = !valid;
            if (valid) {
                objectUrl = URL.createObjectURL(file);
                previewImage.src = objectUrl;
            } else previewImage.removeAttribute('src');
            filename.textContent = file?.name || '';
            validate();
        }

        fileInput.addEventListener('change', renderPreview);
        urlInput.addEventListener('input', validate);
        remove?.addEventListener('change', validate);
        document.getElementById('clear-category-image').addEventListener('click', () => {
            fileInput.value = '';
            renderPreview();
            fileInput.focus();
        });
        form.addEventListener('submit', event => {
            if (submitted || !validate()) {
                event.preventDefault();
                form.querySelector('[aria-invalid="true"]')?.focus();
                return;
            }
            submitted = true;
            window.setTimeout(() => {
                if (event.defaultPrevented) { submitted = false; return; }
                submit.disabled = true;
                submit.textContent = 'Saving…';
            }, 0);
        });
        const initialLabel = submit.textContent;
        window.addEventListener('pageshow', event => {
            if (event.persisted) {
                submitted = false;
                submit.disabled = false;
                submit.textContent = initialLabel;
                renderPreview();
            }
        });
        window.addEventListener('pagehide', event => { if (!event.persisted) releasePreview(); });
        renderPreview();
    }

    setupSearch();
    setupFallbacks();
    setupForm();
})();
