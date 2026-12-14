from flask import (
    Blueprint,
    render_template,
    flash,
    request,
    redirect,
    url_for,
    jsonify,
    current_app,
    abort,
    session,
)

from flask_login import login_user, logout_user, login_required, current_user
from firebase_admin import auth as firebase_auth, exceptions as firebase_exceptions
import requests
import re

from pymongo.errors import DuplicateKeyError
from ..utils.decorators import admin_required, active_user_required
from ..utils.audit_utils import to_ist
from ..utils.account_utils import update_identity, invalidate_sessions, revoke_firebase_sessions

from ..models import Users


auth = Blueprint('auth', __name__)


# ----- Helper Function -----
# Roll back Firebase user creation
def valid_email(email):
    return len(email) <= 254 and bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email))


def rollback_firebase_user(firebase_user):
    if firebase_user is None:
        return

    try:
        firebase_auth.delete_user(firebase_user.uid)
    except Exception:
        current_app.logger.exception(
            "Failed to roll back Firebase user creation."
        )


# Verify user's current password
def verify_current_password(user, password):
    # Firebase API key
    api_key = current_app.config["FIREBASE_API_KEY"]

    # Firebase authentication endpoint
    endpoint = (
        "https://identitytoolkit.googleapis.com"
        "/v1/accounts:signInWithPassword"
    )

    # Verify email and password
    response = requests.post(
        endpoint,
        params={"key": api_key},
        json={
            "email": user.email,
            "password": password,
            "returnSecureToken": True
        },
        timeout=10
    )

    # Handle unsuccessful authentication
    if response.status_code == 400:
        error_message = response.json().get(
            "error", {}
        ).get("message", "")

        if error_message in (
            "INVALID_PASSWORD",
            "INVALID_LOGIN_CREDENTIALS",
            "EMAIL_NOT_FOUND"
        ):
            return False

    # Raise other Firebase or network errors
    response.raise_for_status()

    # Get Firebase authentication response
    data = response.json()

    # Ensure authenticated account matches current user
    return data.get("localId") == user.firebase_uid


# ----- Routes -----
# Firebase email/password token verification
@auth.route("/verify-token", methods=["POST"])
def verify_token():

    data = request.get_json(silent=True) or {}
    token = data.get("token")

    # Validate token
    if not isinstance(token, str) or not token.strip():
        flash("Authentication token is missing.", "error")
        return jsonify({
            "error": "Token missing."
        }), 400

    try:
        # Verify Firebase ID token
        decoded = firebase_auth.verify_id_token(
            token,
            check_revoked=True,
            clock_skew_seconds=5
        )

        # Check authentication provider
        sign_in_provider = decoded.get(
            "firebase", {}
        ).get("sign_in_provider")
        
        # Allow only email/password authentication
        if sign_in_provider != "password":
            flash(
                "Please sign in using your email and password.",
                "warning"
            )
            return jsonify({
                "error": "Unsupported authentication method."
            }), 403

        # Get Firebase user details
        firebase_uid = decoded["uid"]
        email = decoded.get("email", "").lower().strip()

        if not email:
            flash(
                "An email address is required to sign in.",
                "error"
            )
            return jsonify({
                "error": "Email address is required."
            }), 400

        # Find user in MongoDB
        user = Users.get_by_firebase_uid(firebase_uid)

        # Check if user exists
        if not user:    
            flash(
                "Your account is not registered. Please contact the administrator.",
                "error"
            )
            return jsonify({
                "error": "User account is not registered."
            }), 403

        # Require the registered email as well as the immutable Firebase UID.
        if email != user.email:
            flash("Your sign-in email does not match your registered account. Contact the administrator.", "error")
            return jsonify({"error": "Account email mismatch."}), 403

        # Check user status
        if not user.is_active:    
            flash(
                "Your account is inactive or deleted. Please contact the administrator.",
                "warning"
            )
            return jsonify({
                "error": "User account is inactive or deleted."
            }), 403

        # Create Flask-Login session
        if not login_user(user):    
            flash(
                "Unable to sign in. Please try again.",
                "error"
            )
            return jsonify({
                "error": "Unable to establish login session."
            }), 403

        session["session_version"] = user.session_version

        # Flash welcome message
        flash(f"Welcome {user.full_name}!", "success")

        return jsonify({
            "status": "success",
            "role": user.role,
            "user_id": user.id,
            "redirect_url": url_for("dashboard.index")
        }), 200

    except firebase_auth.ExpiredIdTokenError:
        flash(
            "Your authentication token has expired. Please sign in again.",
            "warning"
        )
        return jsonify({
            "error": "Authentication token has expired."
        }), 401

    except firebase_auth.RevokedIdTokenError:
        flash(
            "Your authentication session has been revoked. Please sign in again.",
            "warning"
        )
        return jsonify({
            "error": "Authentication token has been revoked."
        }), 401

    except firebase_auth.UserDisabledError:
        flash(
            "Your account has been disabled. Please contact the administrator.",
            "warning"
        )
        return jsonify({
            "error": "Firebase user account is disabled."
        }), 403

    except firebase_auth.InvalidIdTokenError:
        flash(
            "Invalid authentication token. Please sign in again.",
            "error"
        )
        return jsonify({
            "error": "Invalid authentication token."
        }), 401

    except Exception:
        current_app.logger.exception("Firebase authentication failed.")

        flash(
            "Something went wrong. Please try again later.",
            "error"
        )
        return jsonify({
            "error": "An unexpected authentication error occurred."
        }), 500


# Login
@auth.route("/mauth" , methods=['GET'])
def login():
    # Redirect already authenticated and active users
    if current_user.is_authenticated and current_user.is_active:
        return redirect(url_for("dashboard.index"))

    return render_template(
        "pages/auth/login.html",
        firebase_api_key=current_app.config["FIREBASE_API_KEY"],
        firebase_auth_domain=current_app.config["FIREBASE_AUTH_DOMAIN"]
    )


# Logout
@auth.route("/logout", methods=["POST"])
@login_required
def logout():
    # End Flask-Login session
    logout_user()
    session.pop("session_version", None)

    flash("You've been signed out.", "success")
    return redirect(url_for("auth.login"))


# Register new operator user (Admin only)
@auth.route("/register", methods=["GET", "POST"])
@admin_required
def register():
    # Render registration page
    if request.method == "GET":
        return render_template("pages/server/users/register.html")

    # Get registration details
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").lower().strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    # Validate required fields
    if not all([full_name, email, password, confirm_password]):
        flash("All fields are required.", "warning")
        return redirect(url_for("auth.register"))

    if not valid_email(email):
        flash("Enter a valid email address.", "warning")
        return redirect(url_for("auth.register"))

    # Validate password length
    if len(password) < 8:
        flash(
            "Password must contain at least 8 characters.",
            "warning"
        )
        return redirect(url_for("auth.register"))

    # Validate password confirmation
    if password != confirm_password:
        flash("Passwords do not match.", "warning")
        return redirect(url_for("auth.register"))

    # Track newly created Firebase user
    firebase_user = None

    try:
        # Check if email already exists in MongoDB
        if Users.get_by_email(email):
            flash(
                "A user with this email address already exists.",
                "warning"
            )
            return redirect(url_for("auth.register"))

        # Create user in Firebase Authentication
        firebase_user = firebase_auth.create_user(
            email=email,
            password=password,
            display_name=full_name,
            disabled=False
        )

        # Create operator in MongoDB
        Users.create(
            firebase_uid=firebase_user.uid,
            full_name=full_name,
            email=email
        )

    except firebase_auth.EmailAlreadyExistsError:
        flash(
            "This email address is already registered.",
            "warning"
        )
        return redirect(url_for("auth.register"))

    except ValueError:
        flash(
            "Invalid registration details. Please check your inputs.",
            "error"
        )
        return redirect(url_for("auth.register"))

    except DuplicateKeyError:

        # Roll back Firebase user creation
        rollback_firebase_user(firebase_user)

        flash(
            "A user with these details already exists.",
            "warning"
        )
        return redirect(url_for("auth.register"))

    except firebase_exceptions.FirebaseError:
        current_app.logger.exception(
            "Firebase user registration failed."
        )

        flash(
            "Unable to create the authentication account.",
            "error"
        )
        return redirect(url_for("auth.register"))

    except Exception:

        # Roll back Firebase user creation
        rollback_firebase_user(firebase_user)

        current_app.logger.exception(
            "Operator registration failed."
        )

        flash(
            "Something went wrong. Please try again later.",
            "error"
        )
        return redirect(url_for("auth.register"))

    # Flash success message
    flash(
        f"Operator {full_name} registered successfully.",
        "success"
    )

    return redirect(url_for("auth.manage_users"))


# User management (Admin only)
@auth.route("/users", methods=["GET"])
@admin_required
def manage_users():

    # Get all non-deleted users
    users = Users.get_all()
    counts = {
        "total": len(users),
        "active": sum(user.status == "active" for user in users),
        "inactive": sum(user.status == "inactive" for user in users),
        "operators": sum(user.is_operator for user in users),
    }

    return render_template(
        "pages/server/users/index.html",
        users=users, counts=counts, to_ist=to_ist
    )


# Update user (Admin only)
@auth.route("/users/<user_id>/update", methods=["GET", "POST"])
@admin_required
def update_user(user_id):
    # Get user
    user = Users.get_by_id(user_id)

    # Check if user exists
    if not user or user.status == "deleted":
        abort(404)

    # Prevent administrator modification
    if not user.is_operator:
        abort(403)

    # Render update user page
    if request.method == "GET":
        return render_template(
            "pages/server/users/edit.html",
            user=user, to_ist=to_ist
        )

    # Get updated user details
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").lower().strip()
    status = request.form.get("status", "")

    # Validate required fields
    if not all([full_name, email, status]):
        flash("All fields are required.", "warning")
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    if not valid_email(email):
        flash("Enter a valid email address.", "warning")
        return redirect(url_for("auth.update_user", user_id=user.id))

    # Validate user status
    if status not in ("active", "inactive"):
        flash("Invalid user status.", "warning")
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    try:
        # Check if email belongs to another user
        existing_user = Users.get_by_email(email)

        if existing_user and existing_user.id != user.id:
            flash(
                "A user with this email address already exists.",
                "warning"
            )
            return redirect(
                url_for("auth.update_user", user_id=user.id)
            )

        changed = update_identity(user, full_name=full_name, email=email, status=status)
        if not changed:
            flash("No changes were made.", "info")
            return redirect(url_for("auth.manage_users"))

    except firebase_auth.EmailAlreadyExistsError:
        flash(
            "This email address is already registered.",
            "warning"
        )
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    except firebase_auth.UserNotFoundError:
        flash(
            "The Firebase authentication account does not exist.",
            "error"
        )
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    except ValueError:
        flash("Invalid user details.", "error")
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    except DuplicateKeyError:
        current_app.logger.exception(
            "Duplicate user details during update."
        )

        flash(
            "Unable to complete the update. Account details require checking.",
            "error"
        )
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    except Exception:
        current_app.logger.exception(
            "User update failed for user %s.",
            user.id
        )

        flash(
            "Unable to complete the user update. Please check the account details.",
            "error"
        )
        return redirect(
            url_for("auth.update_user", user_id=user.id)
        )

    # Flash success message
    flash(
        f"User {full_name} updated successfully.",
        "success"
    )

    return redirect(url_for("auth.manage_users"))


# Delete user (Admin only)
@auth.route("/users/<user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):
    # Get user
    user = Users.get_by_id(user_id)

    # Check if user exists
    if not user:
        abort(404)

    # Prevent administrator deletion
    if not user.is_operator:
        abort(403)

    # Check if user is already deleted
    if user.status == "deleted":
        flash("This user is already deleted.", "warning")
        return redirect(url_for("auth.manage_users"))

    try:
        # Invalidate existing Flask sessions before disabling the account.
        invalidate_sessions(user)

        # Disable Firebase authentication account
        firebase_auth.update_user(
            user.firebase_uid,
            disabled=True
        )

        # Soft delete user in MongoDB, then revoke Firebase refresh tokens.
        user.delete()
        revoke_firebase_sessions(user)

    except firebase_auth.UserNotFoundError:

        # Firebase account no longer exists
        # Complete MongoDB soft deletion
        try:
            user.delete()

        except Exception:
            current_app.logger.exception(
                "MongoDB user deletion failed."
            )

            flash("Unable to delete the user.", "error")
            return redirect(url_for("auth.manage_users"))

    except Exception:
        current_app.logger.exception(
            "User deletion failed for user %s.",
            user.id
        )

        flash(
            "Unable to complete user deletion. Please try again.",
            "error"
        )
        return redirect(url_for("auth.manage_users"))

    # Flash success message
    flash(
        f"User {user.full_name} deleted successfully.",
        "success"
    )

    return redirect(url_for("auth.manage_users"))


# Reset operator password (Admin only)
@auth.route("/users/<user_id>/reset-password", methods=["GET", "POST"])
@admin_required
def reset_user_password(user_id):
    # Get user
    user = Users.get_by_id(user_id)

    # Check if user exists
    if not user or user.status == "deleted":
        abort(404)

    # Allow only operator password resets
    if not user.is_operator:
        abort(403)

    # Render reset password page
    if request.method == "GET":
        return render_template(
            "pages/server/users/reset_password.html",
            user=user
        )

    # Get password details
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    # Validate required fields
    if not password or not confirm_password:
        flash("All fields are required.", "warning")
        return redirect(url_for(
            "auth.reset_user_password",
            user_id=user.id
        ))

    # Validate password length
    if len(password) < 8:
        flash(
            "Password must contain at least 8 characters.",
            "warning"
        )
        return redirect(url_for(
            "auth.reset_user_password",
            user_id=user.id
        ))

    # Validate password confirmation
    if password != confirm_password:
        flash("Passwords do not match.", "warning")
        return redirect(url_for(
            "auth.reset_user_password",
            user_id=user.id
        ))

    try:
        # Invalidate existing Flask sessions before changing credentials.
        invalidate_sessions(user)

        # Reset Firebase password
        firebase_auth.update_user(
            user.firebase_uid,
            password=password
        )

        # A failed extra token revocation must not misreport a changed password.
        revoke_firebase_sessions(user)

    except firebase_auth.UserNotFoundError:
        flash(
            "The Firebase authentication account does not exist.",
            "error"
        )
        return redirect(url_for("auth.manage_users"))

    except ValueError:
        flash("Invalid password.", "warning")
        return redirect(url_for(
            "auth.reset_user_password",
            user_id=user.id
        ))

    except Exception:
        current_app.logger.warning(
            "Operator password reset failed for user %s.",
            user.id
        )

        flash(
            "Unable to complete the password reset. Please try again.",
            "error"
        )
        return redirect(url_for(
            "auth.reset_user_password",
            user_id=user.id
        ))

    # Flash success message
    flash(
        f"Password for {user.full_name} reset successfully.",
        "success"
    )

    return redirect(url_for("auth.manage_users"))


# Change own password
@auth.route("/change-password", methods=["GET", "POST"])
@active_user_required
def change_password():
    # The permanent administrator's configured credentials are not editable.
    if not current_user.is_operator:
        abort(403)

    # Render change password page
    if request.method == "GET":
        return render_template("pages/server/profile/change_password.html")

    # Get password details
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    # Validate required fields
    if not all([
        current_password,
        new_password,
        confirm_password
    ]):
        flash("All fields are required.", "warning")
        return redirect(url_for("auth.change_password"))

    # Validate new password length
    if len(new_password) < 8:
        flash(
            "New password must contain at least 8 characters.",
            "warning"
        )
        return redirect(url_for("auth.change_password"))

    # Validate password confirmation
    if new_password != confirm_password:
        flash("Passwords do not match.", "warning")
        return redirect(url_for("auth.change_password"))

    # Prevent reuse of current password
    if current_password == new_password:
        flash(
            "New password must be different from your current password.",
            "warning"
        )
        return redirect(url_for("auth.change_password"))

    try:
        # Verify current password
        if not verify_current_password(
            current_user,
            current_password
        ):
            flash("Your current password is incorrect.", "error")
            return redirect(url_for("auth.change_password"))

        invalidate_sessions(current_user)

        # Update Firebase password
        firebase_auth.update_user(
            current_user.firebase_uid,
            password=new_password
        )

        revoke_firebase_sessions(current_user)

    except requests.RequestException:
        # Avoid logging credential request details
        current_app.logger.warning(
            "Firebase password verification request failed."
        )

        flash(
            "Unable to verify your current password. Please try again.",
            "error"
        )
        return redirect(url_for("auth.change_password"))

    except Exception:
        current_app.logger.warning(
            "Password change failed for user %s.",
            current_user.id
        )

        flash(
            "Unable to complete the password change. Please try again.",
            "error"
        )
        return redirect(url_for("auth.change_password"))

    # End current Flask-Login session
    logout_user()
    session.pop("session_version", None)

    # Flash success message
    flash(
        "Password changed successfully. Please sign in again.",
        "success"
    )

    return redirect(url_for("auth.login"))


# Restore deleted user (Admin only)
@auth.route("/users/<user_id>/restore", methods=["POST"])
@admin_required
def restore_user(user_id):
    # Get user
    user = Users.get_by_id(user_id)

    # Check if user exists
    if not user:
        abort(404)

    # Allow only operator restoration
    if not user.is_operator:
        abort(403)

    # Check user status
    if user.status != "deleted":
        flash("This user is not deleted.", "warning")
        return redirect(url_for("auth.deleted_users"))

    try:
        invalidate_sessions(user)

        # Ensure Firebase account remains disabled
        firebase_auth.update_user(
            user.firebase_uid,
            disabled=True
        )

        # Restore MongoDB user as inactive
        user.restore()

    except firebase_auth.UserNotFoundError:
        flash(
            "The Firebase authentication account does not exist. "
            "The user cannot be restored.",
            "error"
        )
        return redirect(url_for("auth.deleted_users"))

    except Exception:
        current_app.logger.exception(
            "User restoration failed for user %s.",
            user.id
        )

        flash(
            "Unable to restore the user. Please try again.",
            "error"
        )
        return redirect(url_for("auth.deleted_users"))

    # Flash success message
    flash(
        f"User {user.full_name} restored successfully as inactive.",
        "success"
    )

    return redirect(url_for("auth.manage_users"))


# View deleted users (Admin only)
@auth.route("/users/deleted", methods=["GET"])
@admin_required
def deleted_users():
    # Get deleted users
    users = Users.get_deleted()

    return render_template(
        "pages/server/users/deleted.html",
        users=users, to_ist=to_ist
    )


# View and update own display name
@auth.route("/profile", methods=["GET", "POST"])
@active_user_required
def profile():
    if request.method == "GET":
        return render_template("pages/server/profile/index.html", to_ist=to_ist)

    full_name = request.form.get("full_name", "").strip()
    # Email changes require the dedicated password-confirmed route.
    if "email" in request.form and request.form["email"].strip().lower() != current_user.email:
        abort(403)

    if not full_name:
        flash("Full name is required.", "warning")
        return redirect(url_for("auth.profile"))

    if full_name == current_user.full_name:
        flash("No changes were made.", "info")
        return redirect(url_for("auth.profile"))

    try:
        update_identity(current_user, full_name=full_name)
    except Exception:
        current_app.logger.warning("Profile update failed for account %s.", current_user.id)
        flash("Unable to update your profile. Please try again or contact the administrator.", "error")
        return redirect(url_for("auth.profile"))

    flash("Your profile has been updated successfully.", "success")
    return redirect(url_for("auth.profile"))


# Operators may change their own sign-in email, after password confirmation.
@auth.route("/profile/email", methods=["POST"])
@active_user_required
def change_email():
    if not current_user.is_operator:
        abort(403)
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("current_password", "")
    if not valid_email(email) or not password:
        flash("Enter a valid email address and your current password.", "warning")
        return redirect(url_for("auth.profile"))
    if email == current_user.email:
        flash("This is already your sign-in email.", "info")
        return redirect(url_for("auth.profile"))

    try:
        if not verify_current_password(current_user, password):
            flash("Your current password is incorrect.", "error")
            return redirect(url_for("auth.profile"))
        existing = Users.get_by_email(email)
        if existing and existing.id != current_user.id:
            flash("This email address is already registered.", "warning")
            return redirect(url_for("auth.profile"))
        update_identity(current_user, email=email)
    except (firebase_auth.EmailAlreadyExistsError, DuplicateKeyError):
        flash("This email address is already registered.", "warning")
        return redirect(url_for("auth.profile"))
    except requests.RequestException:
        current_app.logger.warning("Firebase password verification request failed.")
        flash("Unable to verify your current password. Please try again.", "error")
        return redirect(url_for("auth.profile"))
    except Exception:
        current_app.logger.warning("Email update failed for account %s.", current_user.id)
        flash("Unable to complete the email change. If the account details differ, contact the administrator.", "error")
        return redirect(url_for("auth.profile"))

    logout_user()
    session.pop("session_version", None)
    flash("Email changed successfully. Please sign in again using your new email.", "success")
    return redirect(url_for("auth.login"))
