from flask import Flask, render_template, current_app, session
from flask_login import LoginManager
from pymongo import MongoClient
from config import Config
import firebase_admin
from firebase_admin import credentials
import cloudinary
from flask_wtf.csrf import CSRFProtect


# Initialize Flask extensions
login_manager = LoginManager()
csrf = CSRFProtect()

# Get MongoDB database (helper function)
def get_db():
    return current_app.extensions["mongo_db"]

def create_app():
    # Create a Flask instance
    app = Flask(__name__)
    
    # Load application configurations
    app.config.from_object(Config)

    # Firebase Setup
    try:
        firebase_admin.get_app()
    except ValueError:
        cred_path = app.config["FIREBASE_CRED_PATH"]
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)

    # Cloudinary Setup
    cloudinary.config(
        cloud_name=app.config["CLOUDINARY_CLOUD_NAME"],
        api_key=app.config["CLOUDINARY_API_KEY"],
        api_secret=app.config["CLOUDINARY_API_SECRET"],
        secure=True
    )

    # Init database
    mongo_client =  MongoClient(
        app.config['MONGO_URI'],
        serverSelectionTimeoutMS=5000,
        tz_aware=True
    )

    # Verify MongoDB connection
    mongo_client.admin.command("ping")

    # Store MongoDB client and databse
    app.extensions["mongo_client"] = mongo_client
    app.extensions["mongo_db"] = mongo_client.get_default_database()

    print("\nMongoDB connected ✅") # remove for prod

    with app.app_context():
        # Initialize database records
        from .models import (
            Users,
            Categories,
            Products,
            CustomizedProducts,
            Reviews
        )
        
        from .seed import initialize_admin

        # Create collection indexes
        Users.create_indexes()
        Categories.create_indexes()
        Products.create_indexes()
        CustomizedProducts.create_indexes()
        Reviews.create_indexes()

        # Initialize default admin
        initialize_admin()


    # Import route blueprints
    from .routes.client import client
    from .routes.auth import auth
    from .routes.dashboard import dashboard
    from .routes.categories import categories
    from .routes.products import products
    from .routes.customized_products import customized_products
    from .routes.reviews import reviews

    # Register route blueprints
    app.register_blueprint(client, url_prefix='/')
    app.register_blueprint(auth, url_prefix='/')
    app.register_blueprint(dashboard, url_prefix='/')
    app.register_blueprint(categories, url_prefix='/categories')
    app.register_blueprint(products, url_prefix='/products')
    app.register_blueprint(customized_products, url_prefix='/customized-products')
    app.register_blueprint(reviews, url_prefix='/reviews')

    # Initialize Flask extensions
    login_manager.init_app(app)
    csrf.init_app(app)
    
    # Login manager config
    # Flask-Login configuration
    login_manager.login_view = 'auth.login'

    # Unauthorized access flash message
    login_manager.login_message = "Please sign in to access this page."
    login_manager.login_message_category = "warning"

    # Session refresh flash message
    login_manager.needs_refresh_message = "Please sign in again to continue."
    login_manager.needs_refresh_message_category = "warning"

    # Load users
    @login_manager.user_loader
    def load_user(user_id):
        from .utils.account_utils import load_session_user
        return load_session_user(user_id, session.get("session_version", 0))

    # Create custom error pages
    # Bad request
    @app.errorhandler(400)
    def bad_request(e):
        return render_template ('errors/400.html'), 400

    # Unauthorized
    @app.errorhandler(401)
    def unauthorized(e):
        return render_template ('errors/401.html'), 401

    # Forbidden
    @app.errorhandler(403)
    def forbidden(e):
        return render_template ('errors/403.html'), 403
    
    # Not found
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template ('errors/404.html'), 404

    # Method Not Allowed
    @app.errorhandler(405)
    def method_not_allowed(e):
        return render_template ('errors/405.html'), 405

    # Content Too Large
    @app.errorhandler(413)
    def content_too_large(e):
        return render_template ('errors/413.html'), 413

    # Internal server
    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template ('errors/500.html'), 500
    
    return app
