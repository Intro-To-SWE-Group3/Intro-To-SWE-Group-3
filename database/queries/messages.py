# database/queries/messages.py
# SQL queries for buyer/seller conversations and their messages.

from database.db import db_cursor, row_to_dict, rows_to_dicts

# Each conversation is returned with its listing's name/image and its latest message.
CONVERSATION_SELECT = """
SELECT c.Conversation_ID, c.Buyer_ID, c.Seller_ID, c.Item_ID, c.Created_At,
       l.Item_Name, l.Image_URL,
       m.Message_Text AS Last_Message, m.Sender_ID AS Last_Sender_ID, m.Sent_At AS Last_Sent_At
FROM Conversations c
JOIN Listings l ON l.Item_ID = c.Item_ID
OUTER APPLY (
    SELECT TOP 1 Message_Text, Sender_ID, Sent_At
    FROM Messages
    WHERE Conversation_ID = c.Conversation_ID
    ORDER BY Sent_At DESC, Message_ID DESC
) m
"""

MESSAGE_COLUMNS = "Message_ID, Conversation_ID, Sender_ID, Message_Text, Sent_At"


def get_conversations_for_user(user_id):
    """Return every conversation the user is part of, most recently active first."""
    with db_cursor() as cursor:
        cursor.execute(
            CONVERSATION_SELECT
            + " WHERE c.Buyer_ID = ? OR c.Seller_ID = ?"
            + " ORDER BY COALESCE(m.Sent_At, c.Created_At) DESC, c.Conversation_ID DESC",
            (user_id, user_id),
        )
        return rows_to_dicts(cursor, cursor.fetchall())


def get_conversation(conversation_id):
    """Return a single conversation, or None if it does not exist."""
    with db_cursor() as cursor:
        cursor.execute(CONVERSATION_SELECT + " WHERE c.Conversation_ID = ?", (conversation_id,))
        return row_to_dict(cursor, cursor.fetchone())


def find_or_create_conversation(item_id, buyer_id, seller_id):
    """
    Return the ID of the conversation between this buyer and seller about this listing,
    creating it if needed. Returns (conversation_id, created).
    """
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "SELECT TOP 1 Conversation_ID FROM Conversations "
            "WHERE Item_ID = ? AND Buyer_ID = ? AND Seller_ID = ? ORDER BY Conversation_ID",
            (item_id, buyer_id, seller_id),
        )
        row = cursor.fetchone()
        if row:
            return row[0], False

        cursor.execute(
            "INSERT INTO Conversations (Buyer_ID, Seller_ID, Item_ID) "
            "OUTPUT INSERTED.Conversation_ID VALUES (?, ?, ?)",
            (buyer_id, seller_id, item_id),
        )
        return cursor.fetchone()[0], True


def get_messages(conversation_id):
    """Return every message in a conversation, oldest first."""
    with db_cursor() as cursor:
        cursor.execute(
            f"SELECT {MESSAGE_COLUMNS} FROM Messages WHERE Conversation_ID = ? ORDER BY Sent_At, Message_ID",
            (conversation_id,),
        )
        return rows_to_dicts(cursor, cursor.fetchall())


def insert_message(conversation_id, sender_id, message_text):
    """Save a message and return the stored row."""
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "INSERT INTO Messages (Conversation_ID, Sender_ID, Message_Text) "
            "OUTPUT INSERTED.Message_ID, INSERTED.Conversation_ID, INSERTED.Sender_ID, "
            "INSERTED.Message_Text, INSERTED.Sent_At "
            "VALUES (?, ?, ?)",
            (conversation_id, sender_id, message_text),
        )
        return row_to_dict(cursor, cursor.fetchone())
