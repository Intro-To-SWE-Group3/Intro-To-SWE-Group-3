# routes/comments.py
# Contains API routes for comments on marketplace listings.
# Handles retrieving comments, adding new comments,
# and deleting comments from a listing.

import flask

from database.queries.comments import delete_comment, get_comment, get_comments, insert_comment
from database.queries.listing import get_listing
from routes.validation import ValidationError, clean_text, clean_user_id, error_response, json_body

comments_bp = flask.Blueprint('comments', __name__)

COMMENT_MAX_LENGTH = 500


@comments_bp.errorhandler(ValidationError)
def handle_validation_error(error):
    return error_response(error.message, error.status)


@comments_bp.route('/listings/<int:item_id>/comments', methods=['GET'])
def list_comments(item_id):
    """Return all comments on a listing."""
    if get_listing(item_id) is None:
        return error_response("Listing not found", 404)
    return flask.jsonify(get_comments(item_id)), 200


@comments_bp.route('/listings/<int:item_id>/comments', methods=['POST'])
def add_comment(item_id):
    """
    Add a comment to a listing.
    Expects JSON: {"user_id": "...", "text": "..."}
    """
    data = json_body()
    author_id = clean_user_id(data.get('user_id'))
    text = clean_text(data.get('text'), 'text', COMMENT_MAX_LENGTH)

    if get_listing(item_id) is None:
        return error_response("Listing not found", 404)

    return flask.jsonify(insert_comment(item_id, author_id, text)), 201


@comments_bp.route('/comments/<int:comment_id>', methods=['DELETE'])
def remove_comment(comment_id):
    """
    Delete a comment. Only its author may delete it.
    Expects ?user_id=<student id>.
    """
    user_id = clean_user_id(flask.request.args.get('user_id'))

    comment = get_comment(comment_id)
    if comment is None:
        return error_response("Comment not found", 404)
    if comment.get('Author_ID') != user_id:
        return error_response("You can only delete your own comments", 403)

    delete_comment(comment_id)
    return '', 204
