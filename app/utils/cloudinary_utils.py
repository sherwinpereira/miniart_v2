import cloudinary.uploader
from cloudinary.exceptions import Error
from flask import current_app
from pathlib import Path
from .. import get_db



# Validate uploaded image files
def validate_image_files(files):

    valid_files = []

    allowed_extensions = current_app.config[
        "ALLOWED_IMAGE_EXTENSIONS"
    ]

    max_size = current_app.config["MAX_IMAGE_SIZE"]

    for file in files:

        if not file or not file.filename:
            continue

        # Validate image extension
        extension = Path(file.filename).suffix.lower()

        if extension not in allowed_extensions:
            raise ValueError(
                f"Unsupported image format: {file.filename}. "
                "Only JPG, JPEG, PNG and WEBP images are allowed."
            )

        # Validate image size
        file.stream.seek(0, 2)
        file_size = file.stream.tell()
        file.stream.seek(0)

        if file_size == 0:
            raise ValueError(
                f"{file.filename} is an empty image file."
            )

        if file_size > max_size:
            raise ValueError(
                f"{file.filename} exceeds the maximum image size."
            )

        valid_files.append(file)

    return valid_files


# Upload image
def upload_image(file, folder):

    # Validate image
    valid_files = validate_image_files([file])

    if not valid_files:
        raise ValueError("No image selected.")

    file = valid_files[0]

    try:

        result = cloudinary.uploader.upload(
            file,
            folder=folder,
            resource_type="image",
            allowed_formats=["jpg", "jpeg", "png", "webp"],
            unique_filename=True,
            use_filename=False,
            overwrite=False
        )

        return {
            "image_url": result["secure_url"],
            "image_public_id": result["public_id"]
        }

    except Error as e:

        raise ValueError(
            "Failed to upload image to Cloudinary."
        ) from e


# Check image references
def is_image_referenced(image_public_id, image_url=None):

    db = get_db()

    # Collections and their respective image field paths
    collections = {
        "categories": "",
        "products": "images.",
        "customized_products": "images."
    }

    for collection_name, prefix in collections.items():

        conditions = []

        if image_public_id:
            conditions.append({
                f"{prefix}image_public_id": image_public_id
            })

        if image_url:
            conditions.append({
                f"{prefix}image_url": image_url
            })

        if not conditions:
            return False

        reference = db[collection_name].find_one(
            {"$or": conditions},
            {"_id": 1}
        )

        if reference:
            return True

    return False


# Delete unused image
def delete_image(image_public_id, image_url=None):

    # Do not delete manually linked or unidentified images
    if not image_public_id:
        return False

    try:

        # Check whether the image is still referenced
        if is_image_referenced(image_public_id, image_url):

            current_app.logger.info(
                "Image retained because it is still referenced: %s",
                image_public_id
            )

            return False

        # Delete image from Cloudinary
        result = cloudinary.uploader.destroy(
            image_public_id,
            resource_type="image",
            invalidate=True
        )

        if result.get("result") in ("ok", "not found"):

            current_app.logger.info(
                "Image cleanup completed: %s",
                image_public_id
            )

            return True

        current_app.logger.warning(
            "Unexpected Cloudinary deletion result: %s",
            result
        )

        return False

    except Exception:

        current_app.logger.exception(
            "Failed to clean up Cloudinary image: %s",
            image_public_id
        )

        return False


# Clean up multiple unused images
def cleanup_unused_images(images):

    for image in images:

        image_public_id = image.get("image_public_id")
        image_url = image.get("image_url")

        if not image_public_id:
            continue

        delete_image(
            image_public_id=image_public_id,
            image_url=image_url
        )


# Upload multiple images
def upload_images(files, folder):

    # Validate all images before uploading
    valid_files = validate_image_files(files)

    uploaded_images = []

    try:

        for file in valid_files:

            image = upload_image(
                file=file,
                folder=folder
            )

            uploaded_images.append(image)

        return uploaded_images

    except Exception:

        # Roll back successfully uploaded images
        cleanup_unused_images(uploaded_images)

        raise
