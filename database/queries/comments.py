# database/queries/comments.py
# SQL queries for comments on marketplace listings.

from database.db import db_cursor, row_to_dict, rows_to_dicts

COMMENT_COLUMNS = "Comment_ID, Item_ID, Author_ID, Comment_Text, Created_At"


def get_comments(item_id):
    """Return every comment on a listing, oldest first."""
    with db_cursor() as cursor:
        cursor.execute(
            f"SELECT {COMMENT_COLUMNS} FROM Comments WHERE Item_ID = ? ORDER BY Created_At, Comment_ID",
            (item_id,),
        )
        return rows_to_dicts(cursor, cursor.fetchall())


def get_comment(comment_id):
    """Return a single comment, or None if it does not exist."""
    with db_cursor() as cursor:
        cursor.execute(f"SELECT {COMMENT_COLUMNS} FROM Comments WHERE Comment_ID = ?", (comment_id,))
        return row_to_dict(cursor, cursor.fetchone())


def insert_comment(item_id, author_id, comment_text):
    """Add a comment to a listing and return the stored comment."""
    with db_cursor(commit=True) as cursor:
        cursor.execute(
            "INSERT INTO Comments (Item_ID, Author_ID, Comment_Text) "
            "OUTPUT INSERTED.Comment_ID, INSERTED.Item_ID, INSERTED.Author_ID, "
            "INSERTED.Comment_Text, INSERTED.Created_At "
            "VALUES (?, ?, ?)",
            (item_id, author_id, comment_text),
        )
        return row_to_dict(cursor, cursor.fetchone())


def delete_comment(comment_id):
    """Remove a comment."""
    with db_cursor(commit=True) as cursor:
        cursor.execute("DELETE FROM Comments WHERE Comment_ID = ?", (comment_id,))
