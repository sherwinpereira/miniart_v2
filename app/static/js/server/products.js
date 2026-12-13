document.addEventListener("DOMContentLoaded", () => {

    initializeProductForm();
    initializeProductFilters();
    initializeConfirmationForms();

});


// Product form

function initializeProductForm() {

    const form = document.getElementById("product-form");

    if (!form) return;

    const imageInput = document.getElementById("images");
    const imagePreview = document.getElementById("image-preview");
    const imageCount = document.getElementById("image-count");
    const imageError = document.getElementById("image-error");

    const priceInput = document.getElementById("price");
    const discountInput = document.getElementById("discount_price");
    const discountPreview = document.getElementById("discount-preview");

    const statusInput = document.getElementById("status");
    const submitButton = document.getElementById("submit-product");

    const existingImages = Array.from(
        form.querySelectorAll('input[name="remove_images"]')
    );

    const maxImages = Number(form.dataset.maxImages || 10);

    const maxImageSize = Number(
        form.dataset.maxImageSize || 5242880
    );

    const allowedExtensions = [
        "jpg",
        "jpeg",
        "png",
        "webp"
    ];

    let selectedFiles = [];
    let previewUrls = [];


    // Existing images

    function getRetainedImageCount() {

        return existingImages.filter(
            checkbox => !checkbox.checked
        ).length;

    }


    function getTotalImageCount() {

        return getRetainedImageCount() + selectedFiles.length;

    }


    function updateExistingImages() {

        existingImages.forEach(checkbox => {

            const container = checkbox.closest(".existing-image");

            if (!container) return;

            container.style.opacity = checkbox.checked
                ? "0.4"
                : "1";

        });

    }


    // Image count

    function updateImageCount() {

        imageCount.textContent =
            `${getTotalImageCount()} / ${maxImages} images selected`;

    }


    // Image validation

    function validateFile(file) {

        const extension = file.name
            .split(".")
            .pop()
            .toLowerCase();

        if (!allowedExtensions.includes(extension)) {

            return `Unsupported image format: ${file.name}`;

        }

        if (file.size === 0) {

            return `${file.name} is empty.`;

        }

        if (file.size > maxImageSize) {

            const sizeInMB = maxImageSize / (1024 * 1024);

            return `${file.name} exceeds ${sizeInMB} MB.`;

        }

        return null;

    }


    function validateImageCount() {

        const total = getTotalImageCount();

        if (total > maxImages) {

            return `A maximum of ${maxImages} images is allowed.`;

        }

        if (statusInput.value === "active" && total === 0) {

            return "An active product requires at least one image.";

        }

        return null;

    }


    function updateImageValidation() {

        const error = validateImageCount();

        imageError.textContent = error || "";

        return !error;

    }


    // Synchronize file input

    function synchronizeFiles() {

        const dataTransfer = new DataTransfer();

        selectedFiles.forEach(file => {

            dataTransfer.items.add(file);

        });

        imageInput.files = dataTransfer.files;

    }


    // Image previews

    function renderImagePreviews() {

        // Release previous preview URLs
        previewUrls.forEach(url => {

            URL.revokeObjectURL(url);

        });

        previewUrls = [];

        imagePreview.replaceChildren();

        selectedFiles.forEach((file, index) => {

            const container = document.createElement("div");

            container.className = "new-image-preview";

            const image = document.createElement("img");

            const previewUrl = URL.createObjectURL(file);

            previewUrls.push(previewUrl);

            image.src = previewUrl;
            image.alt = file.name;
            image.width = 150;

            const filename = document.createElement("p");

            filename.textContent = file.name;

            const removeButton = document.createElement("button");

            removeButton.type = "button";
            removeButton.textContent = "Remove";

            removeButton.addEventListener("click", () => {

                selectedFiles.splice(index, 1);

                synchronizeFiles();

                renderImagePreviews();

                updateImageCount();

                updateImageValidation();

            });

            container.append(
                image,
                filename,
                removeButton
            );

            imagePreview.appendChild(container);

        });

    }


    // Add new images

    imageInput.addEventListener("change", () => {

        const newFiles = Array.from(imageInput.files);

        const errors = [];

        newFiles.forEach(file => {

            const validationError = validateFile(file);

            if (validationError) {

                errors.push(validationError);

                return;

            }

            // Prevent accidental repeated file selection
            const duplicate = selectedFiles.some(existingFile => {

                return (
                    existingFile.name === file.name &&
                    existingFile.size === file.size &&
                    existingFile.lastModified === file.lastModified
                );

            });

            if (duplicate) {

                errors.push(`${file.name} is already selected.`);

                return;

            }

            if (getTotalImageCount() >= maxImages) {

                errors.push(
                    `A maximum of ${maxImages} images is allowed.`
                );

                return;

            }

            selectedFiles.push(file);

        });

        synchronizeFiles();

        renderImagePreviews();

        updateImageCount();

        const countError = validateImageCount();

        if (countError) {

            errors.push(countError);

        }

        imageError.textContent = [...new Set(errors)].join(" ");

    });


    // Remove existing images

    existingImages.forEach(checkbox => {

        checkbox.addEventListener("change", () => {

            updateExistingImages();

            updateImageCount();

            updateImageValidation();

        });

    });


    // Discount validation

    function validateDiscount() {

        discountInput.setCustomValidity("");

        discountPreview.textContent = "";

        if (!discountInput.value) {

            return true;

        }

        const price = Number(priceInput.value);

        const discount = Number(discountInput.value);

        if (!Number.isFinite(price) || price <= 0) {

            return false;

        }

        if (
            !Number.isFinite(discount) ||
            discount <= 0 ||
            discount >= price
        ) {

            const message =
                "Discount price must be greater than zero and less than the original price.";

            discountInput.setCustomValidity(message);

            discountPreview.textContent = message;

            return false;

        }

        const percentage = Math.round(
            ((price - discount) / price) * 100
        );

        discountPreview.textContent =
            `${percentage}% OFF — Selling price: ₹${discount.toFixed(2)}`;

        return true;

    }


    priceInput.addEventListener("input", validateDiscount);

    discountInput.addEventListener("input", validateDiscount);


    // Status change

    statusInput.addEventListener("change", () => {

        updateImageValidation();

    });


    // Form submission

    form.addEventListener("submit", event => {

        const validImages = updateImageValidation();

        const validDiscount = validateDiscount();

        if (!validImages || !validDiscount || !form.checkValidity()) {

            event.preventDefault();

            form.reportValidity();

            if (!validImages) {

                imageError.scrollIntoView({
                    behavior: "smooth",
                    block: "center"
                });

            }

            return;

        }

        // Prevent accidental multiple submissions
        submitButton.disabled = true;

        submitButton.textContent = "Saving...";

    });


    // Initialize form

    updateExistingImages();

    updateImageCount();

    validateDiscount();

    if (selectedFiles.length || existingImages.length) {

        updateImageValidation();

    }

}


// Product filters

function initializeProductFilters() {

    const table = document.getElementById("products-table");

    if (!table) return;

    const searchInput = document.getElementById("product-search");

    const categoryFilter = document.getElementById("category-filter");

    const statusFilter = document.getElementById("status-filter");

    const featuredFilter = document.getElementById("featured-filter");

    const noResults = document.getElementById("no-filter-results");

    const rows = Array.from(
        table.querySelectorAll("[data-product-row]")
    );


    function filterProducts() {

        const search = searchInput.value.trim().toLowerCase();

        const category = categoryFilter.value;

        const status = statusFilter.value;

        const featured = featuredFilter.value;

        let visibleCount = 0;

        rows.forEach(row => {

            const matchesSearch =
                row.dataset.name.includes(search) ||
                row.dataset.code.includes(search);

            const matchesCategory =
                !category || row.dataset.category === category;

            const matchesStatus =
                !status || row.dataset.status === status;

            const matchesFeatured =
                !featured || row.dataset.featured === featured;

            const visible =
                matchesSearch &&
                matchesCategory &&
                matchesStatus &&
                matchesFeatured;

            row.hidden = !visible;

            if (visible) {

                visibleCount++;

            }

        });

        noResults.hidden = visibleCount !== 0;

    }


    searchInput.addEventListener("input", filterProducts);

    categoryFilter.addEventListener("change", filterProducts);

    statusFilter.addEventListener("change", filterProducts);

    featuredFilter.addEventListener("change", filterProducts);

}


// Confirmation forms

function initializeConfirmationForms() {

    const forms = document.querySelectorAll("form[data-confirm]");

    forms.forEach(form => {

        form.addEventListener("submit", event => {

            const message = form.dataset.confirm;

            if (!window.confirm(message)) {

                event.preventDefault();

                return;

            }

            const submitButton = form.querySelector(
                'button[type="submit"]'
            );

            if (submitButton) {

                submitButton.disabled = true;

                submitButton.textContent = "Processing...";

            }

        });

    });

}