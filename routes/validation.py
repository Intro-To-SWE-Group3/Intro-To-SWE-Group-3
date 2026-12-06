# routes/validation.py
# Small input-cleaning helpers shared by the API routes.

import flask

USER_ID_MAX_LENGTH = 50  # matches the varchar(50) ID columns in the database


class ValidationError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def error_response(message, status):
    return flask.jsonify({"error": message}), status


def clean_user_id(value, field="user_id"):
    """Return a trimmed student ID, or raise ValidationError if it is missing/too long."""
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} is required")
    value = value.strip()
    if len(value) > USER_ID_MAX_LENGTH:
        raise ValidationError(f"{field} must be at most {USER_ID_MAX_LENGTH} characters")
    return value


def clean_text(value, field, max_length):
    """Return trimmed, non-empty text no longer than max_length."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} is required")
    value = value.strip()
    if len(value) > max_length:
        raise ValidationError(f"{field} must be at most {max_length} characters")
    return value


def json_body():
    data = flask.request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("JSON request body is required")
    return data
