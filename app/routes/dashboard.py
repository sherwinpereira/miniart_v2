from flask import Blueprint, render_template

from ..models import Categories, CustomizedProducts, Products, Reviews
from ..utils.decorators import active_user_required


dashboard = Blueprint("dashboard", __name__)


def get_dashboard_data():
    """Read catalogue and review statistics without loading every product."""
    statuses = ("active", "inactive")
    # One aggregation supplies both the total and both chart datasets.
    # Grouping by ObjectId also avoids conflating categories with similar names.
    grouped = Products.collection().aggregate([
        {"$match": {"status": {"$in": list(statuses)}}},
        {"$group": {
            "_id": {"category_id": "$category_id", "status": "$status"},
            "count": {"$sum": 1},
        }},
    ])

    product_counts = {status: 0 for status in statuses}
    category_counts = {}
    for row in grouped:
        category_id = row["_id"].get("category_id")
        status = row["_id"]["status"]
        count = row["count"]
        product_counts[status] += count
        counts = category_counts.setdefault(category_id, {"active": 0, "inactive": 0})
        counts[status] += count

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
