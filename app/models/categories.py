from datetime import datetime, timezone
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from slugify import slugify

from .. import get_db
from ..utils.product_categories import category_membership_query
from .enums import STATUSES


# ----- Categories Model -----
class Categories:
    def __init__(self, data):
        self.id = str(data["_id"])
        self.category_code = data["category_code"]
        self.name = data["name"]
        self.category_slug = data["category_slug"]
        self.description = data.get("description")
        self.image_url = data.get("image_url")
        self.image_public_id = data.get("image_public_id")
        self.status = data["status"]
        self.created_by = data["created_by"]
        self.updated_by = data["updated_by"]
        self.created_at = data["created_at"]
        self.updated_at = data["updated_at"]

    # Get categories collection
    @staticmethod
    def collection():
        return get_db()["categories"]

    # Create database indexes
    @classmethod
    def create_indexes(cls):
        cls.collection().create_index(
            "category_code", unique=True
        )

        cls.collection().create_index(
            "name", unique=True
        )

        cls.collection().create_index(
            "category_slug", unique=True
        )

        cls.collection().create_index("status")

        cls.collection().create_index("image_public_id")

    # Generate category code
    @staticmethod
    def generate_category_code():
        counter = get_db()["counters"].find_one_and_update(
            {"_id": "category_code"},
            {"$inc": {"sequence": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER
        )

        return f"CAT{counter['sequence']:04d}"

    # Create category
    @classmethod
    def create(
        cls,
        name,
        created_by,
        description=None,
        image_url=None,
        image_public_id=None,
        status="active"
    ):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Category name is required.")

        name = name.strip()
        category_slug = slugify(name)

        if not category_slug:
            raise ValueError("Invalid category name.")

        if status not in ("active", "inactive"):
            raise ValueError("Invalid category status.")

        if not ObjectId.is_valid(created_by):
            raise ValueError("Invalid user ID.")

        user_id = ObjectId(created_by)
        now = datetime.now(timezone.utc)

        data = {
            "category_code": cls.generate_category_code(),
            "name": name,
            "category_slug": category_slug,
            "description": description,
            "image_url": image_url,
            "image_public_id": image_public_id,
            "status": status,
            "created_by": user_id,
            "updated_by": user_id,
            "created_at": now,
            "updated_at": now
        }

        try:
            result = cls.collection().insert_one(data)
        except DuplicateKeyError as exc:
            raise ValueError(
                "Category name, slug or code already exists."
            ) from exc

        data["_id"] = result.inserted_id

        return cls(data)

    # Get category by ID
    @classmethod
    def get_by_id(cls, category_id, include_deleted=False):
        if not ObjectId.is_valid(category_id):
            return None

        query = {
            "_id": ObjectId(category_id)
        }

        if not include_deleted:
            query["status"] = {"$ne": "deleted"}

        data = cls.collection().find_one(query)

        return cls(data) if data else None

    # Get category by code
    @classmethod
    def get_by_code(cls, category_code):
        data = cls.collection().find_one({
            "category_code": category_code,
            "status": {"$ne": "deleted"}
        })

        return cls(data) if data else None

    # Get category by slug
    @classmethod
    def get_by_slug(cls, category_slug):
        data = cls.collection().find_one({
            "category_slug": category_slug,
            "status": "active"
        })

        return cls(data) if data else None

    # Get all categories
    @classmethod
    def get_all(cls, status=None):
        if status is not None and status not in STATUSES:
            raise ValueError("Invalid category status.")

        query = {
            "status": status
        } if status else {
            "status": {"$ne": "deleted"}
        }

        categories = cls.collection().find(query).sort(
            "created_at", -1
        )

        return [cls(data) for data in categories]

    # Update category
    @classmethod
    def update(cls, category_id, updated_by, **kwargs):
        if not ObjectId.is_valid(category_id):
            raise ValueError("Invalid category ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid user ID.")

        allowed_fields = {
            "name",
            "description",
            "image_url",
            "image_public_id",
            "status"
        }

        invalid_fields = set(kwargs) - allowed_fields

        if invalid_fields:
            raise ValueError(
                "Invalid update fields: "
                + ", ".join(sorted(invalid_fields))
            )

        update_data = dict(kwargs)

        if not update_data:
            raise ValueError("No update fields provided.")

        # Update name and regenerate slug
        if "name" in update_data:
            name = update_data["name"]

            if not isinstance(name, str) or not name.strip():
                raise ValueError("Category name is required.")

            name = name.strip()
            category_slug = slugify(name)

            if not category_slug:
                raise ValueError("Invalid category name.")

            update_data["name"] = name
            update_data["category_slug"] = category_slug

        # Validate status
        if "status" in update_data:
            if update_data["status"] not in (
                "active", "inactive"
            ):
                raise ValueError("Invalid category status.")

        update_data["updated_by"] = ObjectId(updated_by)
        update_data["updated_at"] = datetime.now(timezone.utc)

        try:
            data = cls.collection().find_one_and_update(
                {
                    "_id": ObjectId(category_id),
                    "status": {"$ne": "deleted"}
                },
                {"$set": update_data},
                return_document=ReturnDocument.AFTER
            )
        except DuplicateKeyError as exc:
            raise ValueError(
                "Category name or slug already exists."
            ) from exc

        return cls(data) if data else None

    # Soft delete category
    @classmethod
    def delete(cls, category_id, updated_by):
        if not ObjectId.is_valid(category_id):
            raise ValueError("Invalid category ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid user ID.")

        category_id = ObjectId(category_id)

        # Check for associated products
        product = get_db()["products"].find_one({
            **category_membership_query([category_id]),
            "status": {"$ne": "deleted"}
        })

        if product:
            raise ValueError(
                "Cannot delete a category with associated products."
            )

        result = cls.collection().update_one(
            {
                "_id": category_id,
                "status": {"$ne": "deleted"}
            },
            {
                "$set": {
                    "status": "deleted",
                    "updated_by": ObjectId(updated_by),
                    "updated_at": datetime.now(timezone.utc)
                }
            }
        )

        return result.modified_count > 0

    # Restore deleted category
    @classmethod
    def restore(cls, category_id, updated_by):
        if not ObjectId.is_valid(category_id):
            raise ValueError("Invalid category ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid user ID.")

        result = cls.collection().update_one(
            {
                "_id": ObjectId(category_id),
                "status": "deleted"
            },
            {
                "$set": {
                    "status": "inactive",
                    "updated_by": ObjectId(updated_by),
                    "updated_at": datetime.now(timezone.utc)
                }
            }
        )

        return result.modified_count > 0

    # Convert category object to dictionary
    def to_dict(self):
        return {
            "_id": self.id,
            "category_code": self.category_code,
            "name": self.name,
            "category_slug": self.category_slug,
            "description": self.description,
            "image_url": self.image_url,
            "image_public_id": self.image_public_id,
            "status": self.status,
            "created_by": str(self.created_by),
            "updated_by": str(self.updated_by),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }

    # Create a string
    def __repr__(self):
        return f"<Category {self.name}>"
