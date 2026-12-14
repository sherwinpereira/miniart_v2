"""Coordinate staff identity changes between Firebase and MongoDB."""
from datetime import datetime, timezone
from bson import ObjectId
from firebase_admin import auth as firebase_auth
from flask import current_app

from ..models import Users


def load_session_user(user_id, session_version):
    """Legacy records and cookies start at version zero."""
    user = Users.get_by_id(user_id)
    if user and user.is_active and user.session_version == session_version:
        return user
    return None


def invalidate_sessions(user):
    """Invalidate existing Flask sessions without storing credentials."""
    result = Users.collection().update_one(
        {"_id": ObjectId(user.id)},
        {"$inc": {"session_version": 1}, "$set": {"updated_at": datetime.now(timezone.utc)}},
    )
    if not result.matched_count:
        raise ValueError("Account no longer exists.")


def revoke_firebase_sessions(user):
    """Best effort after a committed change; Flask cookies are invalidated separately."""
    try:
        firebase_auth.revoke_refresh_tokens(user.firebase_uid)
    except Exception:
        current_app.logger.warning("Refresh-token revocation failed for account %s.", user.id)
        return False
    return True


def update_identity(user, *, full_name=None, email=None, status=None):
    """Update only requested fields, never a stale role/status snapshot.

    Firebase is changed first; a definitive MongoDB failure is compensated
    when the original identity is still present. If the outcome is uncertain,
    log it for reconciliation rather than blindly overwriting another change.
    """
    changes = {}
    if full_name is not None and full_name != user.full_name:
        changes["full_name"] = full_name
    if email is not None and email != user.email:
        changes["email"] = email
    if status is not None and status != user.status:
        changes["status"] = status
    if user.is_admin and ("email" in changes or "status" in changes):
        raise ValueError("Administrator credentials and status are protected.")
    if not changes:
        return False

    snapshot = firebase_auth.get_user(user.firebase_uid)
    if (snapshot.email or "").strip().lower() != user.email:
        raise ValueError("Account email requires reconciliation.")

    updates, rollback = {}, {}
    if "full_name" in changes:
        updates["display_name"] = changes["full_name"]
        rollback["display_name"] = snapshot.display_name or ""
    if "email" in changes:
        updates.update(email=changes["email"], email_verified=False)
        rollback.update(email=snapshot.email, email_verified=snapshot.email_verified)
    if "status" in changes:
        updates["disabled"] = changes["status"] != "active"
        rollback["disabled"] = snapshot.disabled

    security_change = "email" in changes or "status" in changes
    old = {"email": user.email, "full_name": user.full_name,
           "status": user.status, "role": user.role}
    query = {"_id": ObjectId(user.id), **old}
    # Version guards against a stale account mutation after a credential change.
    query["session_version"] = (user.session_version if user.session_version else {"$in": [0, None]})
    write = {"$set": {**changes, "updated_at": datetime.now(timezone.utc)}}
    if security_change:
        write["$inc"] = {"session_version": 1}

    firebase_auth.update_user(user.firebase_uid, **updates)
    try:
        result = Users.collection().update_one(query, write)
        if not result.matched_count:
            raise ValueError("Account changed. Reload and try again.")
    except Exception:
        try:
            actual = Users.get_by_id(user.id)
            # A network error may happen after Mongo committed the write.
            if actual and all(getattr(actual, k) == v for k, v in changes.items()):
                if security_change and actual.session_version <= user.session_version:
                    raise RuntimeError("Session revision was not updated.")
            elif actual and all(getattr(actual, k) == v for k, v in old.items()) and actual.session_version == user.session_version:
                firebase_auth.update_user(user.firebase_uid, **rollback)
                raise
            else:
                raise RuntimeError("Account changed concurrently; reconciliation required.")
        except Exception:
            current_app.logger.error("Identity update failed; check account %s if details differ.", user.id)
            raise

    if security_change:
        # Do not report an already committed identity update as rolled back.
        revoke_firebase_sessions(user)
    return True
