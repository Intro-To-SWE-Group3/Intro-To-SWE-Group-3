# routes/messages.py
# Contains API routes for the direct messaging system.
# Handles retrieving conversations, loading messages,
# sending new messages, and saving messages to the database.
# New messages are pushed to open browser tabs in real time using
# Server-Sent Events (GET /conversations/stream).

import json
import queue
import threading
from collections import defaultdict

import flask

from database.queries.listing import get_listing
from database.queries.messages import (
    find_or_create_conversation,
    get_conversation,
    get_conversations_for_user,
    get_messages,
    insert_message,
)
from routes.validation import ValidationError, clean_text, clean_user_id, error_response, json_body

messages_api = flask.Blueprint('messages_api', __name__)

MESSAGE_MAX_LENGTH = 500
KEEP_ALIVE_SECONDS = 15


class MessageBroker:
    """Fan out new-message events to every open stream belonging to a user."""

    def __init__(self):
        self._lock = threading.Lock()
        self._subscribers = defaultdict(set)

    def subscribe(self, user_id):
        events = queue.Queue(maxsize=100)
        with self._lock:
            self._subscribers[user_id].add(events)
        return events

    def unsubscribe(self, user_id, events):
        with self._lock:
            self._subscribers[user_id].discard(events)
            if not self._subscribers[user_id]:
                del self._subscribers[user_id]

    def publish(self, user_ids, event):
        with self._lock:
            targets = [events for user_id in set(user_ids) for events in self._subscribers.get(user_id, ())]
        for events in targets:
            try:
                events.put_nowait(event)
            except queue.Full:
                pass  # A stalled client misses this event and will catch up on reload.


broker = MessageBroker()


def _with_other_user(conversation, user_id):
    """Add Other_User_ID so the UI knows who the user is talking to."""
    other = conversation['Seller_ID'] if conversation['Buyer_ID'] == user_id else conversation['Buyer_ID']
    return {**conversation, 'Other_User_ID': other}


def _load_conversation_for(conversation_id, user_id):
    """Return the conversation if user_id is a participant; otherwise raise."""
    conversation = get_conversation(conversation_id)
    if conversation is None:
        raise ValidationError("Conversation not found", 404)
    if user_id not in (conversation['Buyer_ID'], conversation['Seller_ID']):
        raise ValidationError("You are not part of this conversation", 403)
    return conversation


@messages_api.errorhandler(ValidationError)
def handle_validation_error(error):
    return error_response(error.message, error.status)


@messages_api.route('/conversations', methods=['GET'])
def list_conversations():
    """Return the user's conversations. Expects ?user_id=<student id>."""
    user_id = clean_user_id(flask.request.args.get('user_id'))
    conversations = get_conversations_for_user(user_id)
    return flask.jsonify([_with_other_user(c, user_id) for c in conversations]), 200


@messages_api.route('/conversations', methods=['POST'])
def start_conversation():
    """
    Open (or reuse) a conversation with a listing's seller.
    Expects JSON: {"user_id": "<buyer id>", "item_id": <listing id>}
    """
    data = json_body()
    buyer_id = clean_user_id(data.get('user_id'))
    item_id = data.get('item_id')
    if isinstance(item_id, bool) or not isinstance(item_id, int):
        raise ValidationError("item_id must be an integer")

    listing = get_listing(item_id)
    if listing is None:
        return error_response("Listing not found", 404)

    seller_id = listing.get('Seller_ID')
    if not seller_id:
        return error_response("This listing has no seller to message", 409)
    if seller_id == buyer_id:
        return error_response("You cannot message yourself about your own listing", 400)

    conversation_id, created = find_or_create_conversation(item_id, buyer_id, seller_id)
    conversation = _with_other_user(get_conversation(conversation_id), buyer_id)
    return flask.jsonify(conversation), 201 if created else 200


@messages_api.route('/conversations/<int:conversation_id>/messages', methods=['GET'])
def list_messages(conversation_id):
    """Return a conversation's messages. Expects ?user_id=<student id>."""
    user_id = clean_user_id(flask.request.args.get('user_id'))
    _load_conversation_for(conversation_id, user_id)
    return flask.jsonify(get_messages(conversation_id)), 200


@messages_api.route('/conversations/<int:conversation_id>/messages', methods=['POST'])
def send_message(conversation_id):
    """
    Send a message in a conversation.
    Expects JSON: {"user_id": "<sender id>", "text": "..."}
    """
    data = json_body()
    sender_id = clean_user_id(data.get('user_id'))
    text = clean_text(data.get('text'), 'text', MESSAGE_MAX_LENGTH)
    conversation = _load_conversation_for(conversation_id, sender_id)

    message = insert_message(conversation_id, sender_id, text)
    broker.publish((conversation['Buyer_ID'], conversation['Seller_ID']), message)
    return flask.jsonify(message), 201


@messages_api.route('/conversations/stream', methods=['GET'])
def stream_messages():
    """
    Server-Sent Events stream of new messages for a user.
    Expects ?user_id=<student id>. Each event is a JSON message row.
    """
    user_id = clean_user_id(flask.request.args.get('user_id'))
    events = broker.subscribe(user_id)

    def generate():
        yield "retry: 3000\n\n"
        while True:
            try:
                event = events.get(timeout=KEEP_ALIVE_SECONDS)
            except queue.Empty:
                # Comment lines keep the connection open and let the server notice
                # a closed tab (the write fails and the response is closed).
                yield ": keep-alive\n\n"
                continue
            yield f"event: message\ndata: {json.dumps(event)}\n\n"

    response = flask.Response(
        generate(),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'},
    )
    # Runs whenever the server closes the response, even if streaming never started.
    response.call_on_close(lambda: broker.unsubscribe(user_id, events))
    return response
