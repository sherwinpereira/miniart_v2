(() => {
    'use strict';

    function setupCatalogue() {
        const table = document.getElementById('products-table');
        if (!table) return;
        const search = document.getElementById('product-search');
        const category = document.getElementById('category-filter');
        const status = document.getElementById('status-filter');
        const featured = document.getElementById('featured-filter');
        const result = document.getElementById('product-result-count');
        const empty = document.getElementById('no-filter-results');
        const rows = [...table.querySelectorAll('[data-product-row]')];

        function filter() {
            const query = search.value.trim().toLowerCase();
            let visible = 0;
            for (const row of rows) {
                const matches = (!query || row.dataset.name.includes(query) || row.dataset.code.includes(query)) &&
                    (!category.value || (row.dataset.categories || '').split(',').includes(category.value)) &&
                    (!status.value || row.dataset.status === status.value) &&
                    (!featured.value || row.dataset.featured === featured.value);
                row.hidden = !matches;
                if (matches) visible++;
            }
            result.textContent = `Showing ${visible} of ${rows.length} products`;
            empty.hidden = visible !== 0;
            table.parentElement.hidden = visible === 0;
        }

        search.addEventListener('input', filter);
        [category, status, featured].forEach(control => control.addEventListener('change', filter));
        document.getElementById('reset-product-filters').addEventListener('click', () => {
            search.value = category.value = status.value = featured.value = '';
            // Remove the dashboard status deep link while retaining other URL parameters.
            const url = new URL(location.href);
            if (url.searchParams.has('status')) {
                url.searchParams.delete('status');
                history.replaceState(history.state, '', url);
            }
            filter();
            search.focus();
        });

        const initialStatus = new URLSearchParams(location.search).get('status');
        if (initialStatus && [...status.options].some(option => option.value === initialStatus)) status.value = initialStatus;
        filter();
    }

    function setupDeletedSearch() {
        const table = document.getElementById('deleted-products-table');
        if (!table) return;
        const search = document.getElementById('deleted-product-search');
        const rows = [...table.querySelectorAll('[data-deleted-row]')];
        const result = document.getElementById('deleted-result-count');
        const empty = document.getElementById('no-deleted-results');
        function filter() {
            const query = search.value.trim().toLowerCase();
            let count = 0;
            for (const row of rows) {
                const matches = !query || row.dataset.name.includes(query) || row.dataset.code.includes(query);
                row.hidden = !matches;
                if (matches) count++;
            }
            result.textContent = `Showing ${count} of ${rows.length} products`;
            empty.hidden = count > 0;
            table.parentElement.hidden = count === 0;
        }
        search.addEventListener('input', filter);
        document.getElementById('reset-deleted-search').addEventListener('click', () => {
            search.value = '';
            filter();
            search.focus();
        });
    }

    function setupForm() {
        const form = document.getElementById('product-form') || document.getElementById('customized-product-form');
        if (!form) return;
        const isCustomized = form.id === 'customized-product-form';
        const itemLabel = isCustomized ? 'customized product' : 'product';
        const imageInput = document.getElementById('images');
        const uploadArea = document.getElementById(isCustomized ? 'customized-product-upload-area' : 'product-upload-area');
        const preview = document.getElementById('image-preview');
        const imageCount = document.getElementById('image-count');
        const imageError = document.getElementById('image-error');
        const original = document.getElementById('price');
        const discounted = document.getElementById('discount_price');
        const selling = document.getElementById('selling-price-preview');
        const discountMessage = document.getElementById('discount-preview');
        const status = document.getElementById('status');
        const statusHelp = document.getElementById('status-help');
        const submit = document.getElementById(isCustomized ? 'submit-customized-product' : 'submit-product');
        const removals = [...form.querySelectorAll('input[name="remove_images"]')];
        const maxImages = Number(form.dataset.maxImages || 10);
        const maxBytes = Number(form.dataset.maxImageSize || 5242880);
        const validExtensions = new Set(['jpg','jpeg','png','webp']);
        let files = [];
        let objectUrls = [];
        // DataTransfer enables accumulation, individual removal, and drag-and-drop.
        let canManage = true;
        try { const test = new DataTransfer(); imageInput.files = test.files; }
        catch { canManage = false; }
        if (!canManage) {
            uploadArea.querySelector('p').textContent = 'Choose all new images together.';
        }

        function retainedCount() { return removals.filter(input => !input.checked).length; }
        function totalCount() { return retainedCount() + files.length; }
        function countError() {
            if (totalCount() > maxImages) return `A maximum of ${maxImages} images is allowed.`;
            if (status.value === 'active' && totalCount() === 0) return `An active ${itemLabel} requires at least one image.`;
            return '';
        }
        function fileError(file) {
            const extension = file.name.split('.').pop().toLowerCase();
            if (!validExtensions.has(extension)) return `Unsupported image format: ${file.name}.`;
            if (!file.size) return `${file.name} is empty.`;
            if (file.size > maxBytes) return `${file.name} exceeds ${maxBytes / 1048576} MB.`;
            return '';
        }
        function syncFiles() {
            if (!canManage) return;
            const transfer = new DataTransfer();
            files.forEach(file => transfer.items.add(file));
            imageInput.files = transfer.files;
        }
        function updatePrimary() {
            let hasPrimary = false;
            removals.forEach(input => {
                const tile = input.closest('.existing-image');
                tile.classList.toggle('is-removed', input.checked);
                const primary = tile.querySelector('.image-primary');
                primary.hidden = input.checked || hasPrimary;
                if (!input.checked) hasPrimary = true;
            });
            preview.querySelectorAll('.image-primary').forEach((badge, index) => badge.hidden = hasPrimary || index !== 0);
        }
        function updateImages(errors = [], showCountError = true) {
            imageCount.textContent = `${totalCount()} / ${maxImages} images`;
            const issues = [...errors];
            if (showCountError && countError()) issues.push(countError());
            imageError.textContent = [...new Set(issues)].join(' ');
            updatePrimary();
        }
        function releaseUrls() {
            objectUrls.forEach(url => URL.revokeObjectURL(url));
            objectUrls = [];
        }
        function renderPreviews() {
            releaseUrls();
            preview.replaceChildren();
            files.forEach((file, index) => {
                const tile = document.createElement('div');
                tile.className = 'new-image-preview image-tile';
                const visual = document.createElement('div');
                visual.className = 'image-tile-visual';
                const img = document.createElement('img');
                const url = URL.createObjectURL(file);
                objectUrls.push(url);
                img.src = url;
                img.alt = file.name;
                const badge = document.createElement('span');
                badge.className = 'image-primary';
                badge.textContent = 'Primary';
                badge.hidden = true;
                visual.append(img, badge);
                const filename = document.createElement('p');
                filename.className = 'preview-filename';
                filename.title = file.name;
                filename.textContent = file.name;
                tile.append(visual, filename);
                if (canManage) {
                    const remove = document.createElement('button');
                    remove.type = 'button';
                    remove.className = 'preview-remove';
                    remove.textContent = 'Remove';
                    remove.setAttribute('aria-label', 'Remove ' + file.name);
                    remove.addEventListener('click', () => {
                        files.splice(index, 1);
                        syncFiles();
                        renderPreviews();
                        updateImages();
                    });
                    tile.append(remove);
                }
                preview.append(tile);
            });
            updatePrimary();
        }
        function addImages(incoming) {
            const errors = [];
            if (!canManage) {
                files = [...incoming];
                errors.push(...files.map(fileError).filter(Boolean));
            } else {
                for (const file of incoming) {
                    const error = fileError(file);
                    if (error) { errors.push(error); continue; }
                    if (files.some(existing => existing.name === file.name && existing.size === file.size && existing.lastModified === file.lastModified)) {
                        errors.push(`${file.name} is already selected.`); continue;
                    }
                    if (totalCount() >= maxImages) { errors.push(`A maximum of ${maxImages} images is allowed.`); continue; }
                    files.push(file);
                }
                syncFiles();
            }
            renderPreviews();
            updateImages(errors);
        }

        imageInput.addEventListener('change', () => addImages([...imageInput.files]));
        removals.forEach(input => input.addEventListener('change', () => updateImages()));
        if (canManage) {
            for (const event of ['dragenter','dragover']) uploadArea.addEventListener(event, e => {
                e.preventDefault();
                uploadArea.classList.add('is-dragging');
            });
            uploadArea.addEventListener('dragleave', e => {
                if (!uploadArea.contains(e.relatedTarget)) uploadArea.classList.remove('is-dragging');
            });
            uploadArea.addEventListener('drop', e => {
                e.preventDefault();
                uploadArea.classList.remove('is-dragging');
                addImages([...e.dataTransfer.files]);
            });
        }

        // The database uses Decimal and round-to-even for the displayed discount.
        function discountPercent(price, discount) {
            const p = Math.round(price * 100), d = Math.round(discount * 100);
            if (Number.isSafeInteger(p) && Number.isSafeInteger(d)) {
                const numerator = (BigInt(p) - BigInt(d)) * 100n;
                const denominator = BigInt(p);
                const whole = numerator / denominator;
                const remainder = numerator % denominator;
                return Number(whole + (remainder * 2n > denominator || (remainder * 2n === denominator && whole % 2n !== 0n) ? 1n : 0n));
            }
            return Math.round((price - discount) / price * 100);
        }
        function updatePrice() {
            // Showcase items do not have prices.
            if (isCustomized) return true;
            discounted.setCustomValidity('');
            discountMessage.classList.remove('is-error');
            discountMessage.textContent = '';
            const price = Number(original.value);
            const discount = Number(discounted.value);
            const validPrice = original.value && original.validity.valid && Number.isFinite(price) && price > 0;
            selling.textContent = validPrice ? '₹' + price.toFixed(2) : '—';
            if (!discounted.value) return !!validPrice;
            if (!validPrice) {
                selling.textContent = '—';
                return false;
            }
            if (!Number.isFinite(discount) || discount <= 0 || discount >= price || discounted.validity.stepMismatch) {
                const message = 'Enter a discounted price greater than zero and less than the original price, with at most two decimal places.';
                discounted.setCustomValidity(message);
                discountMessage.textContent = message;
                discountMessage.classList.add('is-error');
                selling.textContent = '—';
                return false;
            }
            selling.textContent = '₹' + discount.toFixed(2);
            discountMessage.textContent = discountPercent(price, discount) + '% off';
            return true;
        }
        function updateStatus() {
            if (isCustomized) {
                statusHelp.textContent = status.value === 'active'
                    ? 'Active customized products are visible in the showcase.'
                    : 'Inactive customized products remain in management but are not active.';
                return;
            }
            statusHelp.textContent = status.value === 'active'
                ? 'Active products appear in the catalogue when at least one assigned category is active.'
                : 'Inactive products are kept in the catalogue manager but are not active.';
        }
        // Checkboxes use one field name; do not require every checkbox.
        const categoryChoices = [...form.querySelectorAll('input[name="category_ids"]')];
        const categoryCount = document.getElementById('category-selection-count');
        function updateCategories() {
            if (!categoryChoices.length) return;
            const selected = categoryChoices.filter(choice => choice.checked).length;
            categoryChoices[0].setCustomValidity(selected ? '' : 'Select at least one category.');
            if (categoryCount) categoryCount.textContent = selected + ' ' + (selected === 1 ? 'category' : 'categories') + ' selected';
        }
        categoryChoices.forEach(choice => choice.addEventListener('change', updateCategories));
        updateCategories();

        if (!isCustomized) {
            original.addEventListener('input', updatePrice);
            discounted.addEventListener('input', updatePrice);
        }
        status.addEventListener('change', () => { updateStatus(); updateImages(); });

        form.addEventListener('submit', event => {
            const errors = files.map(fileError).filter(Boolean);
            const invalidImages = !!countError() || errors.length > 0;
            const validPrice = updatePrice();
            updateImages(errors);
            if (invalidImages || !validPrice || !form.checkValidity()) {
                event.preventDefault();
                if (invalidImages) imageError.scrollIntoView({block:'center',behavior:'smooth'});
                else form.reportValidity();
                return;
            }
            submit.disabled = true;
            submit.textContent = 'Saving…';
        });
        updatePrice();
        updateStatus();
        updateImages([], removals.length > 0);
        const submitLabel = submit.textContent;
        window.addEventListener('pagehide', event => { if (!event.persisted) releaseUrls(); });
        window.addEventListener('pageshow', event => {
            if (event.persisted) {
                submit.disabled = false;
                submit.textContent = submitLabel;
            }
        });
    }

    function setupGallery() {
        const main = document.getElementById('gallery-main-image');
        if (!main) return;
        const open = document.getElementById('gallery-open');
        const thumbnails = [...document.querySelectorAll('[data-gallery-url]')];
        const label = document.getElementById('gallery-image-label');
        const number = document.getElementById('gallery-image-number');
        thumbnails.forEach(button => button.addEventListener('click', () => {
            main.src = button.dataset.galleryUrl;
            main.alt = button.dataset.galleryAlt;
            open.href = button.dataset.galleryUrl;
            const index = Number(button.dataset.galleryIndex);
            label.textContent = index === 1 ? 'Primary image' : 'Image ' + index;
            number.textContent = index + ' / ' + thumbnails.length;
            thumbnails.forEach(item => {
                const selected = item === button;
                item.classList.toggle('is-selected', selected);
                item.setAttribute('aria-pressed', String(selected));
            });
        }));
    }

    function setupFallbackImages() {
        document.querySelectorAll('img[data-fallback]').forEach(img => {
            function useFallback() {
                if (img.getAttribute('src') !== img.dataset.fallback) img.src = img.dataset.fallback;
            }
            img.addEventListener('error', useFallback);
            if (img.complete && !img.naturalWidth) useFallback();
        });
    }

    document.addEventListener('DOMContentLoaded', () => {
        setupCatalogue();
        setupDeletedSearch();
        setupForm();
        setupGallery();
        setupFallbackImages();
    });
})();
