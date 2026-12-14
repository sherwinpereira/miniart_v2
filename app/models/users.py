from datetime import datetime, timezone
from flask_login import UserMixin
from bson import ObjectId

from .. import get_db
from .enums import USER_ROLES, STATUSES


# ----- Users Model -----
class Users(UserMixin):
    def __init__(self, data):
        self.id = str(data["_id"])
        self.firebase_uid = data["firebase_uid"]
        self.full_name = data["full_name"]
        self.email = data["email"]
        self.role = data["role"]
        self.status = data["status"]
        self.created_at = data["created_at"]
        self.updated_at = data["updated_at"]
        self.session_version = data.get("session_version", 0)

    # Get users collection
    @staticmethod
    def collection():
        return get_db()["users"]

    # Create collection indexes
    @classmethod
    def create_indexes(cls):
        cls.collection().create_index(
            "firebase_uid",
            unique=True
        )

        cls.collection().create_index(
            "email",
            unique=True
        )

    # Flask login user ID
    def get_id(self):
        return self.id

    # Check user status
    @property
    def is_active(self):
        return self.status == "active"

    # Check admin role
    @property
    def is_admin(self):
        return self.role == "admin"

    # Check operator role
    @property
    def is_operator(self):
        return self.role == "operator"

    # Get user by ID
    @classmethod
    def get_by_id(cls, user_id):
        if not ObjectId.is_valid(user_id):
            return None

        user = cls.collection().find_one({
            "_id": ObjectId(user_id)
        })

        return cls(user) if user else None

    # Get user by Firebase UID
    @classmethod
    def get_by_firebase_uid(cls, firebase_uid):
        user = cls.collection().find_one({
            "firebase_uid": firebase_uid
        })

        return cls(user) if user else None

    # Get user by email
    @classmethod
    def get_by_email(cls, email):
        user = cls.collection().find_one({
            "email": email.lower().strip()
        })

        return cls(user) if user else None

    # Create an user (operator)
    @classmethod
    def create(
        cls,
        firebase_uid,
        full_name,
        email,
        role="operator",
        status="active"
    ):
        # Validate required fields
        if not isinstance(firebase_uid, str) or not firebase_uid.strip():
            raise ValueError("Firebase UID is required.")

        if not isinstance(full_name, str) or not full_name.strip():
            raise ValueError("Full name is required.")

        if not isinstance(email, str) or not email.strip():
            raise ValueError("Email is required.")

        # Validate role
        if role not in USER_ROLES:
            raise ValueError("Invalid user role.")

        # Validate status
        if status not in STATUSES:
            raise ValueError("Invalid user status.")

        # Create timestamps
        time_now = datetime.now(timezone.utc)

        # Create user document (record)
        user = {
            "firebase_uid": firebase_uid,
            "full_name": full_name.strip(),
            "email": email.lower().strip(),
            "role": role,
            "status": status,
            "created_at": time_now,
            "updated_at": time_now
        }

        # Insert user document
        result = cls.collection().insert_one(user)
        user["_id"] = result.inserted_id

        return cls(user)

    # Update an user
    def update(self):
        # Validate required fields
        if not isinstance(self.full_name, str) or not self.full_name.strip():
            raise ValueError("Full name is required.")

        if not isinstance(self.email, str) or not self.email.strip():
            raise ValueError("Email is required.")

        # Validate role
        if self.role not in USER_ROLES:
            raise ValueError("Invalid user role.")

        # Validate status
        if self.status not in STATUSES:
            raise ValueError("Invalid user status.")

        # Normalize user data
        self.full_name = self.full_name.strip()
        self.email = self.email.lower().strip()

        # Auto-update timestamp
        self.updated_at = datetime.now(timezone.utc)

        # Update the user document (record)
        result = self.collection().update_one(
            {"_id": ObjectId(self.id)},
            {
                "$set": {
                    "full_name": self.full_name,
                    "email": self.email,
                    "role": self.role,
                    "status": self.status,
                    "updated_at": self.updated_at
                }
            }
        )

        if result.matched_count == 0:
            raise ValueError("User does not exist.")

        return self

    # Get all users (non-deleted)
    @classmethod
    def get_all(cls, include_deleted=False):
        query = {}

        # Exclude deleted users by default
        if not include_deleted:
            query["status"] = {"$ne": "deleted"}

        users = cls.collection().find(query).sort("created_at", -1)

        return [cls(user) for user in users]

    # Soft delete a user
    def delete(self):
        # Prevent administrator deletion
        if self.is_admin:
            raise ValueError("Administrator accounts cannot be deleted.")

        # Prevent repeated deletion
        if self.status == "deleted":
            raise ValueError("User is already deleted.")

        # Update user status
        self.status = "deleted"

        return self.update()

    # Get deleted users
    @classmethod
    def get_deleted(cls):
        users = cls.collection().find({
            "status": "deleted"
        }).sort("updated_at", -1)

        return [cls(user) for user in users]

    # Restore a deleted user
    def restore(self):
        # Prevent administrator restoration
        if not self.is_operator:
            raise ValueError("Only operator accounts can be restored.")

        # Check user status
        if self.status != "deleted":
            raise ValueError("User is not deleted.")

        # Restore user as inactive
        self.status = "inactive"

        return self.update()

    # Create a string
    def __repr__(self):
        return f"<User {self.email}>"
