document.addEventListener("DOMContentLoaded", () => {

    initializeCustomizedProductForm();
    initializeCustomizedProductFilters();
    initializeConfirmationForms();

});


// Customized Product form

function initializeCustomizedProductForm() {

    const form = document.getElementById(
        "customized-product-form"
    );

    if (!form) return;

    const imageInput = document.getElementById("images");
    const imagePreview = document.getElementById("image-preview");
    const imageCount = document.getElementById("image-count");
    const imageError = document.getElementById("image-error");

    const statusInput = document.getElementById("status");

    const submitButton = document.getElementById(
        "submit-customized-product"
    );

    const existingImages = Array.from(
        form.querySelectorAll('input[name="remove_images"]')
    );

    const maxImages = Number(form.dataset.maxImages || 5);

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


    // Existing Images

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

            return "An active customized product requires at least one image.";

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


    // Image preview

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


    // Add new Images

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


    // Remove existing Images

    existingImages.forEach(checkbox => {

        checkbox.addEventListener("change", () => {

            updateExistingImages();

            updateImageCount();

            updateImageValidation();

        });

    });


    // Status change

    statusInput.addEventListener("change", () => {

        updateImageValidation();

    });


    // Form submission

    form.addEventListener("submit", event => {

        const validImages = updateImageValidation();

        if (!validImages || !form.checkValidity()) {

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

    if (selectedFiles.length || existingImages.length) {

        updateImageValidation();

    }

}


// Customized product filters

function initializeCustomizedProductFilters() {

    const table = document.getElementById(
        "customized-products-table"
    );

    if (!table) return;

    const searchInput = document.getElementById(
        "customized-product-search"
    );

    const statusFilter = document.getElementById("status-filter");

    const featuredFilter = document.getElementById("featured-filter");

    const noResults = document.getElementById("no-filter-results");

    const rows = Array.from(
        table.querySelectorAll("[data-customized-product-row]")
    );


    function filterCustomizedProducts() {

        const search = searchInput.value.trim().toLowerCase();

        const status = statusFilter.value;

        const featured = featuredFilter.value;

        let visibleCount = 0;

        rows.forEach(row => {

            const matchesSearch =
                row.dataset.name.includes(search) ||
                row.dataset.code.includes(search);

            const matchesStatus =
                !status || row.dataset.status === status;

            const matchesFeatured =
                !featured || row.dataset.featured === featured;

            const visible =
                matchesSearch &&
                matchesStatus &&
                matchesFeatured;

            row.hidden = !visible;

            if (visible) {

                visibleCount++;

            }

        });

        noResults.hidden = visibleCount !== 0;

    }


    searchInput.addEventListener(
        "input",
        filterCustomizedProducts
    );

    statusFilter.addEventListener(
        "change",
        filterCustomizedProducts
    );

    featuredFilter.addEventListener(
        "change",
        filterCustomizedProducts
    );

    // Apply current filter values on initialization
    filterCustomizedProducts();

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
