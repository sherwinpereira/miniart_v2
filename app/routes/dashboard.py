from flask import Blueprint, render_template

from ..models import Categories, CustomizedProducts, Products, Reviews
from ..utils.decorators import active_user_required
from ..utils.product_categories import category_ids_from_document


dashboard = Blueprint("dashboard", __name__)


def get_dashboard_data():
    """Read only the fields needed for catalogue and review statistics."""
    statuses = ("active", "inactive")
    # One record counts once in the KPI; each membership counts in its category.
    # Project only category references/status rather than heavy product/image data.
    products = Products.collection().find(
        {"status": {"$in": list(statuses)}},
        {"status": 1, "category_id": 1, "category_ids": 1}
    )

    product_counts = {status: 0 for status in statuses}
    category_counts = {}
    for product in products:
        status = product["status"]
        product_counts[status] += 1
        for category_id in category_ids_from_document(product) or [None]:
            counts = category_counts.setdefault(category_id, {"active": 0, "inactive": 0})
            counts[status] += 1

    # Include empty, non-deleted categories and keep orphan/deleted-category
    # products accounted for instead of silently dropping them from the chart.
    categories = list(Categories.collection().find(
        {"status": {"$in": list(statuses)}},
        {"name": 1, "status": 1},
    ).sort("name", 1))

    breakdown = []
    for category in categories:
        counts = category_counts.pop(category["_id"], {"active": 0, "inactive": 0})
        breakdown.append({
            "name": category["name"],
            "status": category["status"],
            "active": counts["active"],
            "inactive": counts["inactive"],
            "total": counts["active"] + counts["inactive"],
        })

    if category_counts:
        active = sum(row["active"] for row in category_counts.values())
        inactive = sum(row["inactive"] for row in category_counts.values())
        breakdown.append({
            "name": "Missing or deleted category",
            "status": "unavailable",
            "active": active,
            "inactive": inactive,
            "total": active + inactive,
        })

    total = product_counts["active"] + product_counts["inactive"]
    ratio = round(100 * product_counts["active"] / total, 1) if total else 0
    rating = Reviews.get_rating_summary()

    return {
        "total_products": total,
        "active_products": product_counts["active"],
        "inactive_products": product_counts["inactive"],
        "active_categories": sum(category["status"] == "active" for category in categories),
        "active_customized_products": CustomizedProducts.collection().count_documents({"status": "active"}),
        "pending_reviews": Reviews.collection().count_documents({"status": "pending"}),
        "average_rating": rating["average_rating"] if rating["total_reviews"] else None,
        "published_reviews": rating["total_reviews"],
        "active_percentage": ratio,
        "inactive_percentage": round(100 - ratio, 1) if total else 0,
        "category_breakdown": breakdown,
    }


@dashboard.route("/dashboard")
@active_user_required
def index():
    return render_template("pages/server/dashboard.html", stats=get_dashboard_data())
