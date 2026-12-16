# anibase/watch.py
"""Manajemen riwayat tontonan (watch history) dan status episode (watch status)
dengan penyimpanan ganda: SQLite (utama) dan JSON (fallback/backup)."""

import errno
import os
import sys
import sqlite3
import threading
from contextlib import contextmanager, nullcontext
from datetime import datetime
import anibase.constants as _constants
from anibase.logging import app_log, debug_log
from anibase.utils import (
    read_json_dict_file,
    atomic_write_json_file,
    get_watch_backup_file,
    preserve_corrupt_watch_file,
    normalize_episode_display_name,
    clean_movie_title,
    safe_cache_name,
    is_shutdown_requested,
)
from anibase.db import db_connection, is_sqlite_busy

_WATCH_JSON_FLUSH_LOCK = threading.Lock()
_WATCH_JSON_FLUSH_TIMERS = {}
_WATCH_JSON_FLUSH_TARGETS = {}
_WATCH_JSON_FLUSH_DELAY_SECONDS = 5.0


def _use_sqlite_watch_store(json_path):
    return os.path.dirname(os.path.abspath(json_path)) == os.path.dirname(os.path.abspath(_constants.DB_PATH))


def _cancel_watch_json_flush_timer(kind):
    with _WATCH_JSON_FLUSH_LOCK:
        timer = _WATCH_JSON_FLUSH_TIMERS.pop(kind, None)
        _WATCH_JSON_FLUSH_TARGETS.pop(kind, None)
    if timer is not None:
        timer.cancel()


def _flush_watch_json_backup(kind, expected_db_path=None, expected_json_path=None):
    with _WATCH_JSON_FLUSH_LOCK:
        _WATCH_JSON_FLUSH_TIMERS.pop(kind, None)
        _WATCH_JSON_FLUSH_TARGETS.pop(kind, None)

    json_path = _constants.WATCH_HISTORY_FILE if kind == "history" else _constants.WATCH_STATUS_FILE
    label = "Watch history" if kind == "history" else "Watch status"

    if expected_db_path is not None and os.path.abspath(_constants.DB_PATH) != expected_db_path:
        return False
    if expected_json_path is not None and os.path.abspath(json_path) != expected_json_path:
        return False
    if not _use_sqlite_watch_store(json_path):
        return False
    parent_dir = os.path.dirname(os.path.abspath(json_path))
    if not os.path.isdir(parent_dir):
        return False

    try:
        with _constants.WATCH_DATA_LOCK:
            data = load_history_data(strict=True) if kind == "history" else load_watch_status(strict=True)
            save_watch_json_file(json_path, data, label)
        return True
    except Exception as e:
        debug_log(f"Debounced {label} JSON backup flush skipped/failed: {e}")
        return False


def _schedule_watch_json_backup_flush(kind, delay_seconds=None):
    json_path = _constants.WATCH_HISTORY_FILE if kind == "history" else _constants.WATCH_STATUS_FILE
    if not _use_sqlite_watch_store(json_path):
        return
    if is_shutdown_requested():
        _flush_watch_json_backup(kind)
        return

    delay = _WATCH_JSON_FLUSH_DELAY_SECONDS if delay_seconds is None else max(0.0, float(delay_seconds))
    expected_db = os.path.abspath(_constants.DB_PATH)
    expected_json = os.path.abspath(json_path)

    with _WATCH_JSON_FLUSH_LOCK:
        existing = _WATCH_JSON_FLUSH_TIMERS.pop(kind, None)
        if existing is not None:
            existing.cancel()
        timer = threading.Timer(
            delay,
            _flush_watch_json_backup,
            args=(kind, expected_db, expected_json),
        )
        timer.daemon = True
        _WATCH_JSON_FLUSH_TIMERS[kind] = timer
        _WATCH_JSON_FLUSH_TARGETS[kind] = (expected_db, expected_json)
        timer.start()


def flush_pending_watch_json_backups():
    """Flush any pending debounced watch history/status JSON backups immediately (e.g. on shutdown)."""
    with _WATCH_JSON_FLUSH_LOCK:
        pending = list(_WATCH_JSON_FLUSH_TARGETS.items())
        for kind, timer in list(_WATCH_JSON_FLUSH_TIMERS.items()):
            timer.cancel()
        _WATCH_JSON_FLUSH_TIMERS.clear()
        _WATCH_JSON_FLUSH_TARGETS.clear()

    flushed = []
    for kind, (expected_db, expected_json) in pending:
        if _flush_watch_json_backup(kind, expected_db_path=expected_db, expected_json_path=expected_json):
            flushed.append(kind)
    return flushed


class WatchStorageError(RuntimeError):
    def __init__(self, error):
        code = getattr(error, "sqlite_errorcode", 0) or 0
        self.busy = is_sqlite_busy(error)
        self.full = (code & 0xFF) == sqlite3.SQLITE_FULL or getattr(error, "errno", None) == errno.ENOSPC
        super().__init__(str(error))


@contextmanager
def _watch_write():
    # Retry acquisition only. Once the transaction starts, a failure rolls it back.
    try:
        for attempt in range(3):
            with db_connection(timeout=0.15) as conn:
                try:
                    conn.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as error:
                    if attempt == 2 or not is_sqlite_busy(error):
                        raise
                    continue
                yield conn
                return
    except (sqlite3.Error, OSError) as error:
        raise WatchStorageError(error) from error


def _seed_watch_store(conn, table, path, label, sync):
    marker = f"{table}_legacy_seeded"
    if conn.execute("SELECT 1 FROM schema_features WHERE name = ?", (marker,)).fetchone():
        return
    if not conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
        data, error = read_json_dict_file(path, label)
        if error is not None:
            backup, backup_error = read_json_dict_file(get_watch_backup_file(path), label)
            if backup_error is None:
                data = backup
        if data:
            sync(data, conn=conn)
    conn.execute("INSERT INTO schema_features (name) VALUES (?)", (marker,))


def _seed_history(conn):
    if _use_sqlite_watch_store(_constants.WATCH_HISTORY_FILE):
        _seed_watch_store(conn, "watch_history", _constants.WATCH_HISTORY_FILE,
                          "Watch history", db_sync_all_watch_history)


def _seed_status(conn):
    if _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
        _seed_watch_store(conn, "episode_watch_status", _constants.WATCH_STATUS_FILE,
                          "Watch status", db_sync_all_watch_status)


def load_watch_json_file(path, label, *, repair=True):
    with _constants.WATCH_DATA_LOCK:
        data, error = read_json_dict_file(path, label)

        if error is None:
            return data

        backup_path = get_watch_backup_file(path)

        if error == "missing":
            debug_log(f"{label} file missing, checking backup: {backup_path}")
        else:
            app_log(f"{label} file could not be loaded ({error}), checking backup.", "WARN")
            if repair:
                preserve_corrupt_watch_file(path, label, error)

        backup_data, backup_error = read_json_dict_file(backup_path, f"{label} backup")

        if backup_error is None:
            app_log(f"{label} recovered from backup: {backup_path}", "WARN")
            try:
                if repair:
                    atomic_write_json_file(path, backup_data, label)
            except OSError as e:
                app_log(f"{label} recovery loaded backup but could not restore main file: {e}", "ERROR")
            return backup_data

        debug_log(f"{label} backup unavailable or invalid ({backup_error}); using empty data.")
        return {}


def save_watch_json_file(path, data, label, *, strict=False):
    if not isinstance(data, dict):
        raise ValueError(f"{label} data must be a dictionary")

    with _constants.WATCH_DATA_LOCK:
        try:
            atomic_write_json_file(path, data, label)
        except OSError as error:
            raise WatchStorageError(error) from error

        backup_path = get_watch_backup_file(path)
        try:
            atomic_write_json_file(backup_path, data, f"{label} backup")
        except OSError as e:
            if strict:
                raise WatchStorageError(e) from e
            app_log(f"{label} saved, but backup write failed: {e}", "WARN")


def load_history_data(*, strict=False, conn=None, history_keys=None):
    if not _use_sqlite_watch_store(_constants.WATCH_HISTORY_FILE):
        history = load_watch_json_file(_constants.WATCH_HISTORY_FILE, "Watch history")
        return history if history_keys is None else {key: history[key] for key in history_keys if key in history}

    history = {}
    where = ""
    params = ()
    if history_keys is not None:
        params = tuple(history_keys)
        if not params:
            return history
        where = "WHERE history_key IN (" + ", ".join("?" for _ in params) + ")"
    try:
        with (nullcontext(conn) if conn is not None else db_connection(timeout=0.15)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                f"""
                SELECT history_key, episode, episode_num, updated_at, time_str,
                       last_seconds, duration, media_name, display_name, episode_display_name
                FROM watch_history
                {where}
                ORDER BY updated_at DESC
                """,
                params,
            ).fetchall()
            for row in rows:
                history[row["history_key"]] = {
                    "episode": row["episode"] or "",
                    "episode_num": row["episode_num"],
                    "updated_at": row["updated_at"] or "",
                    "time_str": row["time_str"],
                    "last_seconds": row["last_seconds"] if row["last_seconds"] is not None else 0,
                    "duration": row["duration"] if row["duration"] is not None else 0,
                    "media_name": row["media_name"] or row["history_key"],
                    "display_name": row["display_name"] or row["history_key"],
                    "episode_display_name": row["episode_display_name"],
                }
    except (sqlite3.Error, OSError) as error:
        if strict:
            raise
        debug_log(f"Watch history SQLite read failed: {error}")
        history = load_watch_json_file(_constants.WATCH_HISTORY_FILE, "Watch history", repair=False)
        return history if history_keys is None else {key: history[key] for key in params if key in history}

    return history


def save_watch_history(history):
    with _constants.WATCH_DATA_LOCK:
        if _use_sqlite_watch_store(_constants.WATCH_HISTORY_FILE):
            with _watch_write() as conn:
                _seed_history(conn)
                db_sync_all_watch_history(history, conn=conn)
            history = load_history_data(strict=True)
        _cancel_watch_json_flush_timer("history")
        save_watch_json_file(_constants.WATCH_HISTORY_FILE, history, "Watch history")


def get_watch_history_key(anime_name, episode):
    if anime_name == "Movies":
        return f"{_constants.MOVIE_HISTORY_PREFIX}{episode}"

    return anime_name


def get_watch_history_display_name(anime_name, episode):
    if anime_name == "Movies":
        return clean_movie_title(episode)

    return anime_name


def get_continue_progress_percent(data):
    try:
        current_seconds = float(data.get("last_seconds", 0) or 0)
        duration = float(data.get("duration", 0) or 0)
    except (TypeError, ValueError):
        return 0

    if duration <= 0 or duration != duration or current_seconds != current_seconds:
        return 0

    progress = (current_seconds / duration) * 100
    return max(0, min(100, round(progress)))


def update_watch_history(
    history_key,
    episode,
    episode_num,
    time_str=None,
    last_seconds=0,
    duration=0,
    media_name=None,
    display_name=None,
    episode_display_name=None
):
    with _constants.WATCH_DATA_LOCK:
        entry = {
            "episode": episode,
            "episode_num": episode_num,
            "updated_at": datetime.now().isoformat(),
            "time_str": time_str,
            "last_seconds": last_seconds,
            "duration": duration,
            "media_name": media_name or history_key,
            "display_name": display_name or history_key,
            "episode_display_name": normalize_episode_display_name(episode_display_name),
        }

        if _use_sqlite_watch_store(_constants.WATCH_HISTORY_FILE):
            with _watch_write() as conn:
                _seed_history(conn)
                db_save_watch_history_entry(history_key, entry, conn=conn)
            _schedule_watch_json_backup_flush("history")
            return

        history = load_history_data()
        history[history_key] = entry
        save_watch_json_file(_constants.WATCH_HISTORY_FILE, history, "Watch history")


def remove_watch_history_entry(history_key):
    with _constants.WATCH_DATA_LOCK:
        if _use_sqlite_watch_store(_constants.WATCH_HISTORY_FILE):
            with _watch_write() as conn:
                _seed_history(conn)
                removed = conn.execute(
                    "DELETE FROM watch_history WHERE history_key = ?", (str(history_key),)
                ).rowcount > 0
            if removed:
                _schedule_watch_json_backup_flush("history")
            return removed

        history = load_history_data()
        if history_key not in history:
            return False

        history.pop(history_key, None)
        save_watch_json_file(_constants.WATCH_HISTORY_FILE, history, "Watch history")
        return True


def remove_episode_watch_status(anime_name, episode):
    with _constants.WATCH_DATA_LOCK:
        if _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
            with _watch_write() as conn:
                _seed_status(conn)
                removed = db_remove_episode_watch_status(anime_name, episode, conn=conn)
            if removed:
                _schedule_watch_json_backup_flush("status")
            return removed

        status = load_watch_status()
        episodes = status.get(anime_name)
        if not isinstance(episodes, dict) or episode not in episodes:
            return False
        episodes.pop(episode)
        if not episodes:
            status.pop(anime_name)
        save_watch_json_file(_constants.WATCH_STATUS_FILE, status, "Watch status")
        return True


def load_watch_status(*, strict=False, conn=None):
    if not _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
        return load_watch_json_file(_constants.WATCH_STATUS_FILE, "Watch status")

    status_data = {}
    try:
        with (nullcontext(conn) if conn is not None else db_connection(timeout=0.15)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT anime_name, episode, watched, progress, duration, current_seconds, updated_at
                FROM episode_watch_status
                """
            ).fetchall()
            for row in rows:
                anime = row["anime_name"]
                ep = row["episode"]
                if anime not in status_data:
                    status_data[anime] = {}
                status_data[anime][ep] = {
                    "watched": bool(row["watched"]),
                    "progress": row["progress"] if row["progress"] is not None else 0,
                    "duration": row["duration"] if row["duration"] is not None else 0,
                    "current_seconds": row["current_seconds"] if row["current_seconds"] is not None else 0,
                    "updated_at": row["updated_at"] or ""
                }
    except (sqlite3.Error, OSError) as error:
        if strict:
            raise
        debug_log(f"Watch status SQLite read failed: {error}")
        return load_watch_json_file(_constants.WATCH_STATUS_FILE, "Watch status", repair=False)

    return status_data


def save_watch_status(status_data):
    with _constants.WATCH_DATA_LOCK:
        if _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
            with _watch_write() as conn:
                _seed_status(conn)
                db_sync_all_watch_status(status_data, conn=conn)
            status_data = load_watch_status(strict=True)
        _cancel_watch_json_flush_timer("status")
        save_watch_json_file(_constants.WATCH_STATUS_FILE, status_data, "Watch status")


def _read_episode_status(conn, anime_name, episode):
    row = conn.execute(
        """
        SELECT watched, progress, duration, current_seconds, updated_at
        FROM episode_watch_status WHERE anime_name = ? AND episode = ?
        """,
        (str(anime_name), str(episode)),
    ).fetchone()
    if row is None:
        return {}
    return _episode_status_from_row(row)


def _episode_status_from_row(row):
    return {
        "watched": bool(row[0]),
        "progress": row[1] or 0,
        "duration": row[2] or 0,
        "current_seconds": row[3] or 0,
        "updated_at": row[4] or "",
    }


def get_episode_watch_status(anime_name, episode):
    if not anime_name or not episode:
        return {}
    if _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
        try:
            with db_connection(timeout=0.15) as conn:
                return _read_episode_status(conn, anime_name, episode)
        except (sqlite3.Error, OSError) as error:
            debug_log(f"Episode SQLite read failed: {error}")
            data = load_watch_json_file(_constants.WATCH_STATUS_FILE, "Watch status", repair=False)
    else:
        data = load_watch_status()
    return data.get(anime_name, {}).get(episode, {})


def get_episode_watch_status_batch(anime_name):
    if not anime_name:
        return {}
    if _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
        try:
            with db_connection(timeout=0.15) as conn:
                rows = conn.execute(
                    """
                    SELECT watched, progress, duration, current_seconds, updated_at, episode
                    FROM episode_watch_status WHERE anime_name = ?
                    """,
                    (str(anime_name),),
                )
                return {row[5]: _episode_status_from_row(row) for row in rows}
        except (sqlite3.Error, OSError) as error:
            debug_log(f"Episode SQLite read failed: {error}")
            data = load_watch_json_file(_constants.WATCH_STATUS_FILE, "Watch status", repair=False)
    else:
        data = load_watch_status()
    return data.get(anime_name, {})


def _episode_transition(previous, data, threshold):
    status = {"watched": False, "progress": 0, "duration": 0}
    status.update(previous)
    status.update(data or {})
    if threshold is not None:
        status["watched"] = bool(previous.get("watched")) or status["progress"] >= threshold
    status["updated_at"] = datetime.now().isoformat()
    return status


def update_episode_watch_status(anime_name, episode, data, *, threshold=None, on_watched=None,
                                on_unwatched=None):
    with _constants.WATCH_DATA_LOCK:
        if _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE):
            with _watch_write() as conn:
                _seed_status(conn)
                previous = _read_episode_status(conn, anime_name, episode)
                status = _episode_transition(previous, data, threshold)
                db_save_episode_watch_status(anime_name, episode, status, conn=conn)
            _schedule_watch_json_backup_flush("status")
        else:
            status_data = load_watch_status()
            anime_status = status_data.setdefault(anime_name, {})
            previous = anime_status.get(episode, {})
            status = _episode_transition(previous, data, threshold)
            anime_status[episode] = status
            save_watch_json_file(_constants.WATCH_STATUS_FILE, status_data, "Watch status")

    # The committed transition controls whether this request dispatches a callback.
    if bool(previous.get("watched")) != bool(status["watched"]):
        callback = on_watched if status["watched"] else on_unwatched
        if callback:
            try:
                callback(anime_name, episode)
            except Exception as error:
                debug_log(f"Watch status callback failed: {error}")
    return status


def _watch_callback(name):
    main_callback = getattr(sys.modules.get("main"), name, None)
    if callable(main_callback):
        return main_callback
    from anibase.integrations import mal
    return getattr(mal, name)


def mark_episode_watched(anime_name, episode, scrobble_callback=None, allow_scrobble=True):
    callback = (scrobble_callback or _watch_callback("trigger_mal_scrobble_if_enabled")) if allow_scrobble else None
    return update_episode_watch_status(
        anime_name, episode, {"watched": True, "progress": 100}, on_watched=callback,
    )


def mark_episode_unwatched(anime_name, episode, clear_scrobble_callback=None, allow_scrobble=True):
    callback = (clear_scrobble_callback or _watch_callback("clear_mal_scrobble_record")) if allow_scrobble else None
    return update_episode_watch_status(
        anime_name, episode, {"watched": False, "progress": 0}, on_unwatched=callback,
    )


def db_save_watch_history_entry(history_key, entry, conn=None):
    if not history_key or not isinstance(entry, dict):
        return
    query = """
        INSERT OR REPLACE INTO watch_history (
            history_key, episode, episode_num, updated_at, time_str,
            last_seconds, duration, media_name, display_name, episode_display_name
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        str(history_key),
        str(entry.get("episode") or ""),
        entry.get("episode_num"),
        str(entry.get("updated_at") or datetime.now().isoformat()),
        entry.get("time_str"),
        float(entry.get("last_seconds") or 0.0),
        float(entry.get("duration") or 0.0),
        str(entry.get("media_name") or history_key),
        str(entry.get("display_name") or history_key),
        entry.get("episode_display_name"),
    )
    if conn is not None:
        conn.execute(query, params)
    else:
        with _watch_write() as c:
            _seed_history(c)
            c.execute(query, params)


def db_remove_watch_history_entry(history_key, conn=None):
    if not history_key:
        return
    query = "DELETE FROM watch_history WHERE history_key = ?"
    if conn is not None:
        conn.execute(query, (str(history_key),))
    else:
        with _watch_write() as c:
            _seed_history(c)
            c.execute(query, (str(history_key),))


def db_save_episode_watch_status(anime_name, episode, entry, conn=None):
    if not anime_name or not episode or not isinstance(entry, dict):
        return
    query = """
        INSERT OR REPLACE INTO episode_watch_status (
            anime_name, episode, watched, progress, duration, current_seconds, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        str(anime_name),
        str(episode),
        1 if entry.get("watched") else 0,
        float(entry.get("progress") or 0.0),
        float(entry.get("duration") or 0.0),
        float(entry.get("current_seconds") or 0.0),
        str(entry.get("updated_at") or datetime.now().isoformat()),
    )
    if conn is not None:
        conn.execute(query, params)
    else:
        with _watch_write() as c:
            _seed_status(c)
            c.execute(query, params)


def db_sync_all_watch_history(history_dict, conn=None):
    if not isinstance(history_dict, dict):
        return
    def _do_sync(c):
        for k, v in history_dict.items():
            if isinstance(v, dict):
                db_save_watch_history_entry(k, v, conn=c)
    if conn is not None:
        _do_sync(conn)
    else:
        with _watch_write() as c:
            _seed_history(c)
            _do_sync(c)


def db_sync_all_watch_status(status_dict, conn=None):
    if not isinstance(status_dict, dict):
        return
    def _do_sync(c):
        for anime, eps in status_dict.items():
            if isinstance(eps, dict):
                for ep, data in eps.items():
                    if isinstance(data, dict):
                        db_save_episode_watch_status(anime, ep, data, conn=c)
    if conn is not None:
        _do_sync(conn)
    else:
        with _watch_write() as c:
            _seed_status(c)
            _do_sync(c)


def db_remove_episode_watch_status(anime_name, episode=None, conn=None):
    if not anime_name:
        return
    if episode:
        query = "DELETE FROM episode_watch_status WHERE anime_name = ? AND episode = ?"
        params = (str(anime_name), str(episode))
    else:
        query = "DELETE FROM episode_watch_status WHERE anime_name = ?"
        params = (str(anime_name),)

    if conn is not None:
        return conn.execute(query, params).rowcount > 0
    else:
        with _watch_write() as c:
            _seed_status(c)
            return c.execute(query, params).rowcount > 0


def db_cleanup_watch_data_for_anime(anime_name, safe_name=None, conn=None):
    if not anime_name:
        return
    safe_name = safe_name or safe_cache_name(anime_name)
    def _do_cleanup(c):
        c.execute(
            "DELETE FROM episode_watch_status WHERE anime_name = ? OR anime_name = ?",
            (str(anime_name), str(safe_name))
        )
        c.execute(
            """
            DELETE FROM watch_history
            WHERE history_key = ? OR history_key = ?
               OR media_name = ? OR media_name = ?
            """,
            (str(anime_name), str(safe_name), str(anime_name), str(safe_name))
        )
    if conn is not None:
        _do_cleanup(conn)
    else:
        try:
            with db_connection() as c:
                _do_cleanup(c)
        except Exception as e:
            debug_log(f"db_cleanup_watch_data_for_anime error: {e}")


def cleanup_watch_data_for_anime(anime_name, safe_name, summary):
    with _constants.WATCH_DATA_LOCK:
        _cancel_watch_json_flush_timer("history")
        _cancel_watch_json_flush_timer("status")

        migrate_watch_data_from_json_to_db()
        history = load_history_data(strict=True)
        cleaned_history = {}
        removed_history = 0
        removed_history_keys = set()

        for history_key, data in history.items():
            media_name = data.get("media_name") if isinstance(data, dict) else None
            matches = (
                history_key == anime_name
                or safe_cache_name(history_key) == safe_name
                or media_name == anime_name
                or safe_cache_name(media_name) == safe_name
            )

            if matches:
                removed_history += 1
                removed_history_keys.add(history_key)
                continue

            cleaned_history[history_key] = data

        if removed_history:
            summary["removed_watch_entries"] += removed_history
            summary["details"].append(
                f"Removed {removed_history} watch history entries for {anime_name}"
            )

        status_data = load_watch_status(strict=True)
        removed_status = 0
        removed_status_keys = set()
        for status_key in list(status_data.keys()):
            if status_key == anime_name or safe_cache_name(status_key) == safe_name:
                status_data.pop(status_key, None)
                removed_status += 1
                removed_status_keys.add(status_key)

        if removed_status:
            summary["removed_watch_entries"] += removed_status
            summary["details"].append(
                f"Removed {removed_status} watch status entries for {anime_name}"
            )

        sqlite_history = _use_sqlite_watch_store(_constants.WATCH_HISTORY_FILE)
        sqlite_status = _use_sqlite_watch_store(_constants.WATCH_STATUS_FILE)
        if sqlite_history or sqlite_status:
            with _watch_write() as conn:
                if sqlite_status:
                    for key in {anime_name, safe_name, *removed_status_keys}:
                        db_remove_episode_watch_status(key, conn=conn)
                if sqlite_history:
                    for key in {anime_name, safe_name, *removed_history_keys}:
                        conn.execute(
                            "DELETE FROM watch_history WHERE history_key = ? OR media_name = ?",
                            (key, key),
                        )
        if removed_history or sqlite_history:
            save_watch_json_file(_constants.WATCH_HISTORY_FILE, cleaned_history, "Watch history")
        if removed_status or sqlite_status:
            save_watch_json_file(_constants.WATCH_STATUS_FILE, status_data, "Watch status")


def migrate_watch_data_from_json_to_db(conn=None):
    """Seed each legacy watch store once, inside the transaction that records its marker."""
    if conn is not None:
        _seed_history(conn)
        _seed_status(conn)
    elif any(_use_sqlite_watch_store(path) for path in (
        _constants.WATCH_HISTORY_FILE, _constants.WATCH_STATUS_FILE,
    )):
        with _constants.WATCH_DATA_LOCK, _watch_write() as conn:
            _seed_history(conn)
            _seed_status(conn)
