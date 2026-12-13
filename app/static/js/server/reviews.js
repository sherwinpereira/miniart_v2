document.addEventListener("DOMContentLoaded", () => {

    initializeReviewFilters();
    initializeConfirmationForms();

});


// Review filters

function initializeReviewFilters() {

    const table = document.getElementById("reviews-table");

    if (!table) return;

    const searchInput = document.getElementById("review-search");

    const statusFilter = document.getElementById("status-filter");

    const ratingFilter = document.getElementById("rating-filter");

    const resetButton = document.getElementById("reset-filters");

    const reviewCount = document.getElementById("review-count");

    const noResults = document.getElementById("no-filter-results");

    const rows = Array.from(
        table.querySelectorAll("[data-review-row]")
    );


    // Filter Reviews

    function filterReviews() {

        const search = searchInput.value.trim().toLowerCase();

        const status = statusFilter.value;

        const rating = ratingFilter.value;

        let visibleCount = 0;

        rows.forEach(row => {

            const matchesSearch =
                row.dataset.code.includes(search) ||
                row.dataset.name.includes(search) ||
                row.dataset.comment.includes(search);

            const matchesStatus =
                !status || row.dataset.status === status;

            const matchesRating =
                !rating || row.dataset.rating === rating;

            const visible =
                matchesSearch &&
                matchesStatus &&
                matchesRating;

            row.hidden = !visible;

            if (visible) {

                visibleCount++;

            }

        });

        noResults.hidden = visibleCount !== 0;

        reviewCount.textContent =
            `Showing ${visibleCount} of ${rows.length} reviews`;

    }


    // Reset filters

    function resetFilters() {

        searchInput.value = "";

        statusFilter.value = "";

        ratingFilter.value = "";

        filterReviews();

    }


    // Filter events

    searchInput.addEventListener(
        "input",
        filterReviews
    );

    statusFilter.addEventListener(
        "change",
        filterReviews
    );

    ratingFilter.addEventListener(
        "change",
        filterReviews
    );

    resetButton.addEventListener(
        "click",
        resetFilters
    );


    // Initialize filters

    filterReviews();

}


// Confirmation forms

function initializeConfirmationForms() {

    const forms = document.querySelectorAll("form[data-confirm]");

    forms.forEach(form => {

        form.addEventListener("submit", event => {

            // Prevent accidental multiple submissions
            if (form.dataset.submitting === "true") {

                event.preventDefault();

                return;

            }

            const message = form.dataset.confirm;

            if (!window.confirm(message)) {

                event.preventDefault();

                return;

            }

            form.dataset.submitting = "true";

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
