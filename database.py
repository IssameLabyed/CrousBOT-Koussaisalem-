import sqlite3
import logging
from datetime import datetime
from typing import Optional, Tuple, Dict, Any
from .config import DB_PATH

logger = logging.getLogger("crous_bot.database")


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db(db_path: str = DB_PATH):
    """Initializes the database schema."""
    with get_connection(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS seen_listings (
                listing_id TEXT PRIMARY KEY,
                residence_id TEXT,
                title TEXT,
                price REAL,
                url TEXT,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER DEFAULT 1
            );
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS residence_transit_cache (
                residence_id TEXT,
                school_id TEXT,
                distance_km REAL,
                transit_minutes INTEGER,
                transit_summary TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (residence_id, school_id)
            );
        """)
        conn.commit()
    logger.info("Database initialized successfully.")


def is_listing_seen(listing_id: str, db_path: str = DB_PATH) -> bool:
    """Checks if a listing ID has already been recorded."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM seen_listings WHERE listing_id = ?", (str(listing_id),))
        return cursor.fetchone() is not None


def save_listing(
    listing_id: str,
    residence_id: str,
    title: str,
    price: Optional[float],
    url: str,
    db_path: str = DB_PATH
):
    """Saves a new listing or updates its last seen timestamp."""
    with get_connection(db_path) as conn:
        now = datetime.utcnow().isoformat()
        conn.execute("""
            INSERT INTO seen_listings (listing_id, residence_id, title, price, url, first_seen, last_seen, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(listing_id) DO UPDATE SET
                last_seen = excluded.last_seen,
                is_active = 1
        """, (str(listing_id), str(residence_id), title, price, url, now, now))
        conn.commit()


def get_cached_transit(
    residence_id: str,
    school_id: str,
    db_path: str = DB_PATH
) -> Optional[Tuple[int, str]]:
    """Retrieves cached transit minutes and summary for a residence and school."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT transit_minutes, transit_summary
            FROM residence_transit_cache
            WHERE residence_id = ? AND school_id = ?
        """, (str(residence_id), str(school_id)))
        row = cursor.fetchone()
        if row:
            return row["transit_minutes"], row["transit_summary"]
    return None


def cache_transit(
    residence_id: str,
    school_id: str,
    distance_km: float,
    transit_minutes: int,
    transit_summary: str,
    db_path: str = DB_PATH
):
    """Caches transit evaluation for a residence and school."""
    with get_connection(db_path) as conn:
        conn.execute("""
            INSERT OR REPLACE INTO residence_transit_cache 
            (residence_id, school_id, distance_km, transit_minutes, transit_summary)
            VALUES (?, ?, ?, ?, ?)
        """, (str(residence_id), str(school_id), distance_km, transit_minutes, transit_summary))
        conn.commit()


def get_stats(db_path: str = DB_PATH) -> Dict[str, Any]:
    """Returns database statistics."""
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) AS total FROM seen_listings;")
        total_listings = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS active FROM seen_listings WHERE is_active = 1;")
        active_listings = cursor.fetchone()["active"]

        cursor.execute("SELECT COUNT(*) AS cached_res FROM residence_transit_cache;")
        cached_residences = cursor.fetchone()["cached_res"]

        return {
            "total_listings_seen": total_listings,
            "active_listings": active_listings,
            "cached_residences": cached_residences
        }
