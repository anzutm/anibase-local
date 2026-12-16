# anibase/web/api/backup_routes.py
"""Portable settings, mappings, watch history, and user review backup/restore endpoints."""

import copy
import json
import math
import os
import sqlite3
import time
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import quote_plus

from flask import jsonify, redirect, request, send_file

from anibase import watch
from anibase.db import is_sqlite_busy
from anibase.integrations.mal import _owner_id, get_mal_session, load_mal_scrobble_history
from anibase.utils import atomic_write_json_file, get_watch_backup_file
from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import host_only, require_action_token


def _request_wants_json():
    return (
        request.is_json
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )


def _backup_error_response(message, status_code=400, want_json=False):
    if want_json:
        return jsonify({"ok": False, "error": message}), status_code
    return redirect(f"/settings?backup_error={quote_plus(message)}")


def _validate_backup_payload(payload, max_schema_version):
    """Validate AniBase backup schema version and section types before mutating state."""
    if not isinstance(payload, dict) or payload.get("format") != "anibase-settings-backup":
        return False, "Invalid AniBase backup file format"

    raw_version = payload.get("version", 1)
    if isinstance(raw_version, bool) or not isinstance(raw_version, int) or raw_version < 1 or raw_version > int(max_schema_version):
        return False, f"Unsupported backup schema version: {raw_version}"

    if "settings" in payload and not isinstance(payload["settings"], dict):
        return False, "Invalid backup schema: 'settings' must be an object"

    legacy_settings = payload.get("settings", {})
    if "mappings" not in payload:
        for key in ("anilist_mappings", "auto_import_mappings", "episode_display_names"):
            if key in legacy_settings and not isinstance(legacy_settings[key], dict):
                return False, f"Invalid backup schema: 'settings.{key}' must be an object"

    if "mappings" in payload:
        mappings = payload["mappings"]
        if not isinstance(mappings, dict):
            return False, "Invalid backup schema: 'mappings' must be an object"
        for map_key in ("anilist_mappings", "auto_import_mappings", "episode_display_names"):
            if map_key in mappings and not isinstance(mappings[map_key], dict):
                return False, f"Invalid backup schema: 'mappings.{map_key}' must be an object"

    if "watch_history" in payload:
        wh = payload["watch_history"]
        if not isinstance(wh, dict) or any(not isinstance(v, dict) for v in wh.values()):
            return False, "Invalid backup schema: 'watch_history' must be a dictionary of objects"

    if "watch_status" in payload:
        ws = payload["watch_status"]
        if not isinstance(ws, dict) or any(not isinstance(v, dict) for v in ws.values()):
            return False, "Invalid backup schema: 'watch_status' must be a dictionary of objects"

    if "user_reviews" in payload:
        ur = payload["user_reviews"]
        if not isinstance(ur, list) or any(not isinstance(item, dict) for item in ur):
            return False, "Invalid backup schema: 'user_reviews' must be a list of objects"

    if "tracker" in payload and not isinstance(payload["tracker"], dict):
        return False, "Invalid backup schema: 'tracker' must be an object"

    try:
        _validate_restore_rows(payload)
    except (TypeError, ValueError, OverflowError, OSError):
        return False, "Invalid backup data in watch history, reviews, mappings, or tracker"
    return True, ""


_MAPPING_KEYS = ("anilist_mappings", "auto_import_mappings", "episode_display_names")


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("Invalid number")
    converted = float(value)
    if not math.isfinite(converted):
        raise ValueError("Invalid number")
    return converted


def _stamp(value):
    if not value:
        return 0
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).timestamp()
        except ValueError:
            pass
    return _number(value)


def _validate_restore_rows(payload):
    for section in ("watch_history", "watch_status"):
        items = payload.get(section, {})
        if section == "watch_status":
            if any(not isinstance(row, dict) for eps in items.values() for row in eps.values()):
                raise ValueError("Invalid episode status")
            rows = (row for eps in items.values() for row in eps.values())
        else:
            rows = items.values()
        for row in rows:
            _stamp(row.get("updated_at"))
            for field in ("episode_num", "last_seconds", "duration", "progress", "current_seconds"):
                if row.get(field) not in (None, ""):
                    _number(row[field])
            for field in ("episode", "media_name", "time_str", "display_name", "episode_display_name"):
                if row.get(field) is not None and not isinstance(row[field], str):
                    raise ValueError("Invalid watch data")
    for row in payload.get("user_reviews", []):
        if not isinstance(row.get("anime_name"), str) or not row["anime_name"].strip():
            raise ValueError("Missing review title")
        if not 0 <= int(row.get("score") or 0) <= 10:
            raise ValueError("Invalid review score")
        if row.get("mal_id") and _owner_id(row["mal_id"]) is None:
            raise ValueError("Invalid review ID")
        _stamp(row.get("updated_at"))
        if row.get("comments") is not None and not isinstance(row["comments"], str):
            raise ValueError("Invalid review comment")
    settings = payload.get("settings", {})
    maps = payload.get("mappings", settings)
    if any(not isinstance(episodes, dict) for episodes in maps.get("episode_display_names", {}).values()):
        raise ValueError("Invalid episode display names")
    tracker = payload.get("tracker", {})
    for section in ("mal_pending_scrobbles", "ongoing_watchlist"):
        if section in tracker and (not isinstance(tracker[section], list)
                                   or any(not isinstance(row, dict) for row in tracker[section])):
            raise ValueError("Invalid tracker rows")
    if "mal_scrobble_cache" in tracker and not isinstance(tracker["mal_scrobble_cache"], dict):
        raise ValueError("Invalid scrobble history")
    if tracker.get("mal_owner_id") is not None and _owner_id(tracker["mal_owner_id"]) is None:
        raise ValueError("Invalid MyAnimeList owner")
    manual_updates = tracker.get("mal_manual_updates", {})
    if not isinstance(manual_updates, dict) or any(
        not _owner_id(key) or _number(value) < 0 for key, value in manual_updates.items()
    ):
        raise ValueError("Invalid manual progress timestamps")
    for item in tracker.get("mal_pending_scrobbles", []):
        if not all(isinstance(item.get(key), str) and item[key].strip() for key in ("anime_name", "episode")):
            raise ValueError("Invalid tracker title or episode")
        if not _owner_id(item.get("ep_num")) or (item.get("mal_id") and not _owner_id(item["mal_id"])):
            raise ValueError("Invalid tracker episode or ID")
        for field in ("created_at", "attempts", "last_attempt_at", "retry_at"):
            if item.get(field) is not None and _number(item[field]) < 0:
                raise ValueError("Invalid retry data")
    for item in tracker.get("mal_scrobble_cache", {}).values():
        if not isinstance(item, dict):
            raise ValueError("Invalid scrobble history row")
        for key in ("mal_id", "ep_num"):
            if item.get(key) is not None and not _owner_id(item[key]):
                raise ValueError("Invalid scrobble history ID")
        if item.get("timestamp") is not None:
            _number(item["timestamp"])


def _settings_for_restore(api, payload, current, do_settings, do_mappings):
    settings = copy.deepcopy(current)
    stats = []
    if do_settings and "settings" in payload:
        allowed = api.get_default_settings().keys() - {"action_token", "vlc_path", "lendrive_cookie", *_MAPPING_KEYS}
        settings.update({key: value for key, value in payload["settings"].items() if key in allowed})
        stats.append("Preferences")
    if do_mappings:
        source = payload.get("mappings", payload.get("settings", {}))
        if any(key in source for key in _MAPPING_KEYS):
            for key in _MAPPING_KEYS[:2]:
                settings.setdefault(key, {}).update(source.get(key, {}))
            for anime, episodes in source.get("episode_display_names", {}).items():
                settings.setdefault("episode_display_names", {}).setdefault(anime, {}).update(episodes)
            stats.append("Mappings")
    return settings, stats


def _restore_watch_rows(api, conn, payload):
    mirrors = {}
    for section, path, label, read, seed in (
        ("watch_history", api.constants.WATCH_HISTORY_FILE, "Watch history", watch.load_history_data, watch._seed_history),
        ("watch_status", api.constants.WATCH_STATUS_FILE, "Watch status", watch.load_watch_status, watch._seed_status),
    ):
        imported = payload.get(section)
        if not imported:
            continue
        sqlite_store = watch._use_sqlite_watch_store(path)
        if sqlite_store:
            seed(conn)
        current = read(strict=True, conn=conn)
        if section == "watch_history":
            for key, row in imported.items():
                if key in current and _stamp(current[key].get("updated_at")) > _stamp(row.get("updated_at")):
                    continue
                if sqlite_store:
                    watch.db_save_watch_history_entry(key, row, conn=conn)
                current[key] = row
        else:
            for name, episodes in imported.items():
                target = current.setdefault(name, {})
                for filename, row in episodes.items():
                    if filename in target and _stamp(target[filename].get("updated_at")) > _stamp(row.get("updated_at")):
                        continue
                    if sqlite_store:
                        watch.db_save_episode_watch_status(name, filename, row, conn=conn)
                    target[filename] = row
        mirrors[path] = (read(strict=True, conn=conn) if sqlite_store else current, label)
    return mirrors


def _restore_mal_tracker(conn, tracker, session):
    owner = _owner_id(tracker.get("mal_owner_id"))
    owned = session is not None and owner is not None and session.owner_id == owner
    waiting = tracker.get("mal_pending_scrobbles", [])
    history = tracker.get("mal_scrobble_cache", {})
    watermarks = tracker.get("mal_manual_updates", {})
    if not owned:
        return 0, len(waiting) + len(history) + len(watermarks)
    count = skipped = 0
    for mal_id, updated in watermarks.items():
        conn.execute("""
            INSERT INTO mal_mutation_watermarks VALUES (?, ?, ?)
            ON CONFLICT(owner_id, mal_id) DO UPDATE SET manual_at = max(manual_at, excluded.manual_at)
        """, (owner, int(mal_id), _number(updated)))
    for row in waiting:
        if _owner_id(row.get("owner_id")) != owner:
            skipped += 1
            continue
        conn.execute("""
            INSERT INTO mal_pending_scrobbles (
                owner_id, auth_generation, anime_name, episode, ep_num, mal_id, status,
                attempts, last_attempt_at, last_error, created_at, retry_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(owner_id, anime_name, episode) DO NOTHING
        """, (
            owner, session.generation, row["anime_name"], row["episode"],
            int(row["ep_num"]), _owner_id(row.get("mal_id")), str(row.get("status") or "watching"),
            int(row.get("attempts") or 0), float(row.get("last_attempt_at") or 0),
            str(row.get("last_error") or "")[:255], float(row.get("created_at") or 0),
            float(row.get("retry_at") or 0),
        ))
        count += 1
    for row in history.values():
        if not _owner_id(row.get("mal_id")) or not _owner_id(row.get("ep_num")):
            skipped += 1
            continue
        conn.execute("""
            INSERT OR IGNORE INTO mal_scrobble_history VALUES (?, ?, ?, ?, ?, ?)
        """, (
            owner, int(row["mal_id"]), int(row["ep_num"]), float(row.get("timestamp") or 0),
            str(row.get("status") or "watching"), str(row.get("title") or ""),
        ))
        count += 1
    return count, skipped


def _read_restore_files(paths):
    files = {}
    for path in paths:
        try:
            with open(path, encoding="utf-8") as handle:
                files[path] = {"exists": True, "data": json.load(handle)}
        except FileNotFoundError:
            files[path] = {"exists": False}
    return files


def _remove_restore_file(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def _rollback_restore_files(api, files, previous_settings, observer_changed):
    for path, snapshot in files.items():
        if snapshot["exists"]:
            atomic_write_json_file(path, snapshot["data"], "Backup restore rollback", private=True)
        else:
            _remove_restore_file(path)
    if observer_changed:
        api.apply_settings(previous_settings)
        api.reconfigure_library_observer(strict=True)
    if _read_restore_files(files) != files:
        raise OSError("Restored files do not match the recovery snapshot")


@host_only
@require_action_token
def export_settings_backup():
    """Download portable personal settings, mappings, watch history, reviews, and tracker state as JSON."""
    api = _api()
    if request.method == "POST":
        want_settings = "include_settings" in request.form
        want_mappings = "include_mappings" in request.form
        want_history = "include_watch_history" in request.form
        want_reviews = "include_reviews" in request.form
        want_tracker = ("include_tracker" in request.form) or not any(
            k.startswith("include_") for k in request.form.keys()
        )
    else:
        has_selective_args = any(k.startswith("include_") for k in request.args.keys())
        want_settings = request.args.get("include_settings", "1") in ("1", "true", "on")
        want_mappings = request.args.get("include_mappings", "1") in ("1", "true", "on")
        want_history = request.args.get("include_watch_history", "1") in ("1", "true", "on")
        want_reviews = request.args.get("include_reviews", "1") in ("1", "true", "on")
        if "include_tracker" in request.args:
            want_tracker = request.args.get("include_tracker", "0") in ("1", "true", "on")
        else:
            want_tracker = not has_selective_args

    raw_settings = api.load_settings()
    backup_settings = dict(raw_settings)
    backup_settings.pop("action_token", None)
    backup_settings.pop("vlc_path", None)

    anilist_mappings = backup_settings.get("anilist_mappings", {})
    auto_import_mappings = backup_settings.get("auto_import_mappings", {})
    episode_display_names = backup_settings.get("episode_display_names", {})

    if not want_mappings:
        backup_settings.pop("anilist_mappings", None)
        backup_settings.pop("auto_import_mappings", None)
        backup_settings.pop("episode_display_names", None)

    included_sections = []
    export_warnings = []
    payload = {
        "format": "anibase-settings-backup",
        "version": api.SETTINGS_BACKUP_SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "app_version": api.APP_VERSION,
        "included_sections": included_sections,
    }

    if want_settings:
        payload["settings"] = backup_settings
        included_sections.append("settings")

    if want_mappings:
        payload["mappings"] = {
            "anilist_mappings": anilist_mappings if isinstance(anilist_mappings, dict) else {},
            "auto_import_mappings": auto_import_mappings if isinstance(auto_import_mappings, dict) else {},
            "episode_display_names": episode_display_names if isinstance(episode_display_names, dict) else {},
        }
        if want_settings:
            payload["settings"]["anilist_mappings"] = anilist_mappings
            payload["settings"]["auto_import_mappings"] = auto_import_mappings
            payload["settings"]["episode_display_names"] = episode_display_names
        included_sections.append("mappings")

    if want_history:
        history_data = api.load_history_data()
        status_data = api.load_watch_status()
        payload["watch_history"] = history_data if isinstance(history_data, dict) else {}
        payload["watch_status"] = status_data if isinstance(status_data, dict) else {}
        included_sections.append("watch_history")

    if want_reviews:
        reviews = []
        reviews_ok = True
        try:
            with api.db_connection() as conn:
                rows = conn.execute(
                    "SELECT anime_name, mal_id, score, comments, updated_at FROM anime_user_reviews"
                ).fetchall()
                for r in rows:
                    reviews.append({
                        "anime_name": r[0],
                        "mal_id": r[1],
                        "score": r[2],
                        "comments": r[3] or "",
                        "updated_at": r[4],
                    })
        except Exception as e:
            reviews_ok = False
            api.app_log(f"Export reviews error: {e}", "ERROR")
            export_warnings.append("Failed to export user reviews.")
        if reviews_ok:
            payload["user_reviews"] = reviews
            included_sections.append("reviews")

    if want_tracker:
        tracker_data = {}
        try:
            with api.db_connection() as conn:
                session = get_mal_session()
                owner = session.owner_id if session else None
                tracker_data["mal_owner_id"] = owner
                tracker_data["mal_manual_updates"] = dict(conn.execute(
                    "SELECT mal_id, manual_at FROM mal_mutation_watermarks WHERE owner_id = ?", (owner,),
                ))
                conn.row_factory = sqlite3.Row
                tracker_data["mal_pending_scrobbles"] = [dict(row) for row in conn.execute("""
                    SELECT owner_id, anime_name, episode, ep_num, mal_id, status, created_at,
                           attempts, last_attempt_at, last_error, retry_at
                    FROM mal_pending_scrobbles WHERE owner_id = ? OR owner_id IS NULL
                """, (owner,))]
        except Exception as e:
            api.app_log(f"Export tracker tables error: {e}", "WARN")
            export_warnings.append("Failed to export tracker tables.")
            tracker_data = None

        if tracker_data is not None:
            with api.constants.MAL_AUTH_LOCK:
                current = get_mal_session()
                tracker_data["mal_scrobble_cache"] = (
                    load_mal_scrobble_history() if current == session else {}
                )
            payload["tracker"] = tracker_data
            included_sections.append("tracker")

    if export_warnings:
        payload["export_warnings"] = export_warnings

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    filename = f"anibase-backup-{date_str}.json"
    buffer = BytesIO(json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8"))
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/json",
    )


@host_only
@require_action_token
def inspect_settings_backup():
    """Inspects a backup file and returns its schema, metadata, and data counts without restoring."""
    api = _api()
    upload = request.files.get("backup_file")
    if not upload or not upload.filename:
        return jsonify({"ok": False, "error": "No backup file selected"}), 400
    try:
        payload = json.load(upload.stream)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return jsonify({"ok": False, "error": "Backup file is not valid JSON"}), 400

    valid, err_msg = _validate_backup_payload(payload, api.SETTINGS_BACKUP_SCHEMA_VERSION)
    if not valid:
        return jsonify({"ok": False, "error": err_msg}), 400

    version = payload.get("version", 1)
    created_at = payload.get("created_at", "")
    app_version = payload.get("app_version", "unknown")

    settings_dict = payload.get("settings", {})
    has_settings = isinstance(settings_dict, dict) and bool(settings_dict)

    mappings_dict = payload.get("mappings")
    if not isinstance(mappings_dict, dict):
        mappings_dict = {
            "anilist_mappings": settings_dict.get("anilist_mappings", {}),
            "auto_import_mappings": settings_dict.get("auto_import_mappings", {}),
            "episode_display_names": settings_dict.get("episode_display_names", {}),
        }
    anilist_map_count = len(mappings_dict.get("anilist_mappings", {}) or {})
    auto_import_map_count = len(mappings_dict.get("auto_import_mappings", {}) or {})
    episode_names_count = sum(
        len(eps)
        for eps in (mappings_dict.get("episode_display_names", {}) or {}).values()
        if isinstance(eps, dict)
    )

    watch_history = payload.get("watch_history", {})
    watch_status = payload.get("watch_status", {})
    history_count = len(watch_history) if isinstance(watch_history, dict) else 0
    status_episode_count = (
        sum(len(eps) for eps in watch_status.values() if isinstance(eps, dict))
        if isinstance(watch_status, dict)
        else 0
    )

    user_reviews = payload.get("user_reviews", [])
    review_count = len(user_reviews) if isinstance(user_reviews, list) else 0

    tracker_dict = payload.get("tracker") if isinstance(payload.get("tracker"), dict) else {}
    pending_scrobbles = tracker_dict.get("mal_pending_scrobbles") or []
    has_tracker = bool(
        tracker_dict.get("mal_manual_updates")
        or (isinstance(pending_scrobbles, list) and pending_scrobbles)
        or (isinstance(tracker_dict.get("mal_scrobble_cache"), dict) and tracker_dict.get("mal_scrobble_cache"))
    )

    return jsonify({
        "ok": True,
        "format": payload.get("format"),
        "version": version,
        "created_at": created_at,
        "app_version": app_version,
        "summary": {
            "has_settings": has_settings,
            "settings_count": len(settings_dict) if has_settings else 0,
            "has_mappings": bool(anilist_map_count or auto_import_map_count or episode_names_count),
            "anilist_mappings_count": anilist_map_count,
            "auto_import_mappings_count": auto_import_map_count,
            "episode_display_names_count": episode_names_count,
            "has_watch_history": bool(history_count or status_episode_count),
            "watch_history_count": history_count,
            "watch_status_count": status_episode_count,
            "has_reviews": bool(review_count),
            "review_count": review_count,
            "has_tracker": has_tracker,
        },
    })


@host_only
@require_action_token
def import_settings_backup():
    api = _api()
    want_json = _request_wants_json()

    upload = request.files.get("backup_file")
    if not upload or not upload.filename:
        return _backup_error_response("No backup file selected", 400, want_json=want_json)
    try:
        payload = json.load(upload.stream)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return _backup_error_response("Backup file is not valid JSON", 400, want_json=want_json)

    valid, err_msg = _validate_backup_payload(payload, api.SETTINGS_BACKUP_SCHEMA_VERSION)
    if not valid:
        return _backup_error_response(err_msg, 400, want_json=want_json)

    selected = {key for key in request.form if key.startswith("restore_")}
    do_settings = not selected or "restore_settings" in selected
    do_mappings = not selected or "restore_mappings" in selected
    do_history = not selected or "restore_watch_history" in selected
    do_reviews = not selected or "restore_reviews" in selected
    do_tracker = "restore_tracker" in selected

    stats, warnings = [], []
    constants = api.constants
    journal_path = os.path.join(os.path.dirname(constants.DB_PATH), "backup-restore-recovery.json")
    with constants.WATCH_DATA_LOCK, constants.MAL_AUTH_LOCK, constants.SETTINGS_LOCK:
        if os.path.exists(journal_path):
            return _backup_error_response("An earlier restore needs recovery before you can restore again.", 409, want_json)
        previous_settings = api.load_settings()
        merged, settings_sections = _settings_for_restore(api, payload, previous_settings, do_settings, do_mappings)
        files = {}
        observer_changed = False
        try:
            with api.db_connection(timeout=0.3) as conn:
                conn.execute("BEGIN IMMEDIATE")
                mirrors = _restore_watch_rows(api, conn, payload) if do_history else {}
                if mirrors:
                    stats.append("Watch History & Progress")

                if do_reviews:
                    count = 0
                    for row in payload.get("user_reviews", []):
                        count += api.save_user_anime_review(
                            row["anime_name"], mal_id=row.get("mal_id"), score=row.get("score", 0),
                            comments=row.get("comments", ""), conn=conn,
                            updated_at=_stamp(row.get("updated_at") or payload.get("created_at")),
                        )
                    if count:
                        stats.append(f"{count} Reviews")

                tracker = payload.get("tracker", {})
                if tracker and do_tracker:
                    restored, held = _restore_mal_tracker(conn, tracker, get_mal_session())
                    if restored:
                        stats.append("MyAnimeList Tracker")
                    if held:
                        warnings.append(f"{held} MyAnimeList tracker items were held because ownership could not be verified.")
                elif tracker:
                    warnings.append("Tracker data was skipped. Select Tracker to restore it.")

                paths = [path for main_path in mirrors for path in (main_path, get_watch_backup_file(main_path))]
                if settings_sections:
                    paths.append(constants.SETTINGS_FILE)
                if paths:
                    files = _read_restore_files(paths)
                    atomic_write_json_file(journal_path, {"files": files}, "Backup restore recovery", private=True)
                for path, (data, label) in mirrors.items():
                    watch.save_watch_json_file(path, data, label, strict=True)
                    if any(
                        snapshot.get("data") != data
                        for snapshot in _read_restore_files((path, get_watch_backup_file(path))).values()
                    ):
                        raise OSError("Could not verify the restored watch mirror")
                if settings_sections:
                    api.save_settings(merged)
                    applied = api.load_settings()
                    observer_changed = True
                    api.apply_settings(applied)
                    if "Preferences" in settings_sections:
                        api.reconfigure_library_observer(strict=True)
                        api.start_auto_import_worker()
                    stats[:0] = settings_sections
        except Exception as exc:
            api.app_log(f"Backup restore failed: {exc}", "ERROR")
            if files:
                try:
                    _rollback_restore_files(api, files, previous_settings, observer_changed)
                    _remove_restore_file(journal_path)
                except Exception as rollback_error:
                    api.app_log(f"Backup restore recovery is pending: {rollback_error}", "ERROR")
                    return _backup_error_response("Backup restore failed. A recovery snapshot was kept.", 500, want_json)
            if is_sqlite_busy(exc):
                return _backup_error_response("Backup storage is busy. Try again shortly.", 503, want_json)
            return _backup_error_response("Backup restore failed and was rolled back to the previous state.", 500, want_json)

        try:
            _remove_restore_file(journal_path)
        except OSError:
            warnings.append("Restore succeeded, but the recovery snapshot could not be cleared.")

    summary = f"Backup restored successfully: {', '.join(stats)}." if stats else "Backup restored (no matching data sections found)."
    if warnings:
        summary += " " + " ".join(warnings)
    if want_json:
        return jsonify(ok=True, message=summary, sections_restored=stats, warnings=warnings)
    return redirect(f"/settings?backup_imported=1&backup_msg={quote_plus(summary)}")
