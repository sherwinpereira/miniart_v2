import os
from dotenv import load_dotenv


load_dotenv()


class Config:
    # Flask app configs
    FLASK_DEBUG = os.environ.get('FLASK_DEBUG')
    FLASK_ENV = os.environ.get('FLASK_ENV')
    FLASK_APP = os.environ.get('FLASK_APP')
    SECRET_KEY = os.environ.get('SECRET_KEY')

    # Firebase init configs
    FIREBASE_CRED_PATH = os.environ.get('FIREBASE_CRED_PATH')
    FIREBASE_API_KEY = os.environ.get('FIREBASE_API_KEY')
    FIREBASE_AUTH_DOMAIN = os.environ.get('FIREBASE_AUTH_DOMAIN')

    # Mongo db configs
    MONGO_URI = os.environ.get('MONGO_URI')     # dev use only (remove for prod)
    # MONGO_PASS = os.environ.get('MONGO_PASS')
    # MONGO_URI = f'mongodb+srv://bravestorm:{MONGO_PASS}@miniart-cluster.jb3svne.mongodb.net/?appName=miniart-cluster'

    # Cloudinary configs
    CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET")

    # Cloudinary image configurations
    CLOUDINARY_ROOT_FOLDER = "miniart_app_v2"
    ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
    MAX_PRODUCT_IMAGES = 10
    MAX_CUSTOMIZED_PRODUCT_IMAGES = 5
    MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB per image
    MAX_CONTENT_LENGTH = 55 * 1024 * 1024  # Maximum request size (55 MB)

    # Default admin configs
    ADMIN_FULLNAME = os.environ.get("ADMIN_FULLNAME")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL")
    ADMIN_PASS = os.environ.get("ADMIN_PASS")
