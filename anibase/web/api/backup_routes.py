# anibase/web/api/backup_routes.py
"""Portable settings, mappings, watch history, and user review backup/restore endpoints."""

import json
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import quote_plus

from flask import jsonify, redirect, request, send_file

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

    return True, ""


def _snapshot_restore_state(api):
    """Capture pre-restore state so partial restore failures can be rolled back cleanly."""
    snap_settings = dict(api.load_settings())
    snap_history = dict(api.load_history_data())
    snap_status = {
        anime: dict(eps) if isinstance(eps, dict) else eps
        for anime, eps in (api.load_watch_status() or {}).items()
    }
    snap_reviews = []
    snap_ongoing = []
    try:
        with api.db_connection() as conn:
            snap_reviews = conn.execute(
                "SELECT anime_name, mal_id, score, comments, updated_at FROM anime_user_reviews"
            ).fetchall()
            snap_ongoing = conn.execute(
                "SELECT anime_name, samehadaku_url, last_known_episode, latest_samehadaku_ep, last_checked_at, is_tracked, source, created_at FROM ongoing_watchlist"
            ).fetchall()
    except Exception:
        pass
    return {
        "settings": snap_settings,
        "watch_history": snap_history,
        "watch_status": snap_status,
        "reviews": snap_reviews,
        "ongoing_watchlist": snap_ongoing,
    }


def _rollback_restore_state(api, snapshot):
    """Best-effort rollback of settings, watch data, reviews, and ongoing tracker tables."""
    try:
        api.save_settings(snapshot["settings"])
        api.apply_settings(api.load_settings())
    except Exception as err:
        api.app_log(f"Backup rollback failed for settings: {err}", "ERROR")
    try:
        with api.db_connection() as conn:
            conn.execute("DELETE FROM watch_history")
            conn.execute("DELETE FROM episode_watch_status")
        api.save_watch_history(snapshot["watch_history"])
        api.save_watch_status(snapshot["watch_status"])
    except Exception as err:
        api.app_log(f"Backup rollback failed for watch data: {err}", "ERROR")
    try:
        with api.db_connection() as conn:
            conn.execute("DELETE FROM anime_user_reviews")
            if snapshot["reviews"]:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO anime_user_reviews
                    (anime_name, mal_id, score, comments, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    snapshot["reviews"],
                )
            conn.execute("DELETE FROM ongoing_watchlist")
            if snapshot["ongoing_watchlist"]:
                conn.executemany(
                    """
                    INSERT OR REPLACE INTO ongoing_watchlist
                    (anime_name, samehadaku_url, last_known_episode, latest_samehadaku_ep, last_checked_at, is_tracked, source, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    snapshot["ongoing_watchlist"],
                )
    except Exception as err:
        api.app_log(f"Backup rollback failed for database tables: {err}", "ERROR")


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
    backup_settings.pop("lendrive_cookie", None)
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
                tracker_data["ongoing_watchlist"] = [
                    {
                        "anime_name": r[0],
                        "samehadaku_url": r[1] or "",
                        "last_known_episode": r[2] or 0,
                        "latest_samehadaku_ep": r[3] or 0,
                        "last_checked_at": r[4] or 0,
                        "is_tracked": bool(r[5]),
                        "source": r[6] or "auto",
                        "created_at": r[7] or 0,
                    }
                    for r in conn.execute(
                        "SELECT anime_name, samehadaku_url, last_known_episode, latest_samehadaku_ep, last_checked_at, is_tracked, source, created_at FROM ongoing_watchlist"
                    ).fetchall()
                ]
                tracker_data["mal_pending_scrobbles"] = [
                    {
                        "anime_name": r[0],
                        "episode": r[1],
                        "ep_num": r[2],
                        "mal_id": r[3],
                        "status": r[4],
                        "created_at": r[5],
                    }
                    for r in conn.execute(
                        "SELECT anime_name, episode, ep_num, mal_id, status, created_at FROM mal_pending_scrobbles"
                    ).fetchall()
                ]
        except Exception as e:
            api.app_log(f"Export tracker tables error: {e}", "WARN")
            export_warnings.append("Failed to export tracker tables.")
            tracker_data = None

        if tracker_data is not None:
            try:
                from anibase.integrations.mal import load_mal_scrobble_history
                tracker_data["mal_scrobble_cache"] = load_mal_scrobble_history()
            except Exception:
                tracker_data["mal_scrobble_cache"] = {}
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
    ongoing_count = len(tracker_dict.get("ongoing_watchlist") or []) if isinstance(tracker_dict.get("ongoing_watchlist"), list) else 0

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
            "has_tracker": bool(ongoing_count),
            "ongoing_watchlist_count": ongoing_count,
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

    has_selective_flags = any(k.startswith("restore_") for k in request.form.keys())
    if has_selective_flags:
        do_settings = "restore_settings" in request.form
        do_mappings = "restore_mappings" in request.form
        do_watch_history = "restore_watch_history" in request.form
        do_reviews = "restore_reviews" in request.form
        do_tracker = "restore_tracker" in request.form
    else:
        do_settings = True
        do_mappings = True
        do_watch_history = True
        do_reviews = True
        do_tracker = True

    snapshot = _snapshot_restore_state(api)
    stats = []

    try:
        if do_settings and "settings" in payload and isinstance(payload["settings"], dict):
            defaults = api.get_default_settings()
            allowed_keys = set(defaults.keys()) - {"action_token", "lendrive_cookie", "vlc_path"}
            imported = {k: v for k, v in payload["settings"].items() if k in allowed_keys}
            current = api.load_settings()
            if not do_mappings:
                imported["anilist_mappings"] = current.get("anilist_mappings", {})
                imported["auto_import_mappings"] = current.get("auto_import_mappings", {})
                imported["episode_display_names"] = current.get("episode_display_names", {})

            merged = defaults
            merged.update(current)
            merged.update(imported)
            merged["action_token"] = current.get("action_token", "")
            merged["vlc_path"] = current.get("vlc_path", "")
            api.save_settings(merged)
            api.apply_settings(api.load_settings())
            api.reconfigure_library_observer()
            api.start_auto_import_worker()
            stats.append("Preferences")

        if do_mappings:
            mappings_dict = payload.get("mappings")
            if (
                not isinstance(mappings_dict, dict)
                and not do_settings
                and "settings" in payload
                and isinstance(payload["settings"], dict)
            ):
                mappings_dict = {
                    "anilist_mappings": payload["settings"].get("anilist_mappings", {}),
                    "auto_import_mappings": payload["settings"].get("auto_import_mappings", {}),
                    "episode_display_names": payload["settings"].get("episode_display_names", {}),
                }
            if isinstance(mappings_dict, dict):
                current = api.load_settings()
                if "anilist_mappings" in mappings_dict and isinstance(mappings_dict["anilist_mappings"], dict):
                    cur_maps = current.get("anilist_mappings", {})
                    cur_maps.update(mappings_dict["anilist_mappings"])
                    current["anilist_mappings"] = cur_maps
                if "auto_import_mappings" in mappings_dict and isinstance(mappings_dict["auto_import_mappings"], dict):
                    cur_aimaps = current.get("auto_import_mappings", {})
                    cur_aimaps.update(mappings_dict["auto_import_mappings"])
                    current["auto_import_mappings"] = cur_aimaps
                if "episode_display_names" in mappings_dict and isinstance(mappings_dict["episode_display_names"], dict):
                    cur_names = current.get("episode_display_names", {})
                    for anime, ep_dict in mappings_dict["episode_display_names"].items():
                        if isinstance(ep_dict, dict):
                            cur_names.setdefault(anime, {}).update(ep_dict)
                    current["episode_display_names"] = cur_names
                api.save_settings(current)
                api.apply_settings(api.load_settings())
            if not do_settings or "mappings" in payload:
                stats.append("Mappings")

        if do_watch_history:
            watch_hist = payload.get("watch_history")
            watch_stat = payload.get("watch_status")
            restored_hist = False
            restored_stat = False
            if isinstance(watch_hist, dict) and watch_hist:
                cur_hist = api.load_history_data()
                cur_hist.update(watch_hist)
                api.save_watch_history(cur_hist)
                restored_hist = True
            if isinstance(watch_stat, dict) and watch_stat:
                cur_stat = api.load_watch_status()
                for anime, eps in watch_stat.items():
                    if isinstance(eps, dict):
                        cur_stat.setdefault(anime, {}).update(eps)
                api.save_watch_status(cur_stat)
                restored_stat = True
            if restored_hist or restored_stat:
                stats.append("Watch History & Progress")

        if do_reviews and "user_reviews" in payload and isinstance(payload["user_reviews"], list):
            reviews_count = 0
            for r in payload["user_reviews"]:
                if isinstance(r, dict) and r.get("anime_name"):
                    if api.save_user_anime_review(
                        r["anime_name"],
                        mal_id=r.get("mal_id"),
                        score=r.get("score", 0),
                        comments=r.get("comments", ""),
                    ):
                        reviews_count += 1
            if reviews_count > 0:
                stats.append(f"{reviews_count} Reviews")

        if do_tracker and isinstance(payload.get("tracker"), dict):
            tracker_payload = payload["tracker"]
            ongoing_rows = tracker_payload.get("ongoing_watchlist")
            restored_tracker = 0
            if isinstance(ongoing_rows, list) and ongoing_rows:
                with api.db_connection() as conn:
                    for item in ongoing_rows:
                        if not isinstance(item, dict) or not item.get("anime_name"):
                            continue
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO ongoing_watchlist
                            (anime_name, samehadaku_url, last_known_episode, latest_samehadaku_ep, last_checked_at, is_tracked, source, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                str(item["anime_name"]),
                                str(item.get("samehadaku_url") or ""),
                                float(item.get("last_known_episode") or 0),
                                float(item.get("latest_samehadaku_ep") or 0),
                                float(item.get("last_checked_at") or 0),
                                1 if item.get("is_tracked", True) else 0,
                                str(item.get("source") or "backup"),
                                float(item.get("created_at") or datetime.now(timezone.utc).timestamp()),
                            ),
                        )
                        restored_tracker += 1
            if restored_tracker > 0:
                stats.append(f"{restored_tracker} Tracker Items")
    except Exception as exc:
        api.app_log(f"Backup restore failed; rolling back to pre-restore state: {exc}", "ERROR")
        _rollback_restore_state(api, snapshot)
        return _backup_error_response(
            "Backup restore failed and was rolled back to the previous state.",
            500,
            want_json=want_json,
        )

    summary_msg = (
        f"Backup restored successfully: {', '.join(stats)}."
        if stats
        else "Backup restored (no matching data sections found)."
    )

    if want_json:
        return jsonify({
            "ok": True,
            "message": summary_msg,
            "sections_restored": stats,
        })

    return redirect(f"/settings?backup_imported=1&backup_msg={quote_plus(summary_msg)}")
