"""Public storefront routes. Staff blueprints and existing models are unchanged."""
import os
import re
from collections import Counter
from math import ceil
from urllib.parse import quote, urlsplit

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from ..models import Categories, Products, CustomizedProducts, Reviews
from ..utils.audit_utils import to_ist
from .. import client_content
from ..client_content import MAKER_MESSAGE, MILESTONES, ACTIVITIES, GALLERY

client = Blueprint("client", __name__)
REVIEW_PAGE_SIZE = 12
GENERAL_MESSAGE = "Hello MINIART! I'd like to enquire about your handcrafted products and customized creations."


def setting(key):
    value = current_app.config.get(key)
    if value is None:
        value = os.environ.get(key, getattr(client_content, key, ""))
    return str(value or "").strip()


def safe_https(value):
    """Allow only HTTPS links with a host (not javascript or local schemes)."""
    try:
        parts = urlsplit(value)
        return value if parts.scheme == "https" and parts.hostname and not parts.username and not parts.password else ""
    except (ValueError, TypeError, AttributeError):
        return ""


def whatsapp_number():
    number = re.sub(r"[+\s()-]", "", setting("MINIART_WHATSAPP_NUMBER"))
    return number if re.fullmatch(r"[1-9][0-9]{7,14}", number) else ""


def whatsapp_url(message=GENERAL_MESSAGE):
    number = whatsapp_number()
    return "https://wa.me/" + number + "?text=" + quote(message, safe="") if number else ""


def media_url(value):
    """Editorial assets are trusted, locally configured paths or HTTPS URLs."""
    if not value:
        return ""
    if safe_https(value):
        return value
    if isinstance(value, str) and value.startswith("images/client/editorial/") and ".." not in value.split("/"):
        return url_for("static", filename=value)
    return ""


def money(value):
    # Do not discard real paise from stored Decimal128/Decimal prices.
    return f"₹{value:,.2f}"


@client.context_processor
def storefront_globals():
    instagram = safe_https(setting("MINIART_INSTAGRAM_URL"))
    if instagram and urlsplit(instagram).hostname not in ("instagram.com", "www.instagram.com"):
        instagram = ""
    return {
        "whatsapp_number": whatsapp_number(),
        "whatsapp_url": whatsapp_url,
        "general_message": GENERAL_MESSAGE,
        "instagram_url": instagram,
        "contact_email": setting("MINIART_CONTACT_EMAIL"),
        "money": money,
        "media_url": media_url,
        "safe_https": safe_https,
        "to_ist": to_ist,
    }


def public_catalogue():
    categories = Categories.get_all(status="active")
    category_map = {category.id: category for category in categories}
    # A product remains public if at least one associated category is active.
    products = [
        product for product in Products.get_all(status="active")
        if any(str(category_id) in category_map for category_id in product.category_ids)
    ]
    counts = Counter(
        str(category_id)
        for product in products
        for category_id in product.category_ids
        if str(category_id) in category_map
    )
    return categories, category_map, products, counts


@client.route("/")
def home():
    categories, category_map, products, counts = public_catalogue()
    featured = [product for product in products if product.is_featured][:4]
    featured_customized = CustomizedProducts.get_all(status="active", is_featured=True)[:4]
    latest = (products[:4] if not featured and not featured_customized else [])
    return render_template(
        "pages/client/home.html", nav="home", categories=categories[:4],
        category_map=category_map, counts=counts, featured=featured,
        featured_customized=featured_customized, latest=latest
    )


@client.route("/store")
@client.route("/store/<category_slug>")
def store(category_slug=None):
    categories, category_map, products, counts = public_catalogue()
    selected = None
    if category_slug:
        selected = next((c for c in categories if c.category_slug == category_slug), None)
        if selected is None:
            abort(404)
        products = [p for p in products if selected.id in map(str, p.category_ids)]

    query = request.args.get("q", "").strip()[:120]
    sort = request.args.get("sort", "newest")
    if sort not in {"newest", "featured", "price-asc", "price-desc", "name"}:
        sort = "newest"
    if query:
        needle = query.casefold()
        products = [
            p for p in products
            if needle in (p.name + " " + " ".join(
                category_map[str(cid)].name for cid in p.category_ids
                if str(cid) in category_map
            )).casefold()
        ]
    if sort == "price-asc":
        products.sort(key=lambda p: p.selling_price)
    elif sort == "price-desc":
        products.sort(key=lambda p: p.selling_price, reverse=True)
    elif sort == "name":
        products.sort(key=lambda p: p.name.casefold())
    elif sort == "featured":
        products.sort(key=lambda p: (p.is_featured, p.created_at), reverse=True)
    else:
        products.sort(key=lambda p: p.created_at, reverse=True)

    return render_template(
        "pages/client/store.html", nav="store", categories=categories,
        category_map=category_map, counts=counts, products=products,
        selected=selected, query=query, sort=sort,
    )


@client.route("/store/products/<product_slug>")
def product(product_slug):
    item = Products.get_by_slug(product_slug)
    if not item or not item.is_active:
        abort(404)
    category_map = {c.id: c for c in Categories.get_all(status="active")}
    active_categories = [
        category_map[str(cid)] for cid in item.category_ids
        if str(cid) in category_map
    ]
    if not active_categories:
        abort(404)

    # Use the first active association for a stable breadcrumb. Show all
    # public associations on the detail page and find related products once.
    category = active_categories[0]
    related = [
        p for p in Products.get_all(
            status="active", category_ids=[c.id for c in active_categories]
        )
        if p.id != item.id
    ][:4]
    message = f"Hello MINIART! I'm interested in {item.name} ({item.product_code}, {money(item.selling_price)}). Could we discuss availability, personalization and ordering?"
    return render_template(
        "pages/client/detail.html", nav="store", item=item, custom=False,
        category=category, active_categories=active_categories,
        category_map=category_map, related=related,
        message=message,
    )


@client.route("/customized-creations")
def customized():
    creations = CustomizedProducts.get_all(status="active")
    creations.sort(key=lambda p: not p.is_featured)
    return render_template("pages/client/customized.html", nav="customized", creations=creations)


@client.route("/customized-creations/<creation_slug>")
def creation(creation_slug):
    item = CustomizedProducts.get_by_slug(creation_slug)
    if not item or not item.is_active:
        abort(404)
    related = [p for p in CustomizedProducts.get_all(status="active") if p.id != item.id][:3]
    message = f"Hello MINIART! I'd like to enquire about a customized creation similar to {item.name} ({item.customized_product_code}). Could we discuss the design, price and timing?"
    return render_template(
        "pages/client/detail.html", nav="customized", item=item, custom=True,
        related=related, message=message,
    )


# /reviews/ remains the authenticated staff moderation module.
@client.route("/customer-reviews", methods=["GET", "POST"])
def reviews():
    form = {"customer_name": "", "rating": "", "comment": ""}
    error = None
    if request.method == "POST":
        form = {key: request.form.get(key, "").strip() for key in form}
        # A basic honeypot, in addition to app-wide Flask-WTF CSRF.
        # Production should also use shared rate limiting or CAPTCHA if needed.
        if request.form.get("website"):
            error = "Your review could not be submitted. Please try again."
        else:
            try:
                Reviews.create(
                    customer_name=form["customer_name"],
                    rating=form["rating"], comment=form["comment"],
                )
            except ValueError as exc:
                error = str(exc)
            else:
                flash("Thank you! Your review has been submitted for moderation.", "success")
                return redirect(url_for("client.reviews"), code=303)

    summary = Reviews.get_rating_summary()
    pages = max(1, ceil(summary["total_reviews"] / REVIEW_PAGE_SIZE))
    page = request.args.get("page", 1, type=int)
    if page < 1 or page > pages:
        abort(404)
    # Only published fields are rendered; no approval/audit details are sent.
    docs = (Reviews.collection().find({"status": "published"})
            .sort([("created_at", -1), ("_id", -1)])
            .skip((page - 1) * REVIEW_PAGE_SIZE).limit(REVIEW_PAGE_SIZE))
    entries = [Reviews(doc) for doc in docs]
    return render_template(
        "pages/client/reviews.html", nav="reviews", summary=summary,
        reviews=entries, page=page, pages=pages, form=form, error=error,
    ), 400 if error else 200


@client.route("/about")
def about():
    return render_template(
        "pages/client/about.html", nav="about", maker_message=MAKER_MESSAGE,
        milestones=MILESTONES, activities=ACTIVITIES, gallery=GALLERY,
    )
