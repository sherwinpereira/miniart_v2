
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

from urllib.parse import urlsplit
from bson import ObjectId
from ..utils.cloudinary_utils import upload_image, delete_image
from ..utils.decorators import admin_required, active_user_required

from ..models import Categories, Products
from ..utils.audit_utils import get_audit_users, to_ist
from ..utils.product_categories import category_ids_from_document, category_membership_query


categories = Blueprint("categories", __name__)


# ----- Helper Function -----
# Validate existing image URL
def validate_image_url(image_url):

    if not image_url:
        return None

    image_url = image_url.strip()
    parsed = urlsplit(image_url)

    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Please provide a valid HTTPS image URL.")

    return image_url


# Count non-deleted products in a single query, including inactive products.
# This matches the category model's existing soft-delete restriction.
def get_product_counts(category_list):
    ids = [ObjectId(category.id) for category in category_list]
    if not ids:
        return {}
    wanted = set(ids)
    counts = {str(category_id): 0 for category_id in ids}
    products = Products.collection().find(
        {**category_membership_query(ids), "status": {"$ne": "deleted"}},
        {"category_id": 1, "category_ids": 1}
    )
    for product in products:
        for category_id in category_ids_from_document(product):
            if category_id in wanted:
                counts[str(category_id)] += 1
    return counts


# ----- Routes -----
# View all categories
@categories.route("/", methods=["GET"])
@active_user_required
def get_categories():
    status = request.args.get("status")

    if status not in (None, "", "active", "inactive"):
        abort(400)

    category_list = Categories.get_all(status=status or None)

    return render_template(
        "pages/server/categories/index.html",
        categories=category_list,
        product_counts=get_product_counts(category_list),
        selected_status=status or ""
    )


# Create category
@categories.route("/create", methods=["GET", "POST"])
@active_user_required
def create_category():
    if request.method == "POST":
        uploaded_image = None
        committed = False
        try:
            name = request.form.get("name", "").strip()
            description = request.form.get("description")
            status = request.form.get("status", "active")

            image_file = request.files.get("image")
            image_url = request.form.get("image_url", "").strip()
            image_public_id = None

            # Validate basic fields before uploading
            if not name:
                raise ValueError("Category name is required.")

            if status not in ("active", "inactive"):
                raise ValueError("Invalid category status.")

            # Prevent conflicting image inputs
            if image_file and image_file.filename and image_url:
                raise ValueError(
                    "Please upload an image or enter an image URL, not both."
                )

            # Upload new image
            if image_file and image_file.filename:

                uploaded_image = upload_image(
                    file=image_file,
                    folder=f"{current_app.config['CLOUDINARY_ROOT_FOLDER']}/categories"
                )

                image_url = uploaded_image["image_url"]
                image_public_id = uploaded_image["image_public_id"]

            else:
                image_url = validate_image_url(image_url)

            # Create category
            Categories.create(
                name=name,
                description=description,
                image_url=image_url,
                image_public_id=image_public_id,
                status=status,
                created_by=current_user.id
            )

            committed = True
            flash("Category created successfully.", "success")

            return redirect(
                url_for("categories.get_categories")
            )

        except ValueError as e:
            flash(str(e), "error")
        finally:
            # Do not leave a new, unreferenced upload after a failed create.
            if uploaded_image and not committed:
                delete_image(uploaded_image["image_public_id"], uploaded_image["image_url"])

    return render_template("pages/server/categories/create.html")


# View individual category
@categories.route("/<category_id>", methods=["GET"])
@active_user_required
def get_category(category_id):
    category = Categories.get_by_id(
        category_id,
        include_deleted=current_user.is_admin
    )

    if not category:
        flash("Category not found.", "error")
        return redirect(url_for("categories.get_categories"))

    audit_users = get_audit_users(category.created_by, category.updated_by)

    return render_template(
        "pages/server/categories/view.html",
        category=category,
        product_count=get_product_counts([category]).get(category.id, 0),
        created_by_user=audit_users.get(str(category.created_by)),
        updated_by_user=audit_users.get(str(category.updated_by)),
        to_ist=to_ist
    )


# Edit category
@categories.route("/<category_id>/edit", methods=["GET", "POST"])
@active_user_required
def edit_category(category_id):
    category = Categories.get_by_id(category_id)

    if not category:
        flash("Category not found.", "error")
        return redirect(url_for("categories.get_categories"))

    if request.method == "POST":
        uploaded_image = None
        committed = False
        try:
            # Get form data
            name = request.form.get("name", "").strip()
            description = request.form.get("description")
            status = request.form.get("status")

            # Get image inputs
            image_file = request.files.get("image")
            new_image_url = request.form.get("image_url", "").strip()
            remove_image = request.form.get("remove_image") == "on"

            # Store old image details for cleanup
            old_image_url = category.image_url
            old_image_public_id = category.image_public_id

            # Retain existing image by default
            image_url = old_image_url
            image_public_id = old_image_public_id

            # Validate category fields
            if not name:
                raise ValueError("Category name is required.")

            if status not in ("active", "inactive"):
                raise ValueError("Invalid category status.")

            # Check if a new image was selected
            has_upload = bool(image_file and image_file.filename)

            # Prevent conflicting image operations
            if sum([
                has_upload,
                bool(new_image_url),
                remove_image
            ]) > 1:
                raise ValueError(
                    "Please select only one image operation."
                )

            # Remove existing image
            if remove_image:

                image_url = None
                image_public_id = None

            # Upload replacement image
            elif has_upload:

                uploaded_image = upload_image(
                    file=image_file,
                    folder=f"{current_app.config['CLOUDINARY_ROOT_FOLDER']}/categories"
                )

                image_url = uploaded_image["image_url"]
                image_public_id = uploaded_image["image_public_id"]

            # Use an existing image URL
            elif new_image_url:

                image_url = validate_image_url(new_image_url)

                # Retain public ID if the URL is unchanged
                if image_url == old_image_url:
                    image_public_id = old_image_public_id
                else:
                    image_public_id = None

            # Update category in MongoDB
            updated_category = Categories.update(
                category_id=category_id,
                updated_by=current_user.id,
                name=name,
                description=description,
                image_url=image_url,
                image_public_id=image_public_id,
                status=status
            )

            if not updated_category:

                flash("Category not found.", "error")

            else:
                committed = True

                # Clean up old image only after successful update
                if (
                    old_image_public_id
                    and old_image_public_id != image_public_id
                    and old_image_url != image_url
                ):

                    delete_image(
                        old_image_public_id,
                        old_image_url
                    )

                flash(
                    "Category updated successfully.",
                    "success"
                )

            return redirect(
                url_for("categories.get_categories")
            )

        except ValueError as e:
            flash(str(e), "error")
        finally:
            # Preserve the existing image if an edit fails, clean up only the new upload.
            if uploaded_image and not committed:
                delete_image(uploaded_image["image_public_id"], uploaded_image["image_url"])

    return render_template(
        "pages/server/categories/edit.html",
        category=category
    )


# Soft delete category (Admin only)
@categories.route("/<category_id>/delete", methods=["POST"])
@admin_required
def delete_category(category_id):
    try:
        deleted = Categories.delete(
            category_id=category_id,
            updated_by=current_user.id
        )

        if deleted:
            flash("Category deleted successfully.", "success")
        else:
            flash(
                "Category not found or already deleted.",
                "error"
            )

    except ValueError as e:
        flash(str(e), "error")

    return redirect(url_for("categories.get_categories"))


# View deleted categories (Admin only)
@categories.route("/deleted", methods=["GET"])
@admin_required
def get_deleted_categories():
    category_list = Categories.get_all(status="deleted")

    return render_template(
        "pages/server/categories/deleted.html",
        categories=category_list,
        to_ist=to_ist
    )


# Restore category (Admin only)
@categories.route("/<category_id>/restore", methods=["POST"])
@admin_required
def restore_category(category_id):
    try:
        restored = Categories.restore(
            category_id=category_id,
            updated_by=current_user.id
        )

        if restored:
            flash("Category restored successfully.", "success")
        else:
            flash("Deleted category not found.", "error")

    except ValueError as e:
        flash(str(e), "error")

    return redirect(
        url_for("categories.get_deleted_categories")
    )
