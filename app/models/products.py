from datetime import datetime, timezone
from bson import ObjectId
from bson.decimal128 import Decimal128
from decimal import Decimal, InvalidOperation
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from slugify import slugify

from .. import get_db
from .enums import STATUSES
from .categories import Categories
from ..utils.product_categories import category_ids_from_document, category_membership_query


# ----- Products Model -----
class Products:
    def __init__(self, data):
        self.id = str(data["_id"])
        self.product_code = data["product_code"]
        self.category_ids = category_ids_from_document(data)
        self.name = data["name"]
        self.product_slug = data["product_slug"]
        self.description = data.get("description", "")
        self.price = data["price"].to_decimal()
        self.discount_price = (
            data["discount_price"].to_decimal()
            if data.get("discount_price") is not None
            else None
        )
        self.images = data.get("images", [])
        self.is_featured = data.get("is_featured", False)
        self.status = data["status"]
        self.created_by = data["created_by"]
        self.updated_by = data["updated_by"]
        self.created_at = data["created_at"]
        self.updated_at = data["updated_at"]

    # Get products collection
    @staticmethod
    def collection():
        return get_db()["products"]

    # Check if product is active
    @property
    def is_active(self):
        return self.status == "active"

    # Check if product is deleted
    @property
    def is_deleted(self):
        return self.status == "deleted"

    # Check if product has a discount
    @property
    def has_discount(self):
        return self.discount_price is not None

    # Get effective selling price
    @property
    def selling_price(self):
        return (
            self.discount_price
            if self.has_discount
            else self.price
        )

    # Get discount percentage
    @property
    def discount_percentage(self):
        if not self.has_discount:
            return 0

        return round(
            ((self.price - self.discount_price) / self.price) * 100
        )

    # Get primary product image
    @property
    def primary_image(self):
        return (
            self.images[0]["image_url"]
            if self.images
            else None
        )

    # Get associated categories (non-deleted, including inactive ones).
    @property
    def categories(self):
        return [category for category_id in self.category_ids
                if (category := Categories.get_by_id(str(category_id))) is not None]

    # Create product indexes
    @classmethod
    def create_indexes(cls):
        cls.collection().create_index("product_code", unique=True)
        cls.collection().create_index("product_slug", unique=True)
        cls.collection().create_index("name")
        cls.collection().create_index("category_ids")
        cls.collection().create_index("status")
        cls.collection().create_index("is_featured")
        cls.collection().create_index([
            ("category_ids", 1),
            ("status", 1)
        ])
        cls.collection().create_index([
            ("status", 1),
            ("is_featured", 1)
        ])
        cls.collection().create_index("images.image_public_id")

    # Generate unique product code
    @staticmethod
    def generate_product_code():
        counter = get_db()["counters"].find_one_and_update(
            {"_id": "product_code"},
            {"$inc": {"sequence": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER
        )

        return f"PRD{counter['sequence']:04d}"

    # Generate unique product slug
    @staticmethod
    def generate_product_slug(name, exclude_id=None):
        base_slug = slugify(name) or "product"
        product_slug = base_slug
        counter = 2

        while True:
            query = {"product_slug": product_slug}

            if exclude_id is not None:
                query["_id"] = {
                    "$ne": ObjectId(exclude_id)
                }

            if not Products.collection().find_one(query):
                return product_slug

            product_slug = f"{base_slug}-{counter}"
            counter += 1

    # Validate and convert product prices
    @staticmethod
    def validate_prices(price, discount_price=None):

        try:
            price = Decimal(str(price))

            if not price.is_finite() or price <= 0:
                raise ValueError(
                    "Product price must be greater than zero."
                )

            if price != price.quantize(Decimal("0.01")):
                raise ValueError(
                    "Price cannot have more than two decimal places."
                )

            if discount_price is not None and discount_price != "":
                discount_price = Decimal(str(discount_price))

                if not discount_price.is_finite():
                    raise ValueError("Invalid discount price.")

                if discount_price <= 0:
                    raise ValueError(
                        "Discount price must be greater than zero."
                    )

                if discount_price >= price:
                    raise ValueError(
                        "Discount price must be less than product price."
                    )

                if discount_price != discount_price.quantize(
                    Decimal("0.01")
                ):
                    raise ValueError(
                        "Discount price cannot have more than two decimal places."
                    )

            else:
                discount_price = None

            return (
                Decimal128(price.quantize(Decimal("0.01"))),
                Decimal128(discount_price.quantize(Decimal("0.01")))
                if discount_price is not None
                else None
            )

        except (InvalidOperation, TypeError, OverflowError):
            raise ValueError("Invalid product price.")

    # Validate selected categories; retain previously assigned inactive categories.
    @staticmethod
    def validate_categories(category_ids, existing_ids=(), require_active=False):
        if not isinstance(category_ids, (list, tuple)) or not category_ids:
            raise ValueError("Select at least one category.")
        if any(not ObjectId.is_valid(value) for value in category_ids):
            raise ValueError("Invalid category ID.")

        ids = list(dict.fromkeys(ObjectId(value) for value in category_ids))
        existing = set(existing_ids)
        found = {
            row["_id"]: row["status"]
            for row in Categories.collection().find(
                {"_id": {"$in": ids}}, {"status": 1}
            )
        }

        for category_id in ids:
            status = found.get(category_id)
            if status not in ("active", "inactive"):
                raise ValueError("A selected category is missing or deleted.")
            if status != "active" and category_id not in existing:
                raise ValueError("Newly assigned categories must be active.")

        if require_active and not any(found[cid] == "active" for cid in ids):
            raise ValueError("An active product needs at least one active category.")

        return ids

    # Validate product images
    @staticmethod
    def validate_images(images, status="active"):

        if not isinstance(images, list):
            raise ValueError("Product images must be a list.")

        if status == "active" and not images:
            raise ValueError(
                "An active product must have at least one image."
            )

        public_ids = set()

        for image in images:

            if not isinstance(image, dict):
                raise ValueError("Invalid product image format.")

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
                raise ValueError("Duplicate product image.")

            public_ids.add(image_public_id)

        return images

    # Create new product
    @staticmethod
    def create(
        product_code,
        category_ids,
        name,
        price,
        created_by,
        description="",
        discount_price=None,
        images=None,
        is_featured=False,
        status="active"
    ):

        name = name.strip()

        if not name:
            raise ValueError("Product name is required.")

        if status not in ("active", "inactive"):
            raise ValueError("Invalid product status.")

        if not isinstance(is_featured, bool):
            raise ValueError("Invalid featured value.")

        if not ObjectId.is_valid(created_by):
            raise ValueError("Invalid creator ID.")

        category_ids = Products.validate_categories(category_ids, require_active=True)

        price, discount_price = Products.validate_prices(
            price,
            discount_price
        )

        images = Products.validate_images(
            images if images is not None else [],
            status
        )

        now = datetime.now(timezone.utc)

        data = {
            "product_code": product_code,
            "category_ids": category_ids,
            "name": name,
            "product_slug": Products.generate_product_slug(name),
            "description": description.strip(),
            "price": price,
            "discount_price": discount_price,
            "images": images,
            "is_featured": is_featured,
            "status": status,
            "created_by": ObjectId(created_by),
            "updated_by": ObjectId(created_by),
            "created_at": now,
            "updated_at": now
        }

        try:
            result = Products.collection().insert_one(data)

            data["_id"] = result.inserted_id

            return Products(data)

        except DuplicateKeyError:
            raise ValueError(
                "Product code or slug already exists. Please retry."
            )

    # Get product by ID
    @staticmethod
    def get_by_id(product_id):

        if not ObjectId.is_valid(product_id):
            return None

        data = Products.collection().find_one({
            "_id": ObjectId(product_id)
        })

        return Products(data) if data else None

    # Get product by code
    @staticmethod
    def get_by_code(product_code):

        data = Products.collection().find_one({
            "product_code": product_code
        })

        return Products(data) if data else None

    # Get product by slug
    @staticmethod
    def get_by_slug(product_slug):

        data = Products.collection().find_one({
            "product_slug": product_slug
        })

        return Products(data) if data else None

    # Get all products
    @staticmethod
    def get_all(
        status=None,
        category_id=None,
        is_featured=None,
        include_deleted=False,
        category_ids=None
    ):

        query = {}

        if status is not None:

            if status not in STATUSES:
                raise ValueError("Invalid product status.")

            query["status"] = status

        elif not include_deleted:
            query["status"] = {"$ne": "deleted"}

        if category_id is not None and category_ids is not None:
            raise ValueError("Use category_id or category_ids, not both.")
        if category_id is not None:
            category_ids = [category_id]
        if category_ids is not None:
            if not isinstance(category_ids, (list, tuple)) or any(
                not ObjectId.is_valid(value) for value in category_ids
            ):
                raise ValueError("Invalid category ID.")
            query.update(category_membership_query(
                [ObjectId(value) for value in category_ids]
            ))

        if is_featured is not None:

            if not isinstance(is_featured, bool):
                raise ValueError("Invalid featured value.")

            query["is_featured"] = is_featured

        products = Products.collection().find(query).sort(
            "created_at", -1
        )

        return [Products(product) for product in products]

    # Update product
    @staticmethod
    def update(product_id, updated_by, **kwargs):

        if not ObjectId.is_valid(product_id):
            raise ValueError("Invalid product ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        product = Products.get_by_id(product_id)

        if not product:
            raise ValueError("Product not found.")

        if product.is_deleted:
            raise ValueError("Deleted products cannot be updated.")

        allowed_fields = {
            "category_ids",
            "name",
            "description",
            "price",
            "discount_price",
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
            return product

        # Validate product name
        if "name" in update_data:

            name = update_data["name"].strip()

            if not name:
                raise ValueError("Product name is required.")

            update_data["name"] = name

            if name != product.name:
                update_data["product_slug"] = (
                    Products.generate_product_slug(
                        name,
                        exclude_id=product_id
                    )
                )

        # Validate description
        if "description" in update_data:
            update_data["description"] = (
                update_data["description"].strip()
            )

        # Validate prices
        if "price" in update_data or "discount_price" in update_data:

            price = update_data.get(
                "price",
                product.price
            )

            discount_price = update_data.get(
                "discount_price",
                product.discount_price
            )

            price, discount_price = Products.validate_prices(
                price,
                discount_price
            )

            update_data["price"] = price
            update_data["discount_price"] = discount_price

        # Validate featured value
        if "is_featured" in update_data:

            if not isinstance(update_data["is_featured"], bool):
                raise ValueError("Invalid featured value.")

        # Validate status
        if "status" in update_data:

            if update_data["status"] not in ("active", "inactive"):
                raise ValueError("Invalid product status.")

        final_status = update_data.get(
            "status",
            product.status
        )

        # A product always has at least one valid category. Active products
        # need at least one active category; already assigned inactive ones can remain.
        update_data["category_ids"] = Products.validate_categories(
            update_data.get("category_ids", product.category_ids),
            existing_ids=product.category_ids,
            require_active=(final_status == "active")
        )

        # Validate final image list
        final_images = update_data.get(
            "images",
            product.images
        )

        Products.validate_images(
            final_images,
            final_status
        )

        # Update audit fields
        update_data["updated_by"] = ObjectId(updated_by)
        update_data["updated_at"] = datetime.now(timezone.utc)

        try:
            data = Products.collection().find_one_and_update(
                {
                    "_id": ObjectId(product_id),
                    "status": {"$ne": "deleted"}
                },
                {"$set": update_data, "$unset": {"category_id": ""}},
                return_document=ReturnDocument.AFTER
            )

            if not data:
                raise ValueError("Product is no longer available.")

            return Products(data)

        except DuplicateKeyError:
            raise ValueError(
                "Product slug already exists. Please retry."
            )

    # Soft delete product
    @staticmethod
    def delete(product_id, updated_by):

        if not ObjectId.is_valid(product_id):
            raise ValueError("Invalid product ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = Products.collection().find_one_and_update(
            {
                "_id": ObjectId(product_id),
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
                "Product not found or already deleted."
            )

        return Products(data)

    # Restore deleted product
    @staticmethod
    def restore(product_id, updated_by):

        if not ObjectId.is_valid(product_id):
            raise ValueError("Invalid product ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = Products.collection().find_one_and_update(
            {
                "_id": ObjectId(product_id),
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
                "Deleted product not found."
            )

        return Products(data)

    # Convert product to dictionary
    def to_dict(self):

        return {
            "id": self.id,
            "product_code": self.product_code,
            "category_ids": [str(category_id) for category_id in self.category_ids],
            "name": self.name,
            "product_slug": self.product_slug,
            "description": self.description,
            "price": str(self.price),
            "discount_price": (
                str(self.discount_price)
                if self.discount_price is not None
                else None
            ),
            "selling_price": str(self.selling_price),
            "discount_percentage": self.discount_percentage,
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
        return f"<Product: {self.product_code} - {self.name}>"
