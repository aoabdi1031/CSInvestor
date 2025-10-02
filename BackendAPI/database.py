# database.py
import sqlite3
import time
from typing import List, Tuple, Optional

DB_NAME = "items.db"


def get_connection():
    # per-call connection (thread-safe with check_same_thread=False)
    return sqlite3.connect(DB_NAME, check_same_thread=False)


def initialize_db():
    with get_connection() as con:
        cur = con.cursor()

        cur.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                icon_url TEXT,
                name TEXT NOT NULL,
                wear TEXT NOT NULL,
                price REAL NOT NULL DEFAULT 0,
                UNIQUE(name, wear)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                price REAL NOT NULL,
                timestamp INTEGER NOT NULL,
                FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE CASCADE
            )
        """)
        con.commit()


def add_item(name: str, wear: str, price: float, icon_url: str = ""):
    ts = int(time.time())
    with get_connection() as con:
        cur = con.cursor()
        try:
            cur.execute(
                "INSERT INTO items (name, wear, price, icon_url) VALUES (?, ?, ?, ?)",
                (name, wear, price, icon_url)
            )
            item_id = cur.lastrowid
        except sqlite3.IntegrityError:
            cur.execute(
                "UPDATE items SET price = ?, icon_url = ? WHERE name = ? AND wear = ?",
                (price, icon_url, name, wear)
            )
            cur.execute("SELECT id FROM items WHERE name = ? AND wear = ?", (name, wear))
            row = cur.fetchone()
            item_id = row[0] if row else None

        if item_id is not None:
            cur.execute(
                "INSERT INTO price_history (item_id, price, timestamp) VALUES (?, ?, ?)",
                (item_id, price, ts)
            )
        con.commit()


def remove_item(item_id: int) -> int:
    """
    Remove an item by id. Cascades to price_history due to FK.
    Returns number of rows deleted from items.
    """
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("DELETE FROM items WHERE id = ?", (item_id,))
        deleted = cur.rowcount
        con.commit()
        return deleted


def update_item_price_by_id(item_id: int, price: float):
    if price is None:
        return
    ts = int(time.time())
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("UPDATE items SET price = ? WHERE id = ?", (price, item_id))
        cur.execute("INSERT INTO price_history (item_id, price, timestamp) VALUES (?, ?, ?)", (item_id, price, ts))
        con.commit()


def get_items_for_polling() -> List[Tuple[int, str, str]]:
    """Return items as (id, name, wear) for background polling."""
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("SELECT id, name, wear FROM items")
        return cur.fetchall()


def get_items_for_listing() -> List[Tuple[int, str, str, float]]:
    """Return items as (id, name, wear, price) for API listing."""
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("SELECT id, name, wear, price FROM items")
        return cur.fetchall()


def get_price_history_by_id(item_id: int):
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("SELECT price, timestamp FROM price_history WHERE item_id = ? ORDER BY timestamp DESC", (item_id,))
        return cur.fetchall()


def get_price_24h_ago(item_id: int) -> Optional[float]:
    """
    Return the most recent price that is <= (now - 24h) for this item_id.
    If none exists, return None.
    """
    cutoff = int(time.time()) - 24 * 3600
    with get_connection() as con:
        cur = con.cursor()
        cur.execute(
            "SELECT price FROM price_history WHERE item_id = ? AND timestamp <= ? ORDER BY timestamp DESC LIMIT 1",
            (item_id, cutoff)
        )
        row = cur.fetchone()
        return row[0] if row else None


def get_previous_price(item_id: int) -> Optional[float]:
    """
    Return the previous price (one entry before the latest) if exists, else None.
    Useful as a fallback if there's no 24h-old price.
    """
    with get_connection() as con:
        cur = con.cursor()
        cur.execute(
            "SELECT price FROM price_history WHERE item_id = ? ORDER BY timestamp DESC LIMIT 2",
            (item_id,)
        )
        rows = cur.fetchall()
        if len(rows) < 2:
            return None
        return rows[1][0]

def update_icon_url(item_id: int, icon_url: str):
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("UPDATE items SET icon_url = ? WHERE id = ?", (icon_url, item_id))
        con.commit()

def get_all_items():
    with get_connection() as con:
        cur = con.cursor()
        cur.execute("SELECT id, icon_url, name, wear, price FROM items")
        rows = cur.fetchall()
        return [
            {
                "id": row[0],
                "icon_url": row[1],
                "name": row[2],
                "wear": row[3],
                "price": row[4],
            }
            for row in rows
        ]

