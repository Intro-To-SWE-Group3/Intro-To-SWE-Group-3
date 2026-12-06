# app.py
# Main Flask application entry point.
# Creates and configures the Flask app, registers all API routes,
# enables any shared settings such as CORS, and starts the backend server.

import logging

import flask
import pyodbc
from azure.core.exceptions import AzureError
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.exceptions import HTTPException

load_dotenv(override=True)

from routes.listings import app as listings_blueprint
from routes.comments import comments_bp
from routes.messages import messages_api
from routes.messages_ui import messages_bp
from routes.homepage import app as homepage_blueprint

logger = logging.getLogger(__name__)

app = flask.Flask(__name__)
# Listing photos are sent as Base64 JSON, which is ~33% larger than the file itself.
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

app.register_blueprint(listings_blueprint)
app.register_blueprint(comments_bp)
app.register_blueprint(messages_api)
app.register_blueprint(messages_bp)
app.register_blueprint(homepage_blueprint)

CORS(app)

# Keep this endpoint name for templates that link to "homepage".
@app.route("/", methods=["GET"])
def homepage():
    return flask.render_template("index.html")

@app.route("/create", methods=["GET"])
def create_listing():
    return flask.render_template("create.html")


# ---------- Error handling: API callers always get a JSON {"error": ...} body ----------

@app.errorhandler(HTTPException)
def handle_http_error(error):
    if error.code == 413:
        return flask.jsonify({"error": "That upload is too large. Please choose an image under 10 MB."}), 413
    # Browsers navigating to a page get the normal HTML error page; fetch() calls get JSON.
    if flask.request.accept_mimetypes.best_match(["application/json", "text/html"]) == "text/html":
        return error
    return flask.jsonify({"error": error.description}), error.code


@app.errorhandler(pyodbc.Error)
def handle_database_error(error):
    logger.exception("Database error")
    return flask.jsonify({"error": "The database is unavailable right now. Please try again."}), 503


@app.errorhandler(AzureError)
def handle_storage_error(error):
    logger.exception("Azure Storage error")
    return flask.jsonify({"error": "Image storage is unavailable right now. Please try again."}), 502


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    logger.exception("Unhandled error")
    return flask.jsonify({"error": "Something went wrong on the server."}), 500


if __name__ == '__main__':
    # Start the Flask development server. threaded=True lets the live message
    # stream stay open while other requests are served.
    app.run(debug=True, host='127.0.0.1', port=5000, threaded=True)
