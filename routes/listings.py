# routes/listings.py
# Contains API routes related to marketplace listings.
# Handles requests for creating listings, retrieving all listings,
# retrieving a specific listing, and deleting a listing.

import base64
import binascii
import logging
from decimal import Decimal, InvalidOperation

import flask
from uuid import uuid4
from database.azure_storage import AzureBlobStorage
from database.queries.listing import insert_listing, get_all_listings, get_listing, delete_listing
from routes.validation import ValidationError, clean_text, clean_user_id, error_response

app = flask.Blueprint('listings', __name__)
logger = logging.getLogger(__name__)

MAX_PRICE = Decimal("1000000")


def _clean_price(value):
    if isinstance(value, bool):
        raise ValidationError("item_price must be a number")
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationError("item_price must be a number")
    if not price.is_finite() or price < 0 or price >= MAX_PRICE:
        raise ValidationError("item_price must be between 0 and 999,999.99")
    return price.quantize(Decimal("0.01"))


def _image_blob_name(image_bytes):
    """Pick a file extension from the image's signature; default to .jpg."""
    if image_bytes.startswith(b"\x89PNG"):
        extension = "png"
    elif image_bytes[:6] in (b"GIF87a", b"GIF89a"):
        extension = "gif"
    elif image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        extension = "webp"
    else:
        extension = "jpg"
    return f"{uuid4()}.{extension}"


@app.route('/listings', methods=['POST'])
def create_listing():
    """
    Create a new marketplace listing.
    Expects JSON data with listing details in the request body.
    Returns the created listing as JSON.
    """

    # Extract listing data from the request
    data = flask.request.get_json(silent=True)
    required_fields = (
        'item_name',
        'item_description',
        'item_price',
        'item_type',
        'seller_id',
        'image_data',
    )
    if not isinstance(data, dict):
        return error_response("JSON request body is required", 400)

    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return flask.jsonify({"error": "Missing required fields", "fields": missing_fields}), 400

    if not isinstance(data['image_data'], str) or not data['image_data']:
        return error_response("image_data must be a non-empty string", 400)

    encoded_image = data['image_data']
    if encoded_image.startswith('data:') and ',' in encoded_image:
        encoded_image = encoded_image.split(',', 1)[1]
    try:
        image_bytes = base64.b64decode(encoded_image, validate=True)
    except (binascii.Error, ValueError):
        return error_response("image_data must be valid Base64", 400)

    try:
        item_name = clean_text(data.get('item_name'), 'item_name', 255)
        item_description = clean_text(data.get('item_description'), 'item_description', 2000)
        item_price = _clean_price(data.get('item_price'))
        item_type = clean_text(data.get('item_type'), 'item_type', 100)
        seller_id = clean_user_id(data.get('seller_id'), 'seller_id')
    except ValidationError as error:
        return error_response(error.message, error.status)

    azure_storage = AzureBlobStorage()
    image_blob_name = _image_blob_name(image_bytes)
    image_url = azure_storage.upload_image(image_blob_name, image_bytes)

    # Insert the listing into the database; remove the uploaded image if that fails
    try:
        item_id = insert_listing(item_name, item_description, item_price, item_type, seller_id, image_url, image_blob_name)
    except Exception:
        try:
            azure_storage.delete_image(image_blob_name)
        except Exception:
            logger.exception("Could not clean up image %s after failed insert", image_blob_name)
        raise

    # Return the created listing as JSON
    return flask.jsonify({
        "item_id": item_id,
        "item_name": item_name,
        "item_description": item_description,
        "item_price": float(item_price),
        "item_type": item_type,
        "seller_id": seller_id,
        "image_url": image_url,
        "image_blob_name": image_blob_name
    }), 201


@app.route('/listings', methods=['GET'])
def return_all_listings():
    """
    Retrieve all marketplace listings.
    Returns a list of listings as JSON.
    """
    return flask.jsonify(get_all_listings()), 200


@app.route('/listings/<int:item_id>', methods=['GET'])
def return_listing(item_id):
    """Retrieve a single listing by ID."""
    listing = get_listing(item_id)
    if listing is None:
        return error_response("Listing not found", 404)
    return flask.jsonify(listing), 200


@app.route('/listings/<int:item_id>', methods=['DELETE'])
def remove_listing(item_id):
    """
    Delete a listing. Only the seller who posted it may delete it.
    Expects ?user_id=<student id>.
    """
    try:
        user_id = clean_user_id(flask.request.args.get('user_id'))
    except ValidationError as error:
        return error_response(error.message, error.status)

    listing = get_listing(item_id)
    if listing is None:
        return error_response("Listing not found", 404)
    if listing.get('Seller_ID') != user_id:
        return error_response("Only the seller can delete this listing", 403)

    delete_listing(item_id)

    blob_name = listing.get('Image_Blob_Name')
    if blob_name:
        try:
            AzureBlobStorage().delete_image(blob_name)
        except Exception:
            # The listing is already gone; a leftover image is harmless.
            logger.exception("Could not delete image %s for listing %s", blob_name, item_id)

    return '', 204


@app.route('/listing/<int:item_id>', methods=['GET'])
def listing_page(item_id):
    """Render the listing detail page. Data is loaded by static/js/listing.js."""
    return flask.render_template('listing.html', item_id=item_id)
