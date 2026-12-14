"""Shared product-category membership rules, including the V2 scalar transition."""

from bson import ObjectId


def category_ids_from_document(document):
    """Canonical array wins; read an older scalar only when the array is absent."""
    raw = document.get("category_ids", [document.get("category_id")])
    if not isinstance(raw, list):
        return []
    return list(dict.fromkeys(
        ObjectId(value) for value in raw if ObjectId.is_valid(value)
    ))


def category_membership_query(category_ids):
    """Find products in any supplied category, including pre-update V2 records."""
    ids = list(category_ids)
    return {
        "$or": [
            {"category_ids": {"$in": ids}},
            {"category_ids": {"$exists": False}, "category_id": {"$in": ids}},
        ]
    }
