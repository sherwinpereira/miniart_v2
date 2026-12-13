from flask import current_app
from firebase_admin import auth as firebase_auth

from pymongo.errors import DuplicateKeyError

from .models import Users


# Initialize default admin
def initialize_admin():

    # Get admin configuration
    full_name = current_app.config.get("ADMIN_FULLNAME")
    email = current_app.config.get("ADMIN_EMAIL")
    password = current_app.config.get("ADMIN_PASS")

    # Validate configuration
    if not all([full_name, email, password]):
        raise ValueError("Default admin configuration is missing.")

    email = email.lower().strip()

    # Check if admin exists in Firebase
    try:
        firebase_user = firebase_auth.get_user_by_email(email)

    except firebase_auth.UserNotFoundError:

        try:
            # Create Firebase admin account
            firebase_user = firebase_auth.create_user(
                email=email,
                password=password,
                display_name=full_name,
                disabled=False
            )

            current_app.logger.info(
                "Default admin created in Firebase."
            )

        except firebase_auth.EmailAlreadyExistsError:
            firebase_user = firebase_auth.get_user_by_email(email)

    # Get Firebase UID
    firebase_uid = firebase_user.uid

    # Check if admin exists in MongoDB
    user = Users.get_by_firebase_uid(firebase_uid)

    if user:
        if user.role != "admin" or user.email != email:
            raise RuntimeError(
                "Default admin account configuration conflict."
            )

        current_app.logger.info(
            "Default admin already exists."
        )

        return user

    # Check for conflicting email
    if Users.get_by_email(email):
        raise RuntimeError(
            "Admin email is associated with another Firebase UID."
        )

    # Create admin in MongoDB
    try:
        user = Users.create(
            firebase_uid=firebase_uid,
            full_name=full_name,
            email=email,
            role="admin",
            status="active"
        )

    except DuplicateKeyError:
        # Handle simultaneous application initialization
        user = Users.get_by_firebase_uid(firebase_uid)

        if not user or user.role != "admin" or user.email != email:
            raise

    current_app.logger.info(
        "Default admin initialized in MongoDB."
    )

    return user