# database/queries/listing.py
# SQL queries for marketplace listings.

from database.db import db_cursor, get_db_connection, row_to_dict, rows_to_dicts

LISTING_COLUMNS = (
    "Item_ID, Item_Name, Item_Description, Item_Price, Item_Type, "
    "Seller_ID, Image_URL, Image_Blob_Name, Created_At"
)

sql = (
    "INSERT INTO Listings "
    "(Item_Name, Item_Description, Item_Price, Item_Type, Seller_ID, Image_URL, Image_Blob_Name, Created_At) "
    "OUTPUT INSERTED.Item_ID "
    "VALUES (?, ?, ?, ?, ?, ?, ?, SYSUTCDATETIME())"
)


def insert_listing(item_name, item_description, item_price, item_type, seller_id, image_url, image_blob_name):
    """
    Insert a new listing into the database.
    Returns the new listing's Item_ID.
    """
    with db_cursor(commit=True, connection_factory=get_db_connection) as cursor:
        cursor.execute(sql, (item_name, item_description, item_price, item_type, seller_id, image_url, image_blob_name))
        fetchone = getattr(cursor, "fetchone", None)
        row = fetchone() if callable(fetchone) else None
        return row[0] if row else None


def get_all_listings():
    """
    Retrieve all listings from the database, newest first.
    Returns a list of listings.
    """
    with db_cursor(connection_factory=get_db_connection) as cursor:
        cursor.execute(f"SELECT {LISTING_COLUMNS} FROM Listings ORDER BY Created_At DESC, Item_ID DESC")
        return rows_to_dicts(cursor, cursor.fetchall())


def get_listing(item_id):
    """
    Retrieve a single listing by its ID.
    Returns the listing as a dict, or None if it does not exist.
    """
    with db_cursor(connection_factory=get_db_connection) as cursor:
        cursor.execute(f"SELECT {LISTING_COLUMNS} FROM Listings WHERE Item_ID = ?", (item_id,))
        return row_to_dict(cursor, cursor.fetchone())


def delete_listing(item_id):
    """
    Delete a listing along with its comments, conversations and messages.
    Everything is removed in a single transaction.
    """
    with db_cursor(commit=True, connection_factory=get_db_connection) as cursor:
        cursor.execute(
            "DELETE FROM Messages WHERE Conversation_ID IN "
            "(SELECT Conversation_ID FROM Conversations WHERE Item_ID = ?)",
            (item_id,),
        )
        cursor.execute("DELETE FROM Conversations WHERE Item_ID = ?", (item_id,))
        cursor.execute("DELETE FROM Comments WHERE Item_ID = ?", (item_id,))
        cursor.execute("DELETE FROM Listings WHERE Item_ID = ?", (item_id,))
