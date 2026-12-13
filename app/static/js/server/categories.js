// Category Management
document.addEventListener("DOMContentLoaded", function () {

    // Confirm category deletion
    const deleteForms = document.querySelectorAll(
        ".delete-category-form"
    );

    deleteForms.forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const confirmed = window.confirm(
                "Are you sure you want to delete this category?"
            );

            if (!confirmed) {
                event.preventDefault();
            }

        });

    });


    // Confirm category restoration
    const restoreForms = document.querySelectorAll(
        ".restore-category-form"
    );

    restoreForms.forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const confirmed = window.confirm(
                "Are you sure you want to restore this category?"
            );

            if (!confirmed) {
                event.preventDefault();
            }

        });

    });

});


// Category Image Preview
document.addEventListener("DOMContentLoaded", function () {

    const imageInput = document.getElementById("image");
    const imagePreview = document.getElementById("imagePreview");

    if (!imageInput || !imagePreview) {
        return;
    }

    let previewUrl = null;

    imageInput.addEventListener("change", function () {

        // Release previous preview URL
        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
            previewUrl = null;
        }

        const file = this.files[0];

        if (!file) {
            imagePreview.removeAttribute("src");
            imagePreview.hidden = true;
            return;
        }

        const allowedTypes = [
            "image/jpeg",
            "image/png",
            "image/webp"
        ];

        if (!allowedTypes.includes(file.type)) {

            alert("Please select a JPG, PNG or WEBP image.");

            this.value = "";
            imagePreview.removeAttribute("src");
            imagePreview.hidden = true;

            return;
        }

        previewUrl = URL.createObjectURL(file);

        imagePreview.src = previewUrl;
        imagePreview.hidden = false;

    });

});
