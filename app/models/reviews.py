from datetime import datetime, timezone
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from .. import get_db
from .enums import REVIEW_STATUSES


# ----- Reviews Model -----
class Reviews:
    def __init__(self, data):
        self.id = str(data["_id"])
        self.review_code = data["review_code"]
        self.customer_name = data["customer_name"]
        self.rating = data["rating"]
        self.comment = data["comment"]
        self.status = data["status"]
        self.approved_by = data.get("approved_by")
        self.approved_at = data.get("approved_at")
        self.updated_by = data.get("updated_by")
        self.created_at = data["created_at"]
        self.updated_at = data["updated_at"]

    # Get reviews collection
    @staticmethod
    def collection():
        return get_db()["reviews"]

    # Check if review is pending
    @property
    def is_pending(self):
        return self.status == "pending"

    # Check if review is published
    @property
    def is_published(self):
        return self.status == "published"

    # Check if review is hidden
    @property
    def is_hidden(self):
        return self.status == "hidden"

    # Check if review is deleted
    @property
    def is_deleted(self):
        return self.status == "deleted"

    # Create review indexes
    @classmethod
    def create_indexes(cls):
        cls.collection().create_index(
            "review_code",
            unique=True
        )
        cls.collection().create_index("customer_name")
        cls.collection().create_index("rating")
        cls.collection().create_index("status")
        cls.collection().create_index([
            ("status", 1),
            ("rating", 1)
        ])
        cls.collection().create_index([
            ("status", 1),
            ("created_at", -1)
        ])

    # Generate unique review code
    @staticmethod
    def generate_review_code():
        counter = get_db()["counters"].find_one_and_update(
            {"_id": "review_code"},
            {"$inc": {"sequence": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER
        )

        return f"REV{counter['sequence']:04d}"

    # Validate customer name
    @staticmethod
    def validate_customer_name(customer_name):

        if not isinstance(customer_name, str):
            raise ValueError("Invalid customer name.")

        customer_name = customer_name.strip()

        if not customer_name:
            raise ValueError("Customer name is required.")

        if len(customer_name) > 100:
            raise ValueError(
                "Customer name cannot exceed 100 characters."
            )

        return customer_name

    # Validate review rating
    @staticmethod
    def validate_rating(rating):

        if isinstance(rating, bool):
            raise ValueError("Invalid review rating.")

        if isinstance(rating, str):
            rating = rating.strip()

            if rating not in ("1", "2", "3", "4", "5"):
                raise ValueError(
                    "Rating must be an integer between 1 and 5."
                )

            rating = int(rating)

        if not isinstance(rating, int):
            raise ValueError(
                "Rating must be an integer between 1 and 5."
            )

        if rating < 1 or rating > 5:
            raise ValueError(
                "Rating must be between 1 and 5."
            )

        return rating

    # Validate review comment
    @staticmethod
    def validate_comment(comment):

        if not isinstance(comment, str):
            raise ValueError("Invalid review comment.")

        comment = comment.strip()

        if not comment:
            raise ValueError("Review comment is required.")

        if len(comment) > 1000:
            raise ValueError(
                "Review comment cannot exceed 1000 characters."
            )

        return comment

    # Create new review
    @staticmethod
    def create(
        customer_name,
        rating,
        comment
    ):

        customer_name = Reviews.validate_customer_name(
            customer_name
        )

        rating = Reviews.validate_rating(rating)

        comment = Reviews.validate_comment(comment)

        review_code = Reviews.generate_review_code()

        now = datetime.now(timezone.utc)

        data = {
            "review_code": review_code,
            "customer_name": customer_name,
            "rating": rating,
            "comment": comment,
            "status": "pending",
            "approved_by": None,
            "approved_at": None,
            "updated_by": None,
            "created_at": now,
            "updated_at": now
        }

        try:

            result = Reviews.collection().insert_one(data)

            data["_id"] = result.inserted_id

            return Reviews(data)

        except DuplicateKeyError:

            raise ValueError(
                "Review code already exists. Please retry."
            )

    # Get review by ID
    @staticmethod
    def get_by_id(review_id):

        if not ObjectId.is_valid(review_id):
            return None

        data = Reviews.collection().find_one({
            "_id": ObjectId(review_id)
        })

        return Reviews(data) if data else None

    # Get review by code
    @staticmethod
    def get_by_code(review_code):

        data = Reviews.collection().find_one({
            "review_code": review_code
        })

        return Reviews(data) if data else None

    # Get all reviews
    @staticmethod
    def get_all(
        status=None,
        rating=None,
        include_deleted=False
    ):

        query = {}

        if status is not None:

            if status not in REVIEW_STATUSES:
                raise ValueError("Invalid review status.")

            query["status"] = status

        elif not include_deleted:

            query["status"] = {"$ne": "deleted"}

        if rating is not None:

            query["rating"] = Reviews.validate_rating(
                rating
            )

        reviews = Reviews.collection().find(query).sort(
            "created_at", -1
        )

        return [Reviews(review) for review in reviews]

    # Get published reviews
    @staticmethod
    def get_published():

        return Reviews.get_all(status="published")

    # Publish or republish review
    @staticmethod
    def publish(review_id, approved_by):

        if not ObjectId.is_valid(review_id):
            raise ValueError("Invalid review ID.")

        if not ObjectId.is_valid(approved_by):
            raise ValueError("Invalid approver ID.")

        now = datetime.now(timezone.utc)

        data = Reviews.collection().find_one_and_update(
            {
                "_id": ObjectId(review_id),
                "status": {
                    "$in": ["pending", "hidden"]
                }
            },
            {
                "$set": {
                    "status": "published",
                    "approved_by": ObjectId(approved_by),
                    "approved_at": now,
                    "updated_by": ObjectId(approved_by),
                    "updated_at": now
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not data:
            raise ValueError(
                "Review not found or cannot be published."
            )

        return Reviews(data)

    # Hide review
    @staticmethod
    def hide(review_id, updated_by):

        if not ObjectId.is_valid(review_id):
            raise ValueError("Invalid review ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = Reviews.collection().find_one_and_update(
            {
                "_id": ObjectId(review_id),
                "status": {
                    "$in": ["pending", "published"]
                }
            },
            {
                "$set": {
                    "status": "hidden",
                    "updated_by": ObjectId(updated_by),
                    "updated_at": datetime.now(timezone.utc)
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not data:
            raise ValueError(
                "Review not found or cannot be hidden."
            )

        return Reviews(data)

    # Soft delete review
    @staticmethod
    def delete(review_id, updated_by):

        if not ObjectId.is_valid(review_id):
            raise ValueError("Invalid review ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = Reviews.collection().find_one_and_update(
            {
                "_id": ObjectId(review_id),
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
                "Review not found or already deleted."
            )

        return Reviews(data)

    # Restore deleted review
    @staticmethod
    def restore(review_id, updated_by):

        if not ObjectId.is_valid(review_id):
            raise ValueError("Invalid review ID.")

        if not ObjectId.is_valid(updated_by):
            raise ValueError("Invalid updater ID.")

        data = Reviews.collection().find_one_and_update(
            {
                "_id": ObjectId(review_id),
                "status": "deleted"
            },
            {
                "$set": {
                    "status": "pending",
                    "approved_by": None,
                    "approved_at": None,
                    "updated_by": ObjectId(updated_by),
                    "updated_at": datetime.now(timezone.utc)
                }
            },
            return_document=ReturnDocument.AFTER
        )

        if not data:
            raise ValueError("Deleted review not found.")

        return Reviews(data)

    # Get review count
    @staticmethod
    def get_count(status=None):

        query = {}

        if status is not None:

            if status not in REVIEW_STATUSES:
                raise ValueError("Invalid review status.")

            query["status"] = status

        else:

            query["status"] = {"$ne": "deleted"}

        return Reviews.collection().count_documents(query)

    # Get published review statistics
    @staticmethod
    def get_rating_summary():

        pipeline = [
            {
                "$match": {
                    "status": "published"
                }
            },
            {
                "$group": {
                    "_id": "$rating",
                    "count": {"$sum": 1}
                }
            }
        ]

        results = Reviews.collection().aggregate(pipeline)

        distribution = {
            1: 0,
            2: 0,
            3: 0,
            4: 0,
            5: 0
        }

        for result in results:

            distribution[result["_id"]] = result["count"]

        total_reviews = sum(distribution.values())

        total_rating = sum(
            rating * count
            for rating, count in distribution.items()
        )

        average_rating = (
            round(total_rating / total_reviews, 1)
            if total_reviews
            else 0.0
        )

        return {
            "total_reviews": total_reviews,
            "average_rating": average_rating,
            "rating_distribution": distribution
        }

    # Convert review to dictionary
    def to_dict(self):

        return {
            "id": self.id,
            "review_code": self.review_code,
            "customer_name": self.customer_name,
            "rating": self.rating,
            "comment": self.comment,
            "status": self.status,
            "approved_by": (
                str(self.approved_by)
                if self.approved_by is not None
                else None
            ),
            "approved_at": (
                self.approved_at.isoformat()
                if self.approved_at is not None
                else None
            ),
            "updated_by": (
                str(self.updated_by)
                if self.updated_by is not None
                else None
            ),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }

    # Create a string
    def __repr__(self):
        return (
            f"<Review: {self.review_code} - "
            f"{self.customer_name} ({self.rating}/5)>"
        )
