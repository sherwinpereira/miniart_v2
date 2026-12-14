from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    abort,
    current_app
)

from flask_login import current_user

from ..models import Reviews
from ..utils.decorators import admin_required, active_user_required
from ..utils.audit_utils import get_audit_users, to_ist


reviews = Blueprint("reviews", __name__)


# View all reviews
@reviews.route("/", methods=["GET"])
@active_user_required
def index():

    all_reviews = Reviews.get_all()

    # Review counts
    review_counts = {
        "total": len(all_reviews),
        "pending": sum(
            review.is_pending for review in all_reviews
        ),
        "published": sum(
            review.is_published for review in all_reviews
        ),
        "hidden": sum(
            review.is_hidden for review in all_reviews
        )
    }

    # Published review rating statistics
    rating_summary = Reviews.get_rating_summary()

    return render_template(
        "pages/server/reviews/index.html",
        reviews=all_reviews,
        review_counts=review_counts,
        rating_summary=rating_summary,
        to_ist=to_ist
    )


# View review details
@reviews.route("/<review_id>", methods=["GET"])
@active_user_required
def view(review_id):

    review = Reviews.get_by_id(review_id)

    if not review:
        abort(404)

    if review.is_deleted and not current_user.is_admin:
        abort(404)

    audit_users = get_audit_users(review.approved_by, review.updated_by)

    return render_template(
        "pages/server/reviews/view.html",
        review=review,
        approved_by_user=audit_users.get(str(review.approved_by)),
        updated_by_user=audit_users.get(str(review.updated_by)),
        to_ist=to_ist
    )


# Publish or republish review
@reviews.route("/<review_id>/publish", methods=["POST"])
@active_user_required
def publish(review_id):

    try:

        review = Reviews.publish(
            review_id=review_id,
            approved_by=current_user.id
        )

        flash(
            f"Review {review.review_code} published successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to publish review."
        )

        flash(
            "Failed to publish review.",
            "danger"
        )

    return redirect(
        url_for("reviews.index")
    )


# Hide review
@reviews.route("/<review_id>/hide", methods=["POST"])
@active_user_required
def hide(review_id):

    try:

        review = Reviews.hide(
            review_id=review_id,
            updated_by=current_user.id
        )

        flash(
            f"Review {review.review_code} hidden successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to hide review."
        )

        flash(
            "Failed to hide review.",
            "danger"
        )

    return redirect(
        url_for("reviews.index")
    )


# Soft delete review (Admin only)
@reviews.route("/<review_id>/delete", methods=["POST"])
@admin_required
def delete(review_id):

    try:

        review = Reviews.delete(
            review_id=review_id,
            updated_by=current_user.id
        )

        flash(
            f"Review {review.review_code} deleted successfully.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to delete review."
        )

        flash(
            "Failed to delete review.",
            "danger"
        )

    return redirect(
        url_for("reviews.index")
    )


# View deleted reviews (Admin only)
@reviews.route("/deleted", methods=["GET"])
@admin_required
def deleted():

    deleted_reviews = Reviews.get_all(
        status="deleted"
    )

    return render_template(
        "pages/server/reviews/deleted.html",
        reviews=deleted_reviews,
        to_ist=to_ist
    )


# Restore deleted review (Admin only)
@reviews.route("/<review_id>/restore", methods=["POST"])
@admin_required
def restore(review_id):

    try:

        review = Reviews.restore(
            review_id=review_id,
            updated_by=current_user.id
        )

        flash(
            f"Review {review.review_code} restored successfully "
            "as pending.",
            "success"
        )

    except ValueError as error:

        flash(str(error), "danger")

    except Exception:

        current_app.logger.exception(
            "Failed to restore review."
        )

        flash(
            "Failed to restore review.",
            "danger"
        )

    return redirect(
        url_for("reviews.deleted")
    )
