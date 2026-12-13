from datetime import datetime, timezone
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from slugify import slugify

from .. import get_db
from .enums import STATUSES


# ----- Customized Products Model -----
class CustomizedProducts:
    def __init__(self, data):
        self.id = str(data["_id"])
        self.customized_product_code = data["customized_product_code"]
        self.name = data["name"]
        self.customized_product_slug = data["customized_product_slug"]
        self.description = data.get("description", "")
        self.images = data.get("images", [])
        self.is_featured = data.get("is_featured", False)
        self.status = data["status"]
        self.created_by = data["created_by"]
        self.updated_by = data["updated_by"]
        self.created_at = data["created_at"]
        self.updated_at = data["updated_at"]

    # Get customized products collection
    @staticmethod
    def collection():
        return get_db()["customized_products"]

    # Check if customized product is active
    @property
    def is_active(self):
        return self.status == "active"

    # Check if customized product is deleted
    @property
    def is_deleted(self):
        return self.status == "deleted"

    # Get primary customized product image
    @property
    def primary_image(self):
        return (
            self.images[0]["image_url"]
            if self.images
            else None
        )

    # Create customized product indexes
    @classmethod
    def create_indexes(cls):
        cls.collection().create_index(
            "customized_product_code",
            unique=True
        )
        cls.collection().create_index(
            "customized_product_slug",
            unique=True
        )
        cls.collection().create_index("name")
        cls.collection().create_index("status")
        cls.collection().create_index("is_featured")
        cls.collection().create_index([
            ("status", 1),
            ("is_featured", 1)
        ])
        cls.collection().create_index(
            "images.image_public_id"
        )

    # Generate unique customized product code
    @staticmethod
    def generate_customized_product_code():
        counter = get_db()["counters"].find_one_and_update(
            {"_id": "customized_product_code"},
            {"$inc": {"sequence": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER
        )

        return f"CPRD{counter['sequence']:04d}"

    # Generate unique customized product slug
    @staticmethod
    def generate_customized_product_slug(
        name,
        exclude_id=None
    ):
        base_slug = slugify(name) or "customized-product"

        customized_product_slug = base_slug

        counter = 2

        while True:

            query = {
                "customized_product_slug": customized_product_slug
            }

            if exclude_id is not None:
                query["_id"] = {
                    "$ne": ObjectId(exclude_id)
                }

            if not CustomizedProducts.collection().find_one(query):
                return customized_product_slug

            customized_product_slug = f"{base_slug}-{counter}"

            counter += 1

    # Validate customized product images
    @staticmethod
    def validate_images(images, status="active"):

        if not isinstance(images, list):
            raise ValueError(
                "Customized product images must be a list."
            )

        if status == "active" and not images:
            raise ValueError(
                "An active customized product must have at least one image."
            )

        public_ids = set()

        for image in images:

            if not isinstance(image, dict):
                raise ValueError(
                    "Invalid customized product image format."
                )

            image_url = image.get("image_url")

            image_public_id = image.get("image_public_id")

            if not isinstance(image_url, str) or not image_url.strip():
                raise ValueError("Image URL is required.")

            if (
                not isinstance(image_public_id, str)
                or not image_public_id.strip()
            ):
                raise ValueError("Image public ID is required.")

            if image_public_id in public_ids:
                raise ValueError(
                    "Duplicate customized product image."
                )

            public_ids.add(image_public_id)

        return images

    # Create new customized product
    @staticmethod
    def create(
        customized_product_code,
        name,
        created_by,
        description="",
        images=None,
        is_featured=False,
        status="active"
    ):

        name = name.strip()

        if not name:
            raise ValueError(
                "Customized product name is required."
            )

        if status not in ("active", "inactive"):
            raise ValueError(
                "Invalid customized product status."
            )

        if not isinstance(is_featured, bool):
            raise ValueError("Invalid featured value.")

        if not ObjectId.is_valid(created_by):
            raise ValueError("Invalid creator ID.")

        images = CustomizedProducts.validate_images(
            images if images is not None else [],
            status
        )

        now = datetime.now(timezone.utc)

        data = {
            "customized_product_code": customized_product_code,
            "name": name,
            "customized_product_slug": (
                CustomizedProducts.generate_customized_product_slug(
                    name
                )
            ),
            "description": description.strip(),
            "images": images,
            "is_featured": is_featured,
            "status": status,
            "created_by": ObjectId(created_by),
            "updated_by": ObjectId(created_by),
            "created_at": now,
            "updated_at": now
        }

        try:

            result = CustomizedProducts.collection().insert_one(
                data
            )

            data["_id"] = result.inserted_id

            return CustomizedProducts(data)

        except DuplicateKeyError:

            raise ValueError(
                "Customized product code or slug already exists. "
                "Please retry."
            )

    # Get customized product by ID
    @staticmethod
    def get_by_id(customized_product_id):

        if not ObjectId.is_valid(customized_product_id):
            return None

        data = CustomizedProducts.collection().find_one({
            "_id": ObjectId(customized_product_id)
        })

        return CustomizedProducts(data) if data else None

    # Get customized product by code
    @staticmethod
    def get_by_code(customized_product_code):

        data = CustomizedProducts.collection().find_one({
            "customized_product_code": customized_product_code
        })

        return CustomizedProducts(data) if data else None

    # Get customized product by slug
    @staticmethod
    def get_by_slug(customized_product_slug):

        data = CustomizedProducts.collection().find_one({
            "customized_product_slug": customized_product_slug
        })

        return CustomizedProducts(data) if data else None

    # Get all customized products
    @staticmethod
    def get_all(
        status=None,
        is_featured=None,
        include_deleted=False
    ):

        query = {}

        if status is not None:

            if status not in STATUSES:
                raise ValueError(
                    "Invalid customized product status."
                )

            query["status"] = status

        elif not include_deleted:
            query["status"] = {"$ne": "deleted"}

        if is_featured is not None:

            if not isinstance(is_featured, bool):
                raise ValueError("Invalid featured value.")

            query["is_featured"] = is_featured

        customized_products = (
            CustomizedProducts.collection()
            .find(query)
            .sort("created_at", -1)
        )

        return [
            CustomizedProducts(customized_product)
            for customized_product in customized_products
        ]

    # Update customized product
    @staticmethod
    def update(
        customized_product_id,
        updated_by,
        **kwargs
    ):

        if not ObjectId.is_valid(customized_product_id):
            raise ValueError(
                "Invalid customized product ID."
            )

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        customized_product = CustomizedProducts.get_by_id(
            customized_product_id
        )

        if not customized_product:
            raise ValueError(
                "Customized product not found."
            )

        if customized_product.is_deleted:
            raise ValueError(
                "Deleted customized products cannot be updated."
            )

        allowed_fields = {
            "name",
            "description",
            "images",
            "is_featured",
            "status"
        }

        update_data = {
            key: value
            for key, value in kwargs.items()
            if key in allowed_fields
        }

        if not update_data:
            return customized_product

        # Validate customized product name
        if "name" in update_data:

            name = update_data["name"].strip()

            if not name:
                raise ValueError(
                    "Customized product name is required."
                )

            update_data["name"] = name

            if name != customized_product.name:

                update_data["customized_product_slug"] = (
                    CustomizedProducts.generate_customized_product_slug(
                        name,
                        exclude_id=customized_product_id
                    )
                )

        # Validate description
        if "description" in update_data:

            update_data["description"] = (
                update_data["description"].strip()
            )

        # Validate featured value
        if "is_featured" in update_data:

            if not isinstance(update_data["is_featured"], bool):
                raise ValueError("Invalid featured value.")

        # Validate status
        if "status" in update_data:

            if update_data["status"] not in ("active", "inactive"):
                raise ValueError(
                    "Invalid customized product status."
                )

        final_status = update_data.get(
            "status",
            customized_product.status
        )

        # Validate final image list
        final_images = update_data.get(
            "images",
            customized_product.images
        )

        CustomizedProducts.validate_images(
            final_images,
            final_status
        )

        # Update audit fields
        update_data["updated_by"] = ObjectId(updated_by)

        update_data["updated_at"] = datetime.now(timezone.utc)

        try:

            data = CustomizedProducts.collection().find_one_and_update(
                {
                    "_id": ObjectId(customized_product_id),
                    "status": {"$ne": "deleted"}
                },
                {"$set": update_data},
                return_document=ReturnDocument.AFTER
            )

            if not data:
                raise ValueError(
                    "Customized product is no longer available."
                )

            return CustomizedProducts(data)

        except DuplicateKeyError:

            raise ValueError(
                "Customized product slug already exists. "
                "Please retry."
            )

    # Soft delete customized product
    @staticmethod
    def delete(
        customized_product_id,
        updated_by
    ):

        if not ObjectId.is_valid(customized_product_id):
            raise ValueError(
                "Invalid customized product ID."
            )

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = CustomizedProducts.collection().find_one_and_update(
            {
                "_id": ObjectId(customized_product_id),
                "status": {"$ne": "deleted"}
            },
            {
                "$set": {
                    "status": "deleted",
                    "updated_by": ObjectId(updated_by),
                    "updated_at": datetime.now(timezone.utc)
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not data:
            raise ValueError(
                "Customized product not found or already deleted."
            )

        return CustomizedProducts(data)

    # Restore deleted customized product
    @staticmethod
    def restore(
        customized_product_id,
        updated_by
    ):

        if not ObjectId.is_valid(customized_product_id):
            raise ValueError(
                "Invalid customized product ID."
            )

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = CustomizedProducts.collection().find_one_and_update(
            {
                "_id": ObjectId(customized_product_id),
                "status": "deleted"
            },
            {
                "$set": {
                    "status": "inactive",
                    "updated_by": ObjectId(updated_by),
                    "updated_at": datetime.now(timezone.utc)
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not data:
            raise ValueError(
                "Deleted customized product not found."
            )

        return CustomizedProducts(data)

    # Convert customized product to dictionary
    def to_dict(self):

        return {
            "id": self.id,
            "customized_product_code": self.customized_product_code,
            "name": self.name,
            "customized_product_slug": self.customized_product_slug,
            "description": self.description,
            "images": self.images,
            "primary_image": self.primary_image,
            "is_featured": self.is_featured,
            "status": self.status,
            "created_by": str(self.created_by),
            "updated_by": str(self.updated_by),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }

    # Create a string
    def __repr__(self):
        return (
            f"<CustomizedProduct: "
            f"{self.customized_product_code} - {self.name}>"
        )
