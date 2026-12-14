from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    current_app
)

from flask_login import current_user

from ..utils.cloudinary_utils import (
    upload_images,
    validate_image_files,
    cleanup_unused_images
)

from ..utils.decorators import admin_required, active_user_required

from ..models import CustomizedProducts
from ..utils.audit_utils import get_audit_users, to_ist


customized_products = Blueprint("customized_products", __name__)


# View all customized products
@customized_products.route("/", methods=["GET"])
@active_user_required
def index():
    all_customized_products = CustomizedProducts.get_all()

    return render_template(
        "pages/server/customized_products/index.html",
        customized_products=all_customized_products
    )


# View customized product details
@customized_products.route("/<customized_product_id>", methods=["GET"])
@active_user_required
def view(customized_product_id):

    customized_product = CustomizedProducts.get_by_id(
        customized_product_id
    )

    if not customized_product:
        abort(404)

    if customized_product.is_deleted and not current_user.is_admin:
        abort(404)

    audit_users = get_audit_users(
        customized_product.created_by, customized_product.updated_by
    )

    return render_template(
        "pages/server/customized_products/view.html",
        customized_product=customized_product,
        created_by_user=audit_users.get(str(customized_product.created_by)),
        updated_by_user=audit_users.get(str(customized_product.updated_by)),
        to_ist=to_ist
    )


# Create customized product
@customized_products.route("/create", methods=["GET", "POST"])
@active_user_required
def create():

    if request.method == "POST":

        uploaded_images = []

        try:

            name = request.form.get("name", "").strip()

            description = request.form.get(
                "description", ""
            ).strip()

            status = request.form.get("status", "active")

            is_featured = (
                request.form.get("is_featured") == "on"
            )

            files = request.files.getlist("images")

            # Validate basic customized product details
            if not name:
                raise ValueError(
                    "Customized product name is required."
                )

            if status not in ("active", "inactive"):
                raise ValueError(
                    "Invalid customized product status."
                )

            # Validate image files
            files = validate_image_files(files)

            max_images = current_app.config[
                "MAX_CUSTOMIZED_PRODUCT_IMAGES"
            ]

            if len(files) > max_images:
                raise ValueError(
                    f"A maximum of {max_images} images is allowed."
                )

            if status == "active" and not files:
                raise ValueError(
                    "An active customized product requires "
                    "at least one image."
                )

            # Generate customized product code before uploading images
            customized_product_code = (
                CustomizedProducts.generate_customized_product_code()
            )

            # Upload images to customized product-specific folder
            uploaded_images = upload_images(
                files,
                folder=(
                    f"{current_app.config['CLOUDINARY_ROOT_FOLDER']}"
                    f"/customized_products/{customized_product_code}"
                )
            )

            # Create customized product
            customized_product = CustomizedProducts.create(
                customized_product_code=customized_product_code,
                name=name,
                description=description,
                images=uploaded_images,
                is_featured=is_featured,
                status=status,
                created_by=current_user.id
            )

        except ValueError as error:

            cleanup_unused_images(uploaded_images)

            flash(str(error), "danger")

        except Exception:

            cleanup_unused_images(uploaded_images)

            current_app.logger.exception(
                "Failed to create customized product."
            )

            flash(
                "Failed to create customized product.",
                "danger"
            )

        else:

            flash(
                f"Customized product "
                f"{customized_product.customized_product_code} "
                f"created successfully.",
                "success"
            )

            return redirect(
                url_for("customized_products.index")
            )

    return render_template(
        "pages/server/customized_products/create.html"
    )


# Edit customized product
@customized_products.route("/<customized_product_id>/edit", methods=["GET", "POST"])
@active_user_required
def edit(customized_product_id):

    customized_product = CustomizedProducts.get_by_id(
        customized_product_id
    )

    if not customized_product or customized_product.is_deleted:
        abort(404)

    if request.method == "POST":

        uploaded_images = []

        try:

            name = request.form.get("name", "").strip()

            description = request.form.get(
                "description", ""
            ).strip()

            status = request.form.get(
                "status",
                customized_product.status
            )

            is_featured = (
                request.form.get("is_featured") == "on"
            )

            # Images selected for removal
            remove_image_ids = set(
                request.form.getlist("remove_images")
            )

            # New images
            files = request.files.getlist("images")

            # Validate customized product details
            if not name:
                raise ValueError(
                    "Customized product name is required."
                )

            if status not in ("active", "inactive"):
                raise ValueError(
                    "Invalid customized product status."
                )

            # Validate image removal requests
            existing_image_ids = {
                image["image_public_id"]
                for image in customized_product.images
            }

            if not remove_image_ids.issubset(
                existing_image_ids
            ):
                raise ValueError(
                    "Invalid image removal request."
                )

            # Images to retain
            retained_images = [
                image
                for image in customized_product.images
                if image["image_public_id"]
                not in remove_image_ids
            ]

            # Images to remove
            removed_images = [
                image
                for image in customized_product.images
                if image["image_public_id"]
                in remove_image_ids
            ]

            # Validate new image files
            files = validate_image_files(files)

            final_image_count = (
                len(retained_images) + len(files)
            )

            max_images = current_app.config[
                "MAX_CUSTOMIZED_PRODUCT_IMAGES"
            ]

            if final_image_count > max_images:
                raise ValueError(
                    f"A maximum of {max_images} images is allowed."
                )

            if status == "active" and final_image_count == 0:
                raise ValueError(
                    "An active customized product requires "
                    "at least one image."
                )

            # Upload new images to existing customized product folder
            uploaded_images = upload_images(
                files,
                folder=(
                    f"{current_app.config['CLOUDINARY_ROOT_FOLDER']}"
                    f"/customized_products/"
                    f"{customized_product.customized_product_code}"
                )
            )

            # Combine retained and newly uploaded images
            final_images = (
                retained_images + uploaded_images
            )

            # Update customized product
            updated_customized_product = CustomizedProducts.update(
                customized_product_id=customized_product_id,
                updated_by=current_user.id,
                name=name,
                description=description,
                images=final_images,
                is_featured=is_featured,
                status=status
            )

        except ValueError as error:

            cleanup_unused_images(uploaded_images)

            flash(str(error), "danger")

        except Exception:

            cleanup_unused_images(uploaded_images)

            current_app.logger.exception(
                "Failed to update customized product."
            )

            flash(
                "Failed to update customized product.",
                "danger"
            )

        else:

            # Delete removed images only after successful update
            cleanup_unused_images(removed_images)

            flash(
                f"Customized product "
                f"{updated_customized_product.customized_product_code} "
                f"updated successfully.",
                "success"
            )

            return redirect(
                url_for("customized_products.index")
            )

    return render_template(
        "pages/server/customized_products/edit.html",
        customized_product=customized_product
    )


# Soft delete customized product (Admin only)
@customized_products.route("/<customized_product_id>/delete", methods=["POST"])
@admin_required
def delete(customized_product_id):

    try:

        customized_product = CustomizedProducts.delete(
            customized_product_id=customized_product_id,
            updated_by=current_user.id
        )

        flash(
            f"Customized product "
            f"{customized_product.customized_product_code} "
            f"deleted successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to delete customized product."
        )

        flash(
            "Failed to delete customized product.",
            "danger"
        )

    return redirect(
        url_for("customized_products.index")
    )


# View deleted customized products (Admin only)
@customized_products.route("/deleted", methods=["GET"])
@admin_required
def deleted():

    deleted_customized_products = CustomizedProducts.get_all(
        status="deleted"
    )

    return render_template(
        "pages/server/customized_products/deleted.html",
        customized_products=deleted_customized_products,
        to_ist=to_ist
    )


# Restore deleted customized product (Admin only)
@customized_products.route("/<customized_product_id>/restore", methods=["POST"])
@admin_required
def restore(customized_product_id):

    try:

        customized_product = CustomizedProducts.restore(
            customized_product_id=customized_product_id,
            updated_by=current_user.id
        )

        flash(
            f"Customized product "
            f"{customized_product.customized_product_code} "
            f"restored successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to restore customized product."
        )

        flash(
            "Failed to restore customized product.",
            "danger"
        )

    return redirect(
        url_for("customized_products.deleted")
    )
