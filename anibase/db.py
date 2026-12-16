# anibase/db.py
"""Manajemen koneksi basis data SQLite dan skema tabel untuk AniBase."""

import os
import time
import sqlite3
from contextlib import contextmanager
import anibase.constants as _constants
from anibase.logging import app_log, debug_log

SCHEMA_VERSION = 3


@contextmanager
def db_connection(path=None, *, timeout=30.0):
    """Context manager untuk koneksi SQLite dengan auto-commit, rollback, timeout aman, dan WAL optimasi."""
    target_path = path or _constants.DB_PATH
    conn = sqlite3.connect(target_path, timeout=timeout)
    try:
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -16000")
    except Exception as e:
        debug_log(f"SQLite PRAGMA initialization warning: {e}")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def is_sqlite_busy(error):
    code = getattr(error, "sqlite_errorcode", 0) or 0
    return (code & 0xFF) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)


def _enable_wal(conn):
    for attempt in range(4):
        try:
            mode = conn.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        except sqlite3.OperationalError as error:
            if attempt == 3 or not is_sqlite_busy(error):
                raise
            time.sleep(0.05 * (attempt + 1))
        else:
            if mode != "wal":
                raise sqlite3.OperationalError(f"Could not enable WAL: {mode}")
            return


def _create_fts_index(conn):
    try:
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS anime_fts USING fts5(
                name, title, genres, synonyms, description,
                tokenize='unicode61 remove_diacritics 2'
            )
        """)
    except sqlite3.OperationalError as error:
        if str(error).lower() != "no such module: fts5":
            raise
        conn.execute("INSERT OR IGNORE INTO schema_features VALUES ('fts5_unavailable')")
        app_log("FTS5 is unavailable. Library search will use its fallback.", "INFO")
        return False
    conn.execute("DELETE FROM schema_features WHERE name = 'fts5_unavailable'")
    return True


def init_db(db_path=None):
    """Menginisialisasi direktori cache dan skema tabel SQLite (anime_library, watch_history, episode_watch_status)."""
    for folder in (
        _constants.POSTER_CACHE,
        _constants.THUMBNAIL_CACHE,
        _constants.METADATA_CACHE,
        _constants.EPISODE_CACHE,
        _constants.BANNER_CACHE,
        _constants.SUBTITLE_CACHE,
        _constants.CHARACTER_CACHE,
        _constants.SEIYUU_CACHE,
    ):
        os.makedirs(folder, exist_ok=True)

    target_path = db_path or _constants.DB_PATH
    os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)

    with db_connection(target_path) as conn:
        _enable_wal(conn)
        conn.execute("BEGIN IMMEDIATE")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise sqlite3.OperationalError("Database schema belongs to a newer AniBase version")
        if version == SCHEMA_VERSION:
            return
        conn.execute("CREATE TABLE IF NOT EXISTS schema_features (name TEXT PRIMARY KEY)")
        conn.execute("CREATE TABLE IF NOT EXISTS pending_catalog_deletions (name TEXT PRIMARY KEY)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS anime_library (
                name TEXT PRIMARY KEY,
                episodes INTEGER,
                score REAL,
                genres TEXT,
                year INTEGER,
                season TEXT,
                status TEXT
            )
        """)

        # Sinkronisasi skema database: Tambahkan kolom jika menggunakan database versi lama
        cursor = conn.execute("PRAGMA table_info(anime_library)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'genres' not in columns:
            conn.execute("ALTER TABLE anime_library ADD COLUMN genres TEXT")
        if 'year' not in columns:
            conn.execute("ALTER TABLE anime_library ADD COLUMN year INTEGER")
        if 'season' not in columns:
            conn.execute("ALTER TABLE anime_library ADD COLUMN season TEXT")
        if 'status' not in columns:
            conn.execute("ALTER TABLE anime_library ADD COLUMN status TEXT")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS watch_history (
                history_key TEXT PRIMARY KEY,
                episode TEXT NOT NULL,
                episode_num REAL,
                updated_at TEXT NOT NULL,
                time_str TEXT,
                last_seconds REAL DEFAULT 0,
                duration REAL DEFAULT 0,
                media_name TEXT,
                display_name TEXT,
                episode_display_name TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_watch_history_updated ON watch_history(updated_at DESC)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS episode_watch_status (
                anime_name TEXT NOT NULL,
                episode TEXT NOT NULL,
                watched INTEGER DEFAULT 0,
                progress REAL DEFAULT 0,
                duration REAL DEFAULT 0,
                current_seconds REAL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (anime_name, episode)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_episode_status_anime ON episode_watch_status(anime_name)")

        pending_columns = {row[1] for row in conn.execute("PRAGMA table_info(mal_pending_scrobbles)")}
        if "owner_id" not in pending_columns:
            if pending_columns:
                conn.execute("ALTER TABLE mal_pending_scrobbles RENAME TO mal_pending_scrobbles_legacy")
            conn.execute("""
                CREATE TABLE mal_pending_scrobbles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    owner_id INTEGER,
                    auth_generation TEXT,
                    anime_name TEXT NOT NULL,
                    episode TEXT NOT NULL,
                    ep_num INTEGER NOT NULL,
                    mal_id INTEGER,
                    status TEXT NOT NULL DEFAULT 'watching',
                    attempts INTEGER DEFAULT 0,
                    last_attempt_at REAL DEFAULT 0,
                    last_error TEXT,
                    created_at REAL NOT NULL,
                    UNIQUE (owner_id, anime_name, episode)
                )
            """)
            if pending_columns:
                conn.execute("""
                    INSERT INTO mal_pending_scrobbles (
                        id, anime_name, episode, ep_num, mal_id, status, attempts,
                        last_attempt_at, last_error, created_at
                    )
                    SELECT id, anime_name, episode, ep_num, mal_id, status, attempts,
                           last_attempt_at, last_error, created_at
                    FROM mal_pending_scrobbles_legacy
                """)
                conn.execute("DROP TABLE mal_pending_scrobbles_legacy")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mal_pending_owner_created ON mal_pending_scrobbles(owner_id, created_at)")
        pending_columns = {row[1] for row in conn.execute("PRAGMA table_info(mal_pending_scrobbles)")}
        if "revision" not in pending_columns:
            conn.execute("ALTER TABLE mal_pending_scrobbles ADD COLUMN revision INTEGER NOT NULL DEFAULT 1")
        if "retry_at" not in pending_columns:
            conn.execute("ALTER TABLE mal_pending_scrobbles ADD COLUMN retry_at REAL NOT NULL DEFAULT 0")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS mal_scrobble_history (
                owner_id INTEGER NOT NULL, mal_id INTEGER NOT NULL, ep_num INTEGER NOT NULL,
                recorded_at REAL NOT NULL, status TEXT NOT NULL, title TEXT,
                PRIMARY KEY (owner_id, mal_id, ep_num)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mal_history_recent ON mal_scrobble_history(owner_id, recorded_at DESC)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS mal_mutation_watermarks (
                owner_id INTEGER NOT NULL, mal_id INTEGER NOT NULL, manual_at REAL NOT NULL,
                PRIMARY KEY (owner_id, mal_id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS anime_user_reviews (
                anime_name TEXT PRIMARY KEY,
                mal_id INTEGER,
                score INTEGER DEFAULT 0,
                comments TEXT,
                updated_at REAL NOT NULL
            )
        """)

        had_fts = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'anime_fts'").fetchone()
        if _create_fts_index(conn) and not had_fts:
            conn.execute("INSERT INTO anime_fts (name, title, genres) SELECT name, name, genres FROM anime_library")
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def sanitize_fts5_query(raw_query):
    """Membersihkan dan memformat query pengguna agar aman dan optimal untuk SQLite FTS5 prefix search."""
    import re
    if not raw_query or not isinstance(raw_query, str):
        return None
    words = re.findall(r'[^\W_]+', raw_query.strip(), re.UNICODE)
    if not words:
        return None
    return ' '.join(f'"{w}"*' for w in words)


def _format_fts_row(name, title=None, genres=None, synonyms=None, description=None):
    genres_str = ""
    if isinstance(genres, (list, tuple, set)):
        genres_str = ", ".join(str(g) for g in genres if g)
    elif isinstance(genres, str):
        genres_str = genres

    synonyms_str = ""
    if isinstance(synonyms, (list, tuple, set)):
        synonyms_str = " ".join(str(s) for s in synonyms if s)
    elif isinstance(synonyms, str):
        synonyms_str = synonyms

    from anibase.utils import sanitize_anilist_description_text
    clean_desc = sanitize_anilist_description_text(description)

    return (
        name,
        title or name,
        genres_str,
        synonyms_str,
        clean_desc,
    )


def _fts_is_enabled(conn):
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'anime_fts'").fetchone():
        return True
    if conn.execute("SELECT 1 FROM schema_features WHERE name = 'fts5_unavailable'").fetchone():
        return False
    raise sqlite3.OperationalError("The FTS index is missing")


def sync_anime_fts(conn, name, title=None, genres=None, synonyms=None, description=None):
    """Menyinkronkan atau memperbarui indeks FTS5 untuk satu anime."""
    if not name:
        return False
    if not _fts_is_enabled(conn):
        return False
    conn.execute("DELETE FROM anime_fts WHERE name = ?", (name,))
    row = _format_fts_row(name, title=title, genres=genres, synonyms=synonyms, description=description)
    conn.execute("""
        INSERT INTO anime_fts (name, title, genres, synonyms, description)
        VALUES (?, ?, ?, ?, ?)
    """, row)
    return True


def sync_anime_fts_batch(conn, items, replace_all=False, chunk_size=400):
    """Batch-sync FTS5 entries in O(N) instead of O(N^2) per-row FTS deletes."""
    rows = []
    names = []
    for item in (items or ()):
        if not item:
            continue
        name = item[0]
        if not name:
            continue
        names.append(name)
        rows.append(_format_fts_row(
            name,
            title=item[1] if len(item) > 1 else None,
            genres=item[2] if len(item) > 2 else None,
            synonyms=item[3] if len(item) > 3 else None,
            description=item[4] if len(item) > 4 else None,
        ))

    if not _fts_is_enabled(conn):
        return 0
    if replace_all:
        existing_rows = conn.execute(
            "SELECT name, title, genres, synonyms, description FROM anime_fts ORDER BY rowid"
        )
        # Keep the current index when the canonical rows and their tie order match.
        if [tuple(row) for row in existing_rows] == rows:
            return len(rows)
        conn.execute("DELETE FROM anime_fts")
    elif names:
        for start in range(0, len(names), chunk_size):
            chunk = names[start:start + chunk_size]
            placeholders = ",".join(["?"] * len(chunk))
            conn.execute(f"DELETE FROM anime_fts WHERE name IN ({placeholders})", chunk)

    if rows:
        conn.executemany(
            """
            INSERT INTO anime_fts (name, title, genres, synonyms, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


def delete_anime_fts(conn, name):
    """Menghapus entri anime dari indeks FTS5."""
    if not name:
        return False
    if not _fts_is_enabled(conn):
        return False
    conn.execute("DELETE FROM anime_fts WHERE name = ?", (name,))
    return True


def delete_anime_related_rows(conn, anime_name):
    """Remove pending scrobble rows for a deleted anime."""
    if not anime_name:
        return False
    try:
        conn.execute("DELETE FROM mal_pending_scrobbles WHERE anime_name = ? COLLATE NOCASE", (str(anime_name),))
        return True
    except sqlite3.Error as e:
        debug_log(f"Related rows cleanup error for {anime_name}: {e}")
        return False


def search_anime_fts(query, limit=20, conn=None):
    """
    Melakukan pencarian Full-Text Search pada anime_fts dengan perankingan BM25.
    Bobot: Title (10.0), Name (5.0), Synonyms (3.0), Genres (2.0), Description (1.0).
    Mengembalikan daftar dict: [{"name": name, "rank": rank}, ...]
    """
    clean_query = sanitize_fts5_query(query)
    if not clean_query:
        return []

    sql = """
        SELECT name, bm25(anime_fts, 5.0, 10.0, 2.0, 3.0, 1.0) as rank
        FROM anime_fts
        WHERE anime_fts MATCH ?
        ORDER BY rank ASC
        LIMIT ?
    """
    try:
        if conn is not None:
            rows = conn.execute(sql, (clean_query, limit)).fetchall()
        else:
            with db_connection() as c:
                rows = c.execute(sql, (clean_query, limit)).fetchall()
        return [{"name": r[0], "rank": r[1]} for r in rows if r and r[0]]
    except sqlite3.Error as e:
        debug_log(f"FTS search error for '{query}': {e}")
        return []


def rebuild_anime_fts(conn=None):
    """Repair FTS from a catalog snapshot, committing only a complete replacement."""
    from anibase.metadata import get_cached_metadata_only

    query = "SELECT name, genres FROM anime_library ORDER BY name"

    def prepare(rows):
        items = []
        for name, genres in rows:
            meta = get_cached_metadata_only(name) or {}
            items.append((name, meta.get("title") or name, meta.get("genres") or genres,
                          meta.get("synonyms"), meta.get("description")))
        return items

    if conn is not None:
        items = prepare(conn.execute(query).fetchall())
        if not _create_fts_index(conn):
            return 0
        return sync_anime_fts_batch(conn, items, replace_all=True)

    with db_connection() as reader:
        rows = reader.execute(query).fetchall()
    items = prepare(rows)
    with db_connection() as writer:
        writer.execute("BEGIN IMMEDIATE")
        if writer.execute(query).fetchall() != rows:
            raise sqlite3.OperationalError("Library changed during FTS rebuild. Retry the repair.")
        if not _create_fts_index(writer):
            return 0
        return sync_anime_fts_batch(writer, items, replace_all=True)


def count_library_rows(conn=None):
    """Menghitung total baris di tabel anime_library."""
    try:
        if conn is not None:
            return conn.execute("SELECT COUNT(*) FROM anime_library").fetchone()[0]
        with db_connection() as c:
            return c.execute("SELECT COUNT(*) FROM anime_library").fetchone()[0]
    except sqlite3.Error as e:
        app_log(f"Unable to count library rows before sync: {e}", "WARN")
        return 0
