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

from ..models import Products, Categories
from ..utils.cloudinary_utils import (
    upload_images,
    validate_image_files,
    cleanup_unused_images
)

from ..utils.decorators import admin_required, active_user_required
from ..utils.audit_utils import get_audit_users, to_ist


products = Blueprint("products", __name__)


# View all products
@products.route("/", methods=["GET"])
@active_user_required
def index():
    all_products = Products.get_all()

    categories = Categories.get_all()

    return render_template(
        "pages/server/products/index.html",
        products=all_products,
        categories=categories
    )


# View product details
@products.route("/<product_id>", methods=["GET"])
@active_user_required
def view(product_id):
    product = Products.get_by_id(product_id)

    if not product:
        abort(404)

    if product.is_deleted and not current_user.is_admin:
        abort(404)

    category_map = {}
    for category_id in product.category_ids:
        category = Categories.get_by_id(
            str(category_id), include_deleted=current_user.is_admin
        )
        if category:
            category_map[category.id] = category

    audit_users = get_audit_users(product.created_by, product.updated_by)

    return render_template(
        "pages/server/products/view.html",
        product=product,
        category_map=category_map,
        created_by_user=audit_users.get(str(product.created_by)),
        updated_by_user=audit_users.get(str(product.updated_by)),
        to_ist=to_ist
    )


# Create product
@products.route("/create", methods=["GET", "POST"])
@active_user_required
def create():
    categories = Categories.get_all(status="active")

    if request.method == "POST":

        uploaded_images = []

        try:

            name = request.form.get("name", "").strip()

            category_ids = request.form.getlist("category_ids")

            description = request.form.get(
                "description", ""
            ).strip()

            price = request.form.get("price")

            discount_price = (
                request.form.get("discount_price") or None
            )

            status = request.form.get("status", "active")

            is_featured = (
                request.form.get("is_featured") == "on"
            )

            files = request.files.getlist("images")

            # Validate basic product details
            if not name:
                raise ValueError("Product name is required.")

            if status not in ("active", "inactive"):
                raise ValueError("Invalid product status.")

            Products.validate_categories(category_ids, require_active=True)

            Products.validate_prices(
                price,
                discount_price
            )

            # Validate image files
            files = validate_image_files(files)

            max_images = current_app.config[
                "MAX_PRODUCT_IMAGES"
            ]

            if len(files) > max_images:
                raise ValueError(
                    f"A maximum of {max_images} images is allowed."
                )

            if status == "active" and not files:
                raise ValueError(
                    "An active product requires at least one image."
                )

            # Generate product code before uploading images
            product_code = Products.generate_product_code()

            # Upload images to product-specific folder
            uploaded_images = upload_images(
                files,
                folder=f"{current_app.config['CLOUDINARY_ROOT_FOLDER']}/products/{product_code}"
            )

            # Create product
            product = Products.create(
                product_code=product_code,
                category_ids=category_ids,
                name=name,
                description=description,
                price=price,
                discount_price=discount_price,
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
                "Failed to create product."
            )

            flash("Failed to create product.", "danger")

        else:

            flash(
                f"Product {product.product_code} created successfully.",
                "success"
            )

            return redirect(
                url_for("products.index")
            )

    return render_template(
        "pages/server/products/create.html",
        categories=categories
    )


# Edit product
@products.route("/<product_id>/edit", methods=["GET", "POST"])
@active_user_required
def edit(product_id):
    product = Products.get_by_id(product_id)

    if not product or product.is_deleted:
        abort(404)

    categories = Categories.get_all(status="active")

    # Keep currently assigned inactive categories available for retention or removal.
    seen = {category.id for category in categories}
    for category_id in product.category_ids:
        if str(category_id) not in seen:
            category = Categories.get_by_id(str(category_id))
            if category:
                categories.append(category)
                seen.add(category.id)

    if request.method == "POST":

        uploaded_images = []

        try:

            name = request.form.get("name", "").strip()

            category_ids = request.form.getlist("category_ids")

            description = request.form.get(
                "description", ""
            ).strip()

            price = request.form.get("price")

            discount_price = (
                request.form.get("discount_price") or None
            )

            status = request.form.get(
                "status",
                product.status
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

            # Validate product details
            if not name:
                raise ValueError("Product name is required.")

            if status not in ("active", "inactive"):
                raise ValueError("Invalid product status.")

            Products.validate_prices(
                price,
                discount_price
            )

            Products.validate_categories(
                category_ids,
                existing_ids=product.category_ids,
                require_active=(status == "active")
            )

            # Validate image removal requests
            existing_image_ids = {
                image["image_public_id"]
                for image in product.images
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
                for image in product.images
                if image["image_public_id"]
                not in remove_image_ids
            ]

            # Images to remove
            removed_images = [
                image
                for image in product.images
                if image["image_public_id"]
                in remove_image_ids
            ]

            # Validate new image files
            files = validate_image_files(files)

            final_image_count = (
                len(retained_images) + len(files)
            )

            max_images = current_app.config[
                "MAX_PRODUCT_IMAGES"
            ]

            if final_image_count > max_images:
                raise ValueError(
                    f"A maximum of {max_images} images is allowed."
                )

            if status == "active" and final_image_count == 0:
                raise ValueError(
                    "An active product requires at least one image."
                )

            # Upload new images to existing product folder
            uploaded_images = upload_images(
                files,
                folder=f"{current_app.config['CLOUDINARY_ROOT_FOLDER']}/products/{product.product_code}"
            )

            # Combine retained and newly uploaded images
            final_images = (
                retained_images + uploaded_images
            )

            # Update product
            updated_product = Products.update(
                product_id=product_id,
                updated_by=current_user.id,
                category_ids=category_ids,
                name=name,
                description=description,
                price=price,
                discount_price=discount_price,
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
                "Failed to update product."
            )

            flash("Failed to update product.", "danger")

        else:

            # Delete removed images only after successful update
            cleanup_unused_images(removed_images)

            flash(
                f"Product {updated_product.product_code} updated successfully.",
                "success"
            )

            return redirect(
                url_for("products.index")
            )

    return render_template(
        "pages/server/products/edit.html",
        product=product,
        categories=categories
    )


# Soft delete product (Admin only)
@products.route("/<product_id>/delete", methods=["POST"])
@admin_required
def delete(product_id):
    try:

        product = Products.delete(
            product_id=product_id,
            updated_by=current_user.id
        )

        flash(
            f"Product {product.product_code} deleted successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to delete product."
        )

        flash("Failed to delete product.", "danger")

    return redirect(
        url_for("products.index")
    )


# View deleted products (Admin only)
@products.route("/deleted", methods=["GET"])
@admin_required
def deleted():
    deleted_products = Products.get_all(
        status="deleted"
    )

    return render_template(
        "pages/server/products/deleted.html",
        products=deleted_products,
        to_ist=to_ist
    )


# Restore deleted product (Admin only)
@products.route("/<product_id>/restore", methods=["POST"])
@admin_required
def restore(product_id):
    try:
        product = Products.restore(
            product_id=product_id,
            updated_by=current_user.id
        )

        flash(
            f"Product {product.product_code} restored successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to restore product."
        )

        flash("Failed to restore product.", "danger")

    return redirect(
        url_for("products.deleted")
    )
