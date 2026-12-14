"""Helpers for presenting audit metadata without changing stored values."""

from datetime import datetime, timedelta, timezone

from bson import ObjectId

from ..models import Users


# A fixed UTC+05:30 offset avoids requiring system timezone data on Windows.
IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def to_ist(value):
    """Convert a MongoDB datetime to IST for display only.

    The database uses UTC. Treat a naive datetime as UTC, as PyMongo may
    return naive UTC datetimes when tz_aware is disabled.
    """
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(IST)


def get_audit_users(*user_ids):
    """Look up only the current full name and role of referenced users.

    Do not filter by status: inactive and soft-deleted accounts may still
    be referenced by historical audit records. Missing IDs are omitted.
    """
    references = {
        str(user_id): ObjectId(user_id)
        for user_id in user_ids
        if ObjectId.is_valid(user_id)
    }

    if not references:
        return {}

    users = {
        user["_id"]: {
            "full_name": user.get("full_name") or "Unknown user",
            "role": user.get("role"),
        }
        for user in Users.collection().find(
            {"_id": {"$in": list(set(references.values()))}},
            {"full_name": 1, "role": 1},
        )
    }

    return {
        reference: users[object_id]
        for reference, object_id in references.items()
        if object_id in users
    }
