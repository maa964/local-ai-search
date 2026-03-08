"""SQLite database layer for local-ai-search."""

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "data" / "db.sqlite"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    return conn


@contextmanager
def db_transaction():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if they don't exist."""
    try:
        with db_transaction() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE NOT NULL,
                    filename TEXT NOT NULL,
                    extension TEXT NOT NULL,
                    size INTEGER DEFAULT 0,
                    indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
                    chunk_index INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    faiss_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_file_id ON chunks(file_id);
                CREATE INDEX IF NOT EXISTS idx_chunks_faiss_id ON chunks(faiss_id);
                CREATE INDEX IF NOT EXISTS idx_files_path ON files(path);
            """)
        logger.info("Database initialized at %s", DB_PATH)
    except sqlite3.Error as e:
        logger.exception("DB init failed: %s", e)
        raise


def upsert_file(path: str, filename: str, extension: str, size: int) -> int:
    with db_transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO files (path, filename, extension, size)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                filename=excluded.filename,
                extension=excluded.extension,
                size=excluded.size,
                indexed_at=CURRENT_TIMESTAMP
            RETURNING id
            """,
            (path, filename, extension, size),
        )
        row = cur.fetchone()
        file_id = row["id"]
        # delete old chunks so we can re-index
        conn.execute("DELETE FROM chunks WHERE file_id = ?", (file_id,))
        return file_id


def insert_chunks(chunks: list[dict]) -> None:
    """chunks: list of {file_id, chunk_index, text, faiss_id}"""
    with db_transaction() as conn:
        conn.executemany(
            "INSERT INTO chunks (file_id, chunk_index, text, faiss_id) VALUES (:file_id, :chunk_index, :text, :faiss_id)",
            chunks,
        )


def get_chunks_by_faiss_ids(faiss_ids: list[int]) -> list[sqlite3.Row]:
    if not faiss_ids:
        return []
    placeholders = ",".join("?" * len(faiss_ids))
    with db_transaction() as conn:
        rows = conn.execute(
            f"""
            SELECT c.id, c.faiss_id, c.text, c.chunk_index,
                   f.path, f.filename, f.extension
            FROM chunks c
            JOIN files f ON f.id = c.file_id
            WHERE c.faiss_id IN ({placeholders})
            """,
            faiss_ids,
        ).fetchall()
    return rows


def get_all_chunks() -> list[sqlite3.Row]:
    with db_transaction() as conn:
        return conn.execute(
            """
            SELECT c.id, c.faiss_id, c.text, f.path, f.filename, f.extension
            FROM chunks c
            JOIN files f ON f.id = c.file_id
            ORDER BY c.faiss_id
            """
        ).fetchall()


def get_all_files() -> list[sqlite3.Row]:
    with db_transaction() as conn:
        return conn.execute(
            "SELECT id, path, filename, extension, size, indexed_at FROM files ORDER BY indexed_at DESC"
        ).fetchall()


def get_chunk_count() -> int:
    with db_transaction() as conn:
        return conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
