# anibase/web/api/settings_routes.py
"""Setup sync, settings management, auto-import, cache cleanup, LAN, diagnostics, and alerts."""

import os
import threading
from datetime import datetime
from urllib.parse import quote_plus, urljoin

import requests
from flask import Response, jsonify, redirect, request

from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import (
    get_json_body,
    host_only,
    json_error,
    require_action_token,
    validate_action_token,
)


@host_only
@require_action_token
def setup_sync():
    api = _api()
    if request.method == "POST":
        state = api.get_setup_sync_state()
        if not state["running"]:
            api.update_setup_sync_state(
                running=True,
                done=False,
                error="",
                stage="scan",
                current=0,
                total=0,
                anime_count=0,
            )
            try:
                sync_result = api.sync_all_library(
                    "Setup local library sync",
                    enrich_metadata=False,
                    progress_callback=lambda stage, current, total: api.update_setup_sync_state(
                        stage=stage,
                        current=current,
                        total=total,
                    ),
                )
                if sync_result.get("reason") == "sync_in_progress":
                    api.update_setup_sync_state(running=False)
                    return jsonify({
                        "ok": False,
                        "error": "sync_in_progress",
                        "message": sync_result.get("message"),
                    }), 409

                with api.db_connection() as conn:
                    anime_count = conn.execute("SELECT COUNT(*) FROM anime_library").fetchone()[0]
                api.reconfigure_library_observer()
                api.update_setup_sync_state(
                    stage="metadata",
                    current=0,
                    total=anime_count,
                    anime_count=anime_count,
                )
                threading.Thread(
                    target=api.run_setup_metadata_job,
                    args=(anime_count,),
                    name="setup-metadata-sync",
                    daemon=True,
                ).start()
            except Exception as e:
                api.app_log(f"Setup sync failed: {e}", "ERROR")
                api.update_setup_sync_state(running=False, done=True, stage="error")
                return json_error(
                    "setup_sync_failed",
                    "Setup sync failed. Check the server log and try again.",
                    500,
                )

    state = api.get_setup_sync_state()
    return jsonify({"ok": not bool(state["error"]), **state})


@host_only
@require_action_token
def refresh_media_diagnostics_settings():
    api = _api()
    api.get_media_dependency_diagnostics(api.load_settings(), force=True)
    return redirect("/settings?diagnostics_refreshed=1")


@host_only
@require_action_token
def update_settings():
    api = _api()
    existing_settings = api.load_settings()
    mapping_sources = request.form.getlist("auto_import_mapping_source")
    mapping_targets = request.form.getlist("auto_import_mapping_target")
    auto_import_mappings = api.build_auto_import_mappings_from_pairs(
        mapping_sources,
        mapping_targets,
    )

    library_paths = api.normalize_library_paths(request.form.getlist("library_paths"))

    submitted_shortcuts = {}
    has_shortcut_fields = False
    for action_id in api.DEFAULT_PLAYER_SHORTCUTS:
        field_name = f"shortcut_{action_id}"
        if field_name in request.form:
            has_shortcut_fields = True
            val = request.form.get(field_name, "").strip()
            if val:
                submitted_shortcuts[action_id] = val
    if has_shortcut_fields:
        effective_shortcuts = api.normalize_shortcuts(submitted_shortcuts)
    else:
        effective_shortcuts = api.normalize_shortcuts(existing_settings.get("shortcuts"))

    settings = dict(existing_settings)
    settings.update({
        "setup_completed": True,
        "library_paths": library_paths,
        "watchlist_path": library_paths[0] if library_paths else "",
        "ongoing_path": library_paths[1] if len(library_paths) > 1 else "",
        "movie_path": request.form.get("movie_path", "").strip(),
        "vlc_path": request.form.get("vlc_path", "").strip(),
        "player_auto_next": (
            "player_auto_next" in request.form
            if "player_auto_next_present" in request.form
            else existing_settings.get("player_auto_next", True)
        ),
        "player_default_audio_lang": request.form.get(
            "player_default_audio_lang",
            existing_settings.get("player_default_audio_lang", "jpn"),
        ).strip().lower(),
        "player_default_sub_lang": request.form.get(
            "player_default_sub_lang",
            existing_settings.get("player_default_sub_lang", "ind"),
        ).strip().lower(),
        "screenshot_folder": request.form.get("screenshot_folder", "").strip(),
        "screenshot_filename_prefix": api.normalize_screenshot_filename_prefix(
            request.form.get("screenshot_filename_prefix"),
            "vlcsnap",
        ),
        "discord_rpc_enabled": "discord_rpc_enabled" in request.form,
        "discord_client_id": request.form.get("discord_client_id", "").strip(),
        "discord_timer_mode": (
            "elapsed"
            if request.form.get("discord_timer_mode", existing_settings.get("discord_timer_mode")) == "elapsed"
            else "remaining"
        ),
        "lan_access_enabled": "lan_access_enabled" in request.form,
        "theme_preset": request.form.get("theme_preset", "dark-blue").strip(),
        "auto_import_enabled": "auto_import_enabled" in request.form,
        "auto_import_downloads_path": request.form.get("auto_import_downloads_path", "").strip(),
        "auto_import_destination_root": request.form.get("auto_import_destination_root", "").strip(),
        "auto_import_interval_seconds": api.normalize_int_setting(
            request.form.get("auto_import_interval_seconds"),
            existing_settings.get("auto_import_interval_seconds", 15),
            5,
            3600,
        ),
        "auto_import_stable_seconds": api.normalize_int_setting(
            request.form.get("auto_import_stable_seconds"),
            existing_settings.get("auto_import_stable_seconds", 60),
            10,
            86400,
        ),
        "auto_import_create_ongoing_folders": "auto_import_create_ongoing_folders" in request.form,
        "auto_import_mappings": auto_import_mappings,
        "auto_import_recent_imports": existing_settings.get("auto_import_recent_imports", []),
        "auto_import_unmatched": existing_settings.get("auto_import_unmatched", []),
        "anilist_mappings": existing_settings.get("anilist_mappings", {}),
        "episode_display_names": existing_settings.get("episode_display_names", {}),
        "action_token": existing_settings.get("action_token", ""),
        "mal_scrobble_enabled": "mal_scrobble_enabled" in request.form,
        "mal_client_id": request.form.get("mal_client_id", "").strip(),
        "mal_scrobble_threshold": api.normalize_int_setting(
            request.form.get("mal_scrobble_threshold"),
            existing_settings.get("mal_scrobble_threshold", 90),
            50,
            100,
        ),
        "mal_rewatch_mode": (
            request.form.get("mal_rewatch_mode", "").strip().lower()
            if request.form.get("mal_rewatch_mode", "").strip().lower() in {"rewatch", "ignore", "revert"}
            else existing_settings.get("mal_rewatch_mode", "ignore")
        ),
        "shortcuts": effective_shortcuts,
        "desktop_minimize_to_tray": (
            "desktop_minimize_to_tray" in request.form
            if "desktop_settings_present" in request.form
            else existing_settings.get("desktop_minimize_to_tray", True)
        ),
        "desktop_start_minimized": (
            "desktop_start_minimized" in request.form
            if "desktop_settings_present" in request.form
            else existing_settings.get("desktop_start_minimized", False)
        ),
        "desktop_run_on_startup": (
            "desktop_run_on_startup" in request.form
            if "desktop_settings_present" in request.form
            else existing_settings.get("desktop_run_on_startup", False)
        ),
        "desktop_app_mode": (
            request.form.get("desktop_app_mode", "").strip().lower()
            if request.form.get("desktop_app_mode", "").strip().lower() in {"auto", "browser", "webview"}
            else existing_settings.get("desktop_app_mode", "auto")
        ),
        "desktop_window": existing_settings.get("desktop_window", {}),
    })

    if settings["theme_preset"] not in api.THEME_PRESETS:
        settings["theme_preset"] = "dark-blue"

    api.save_settings(settings)
    api.apply_settings(settings)
    api.reconfigure_library_observer()
    api.start_auto_import_worker()
    sync_busy = api.LIBRARY_SYNC_LOCK.locked()
    if sync_busy:
        api.app_log("Settings save sync skipped because another library sync is already running.", "WARN")
    else:
        threading.Thread(
            target=api.sync_all_library,
            kwargs={"trigger_label": "Settings save sync"},
            name="settings-sync",
            daemon=True,
        ).start()

    if sync_busy:
        return redirect("/settings?saved=1&sync_busy=1")

    return redirect("/settings?saved=1")


@host_only
@require_action_token
def scan_auto_import_settings():
    api = _api()
    summary = api.auto_import_scan_once(force_enabled=True)
    return redirect(
        "/settings?auto_import_scanned=1"
        f"&processed={summary['processed']}"
        f"&moved={summary['moved']}"
        f"&unmatched={summary['unmatched']}"
        f"&errors={summary['errors']}"
    )


@host_only
@require_action_token
def resolve_auto_import_settings():
    api = _api()
    want_json = (
        request.accept_mimetypes.accept_json
        and not request.accept_mimetypes.accept_html
    ) or request.is_json

    if request.is_json:
        payload = request.get_json(silent=True) or {}
        source_path = str(payload.get("source_path", "")).strip()
        target_anime = str(payload.get("target_anime", "")).strip()
        add_mapping = bool(payload.get("add_mapping"))
    else:
        source_path = request.form.get("source_path", "").strip()
        target_anime = request.form.get("target_anime", "").strip()
        add_mapping = "add_mapping" in request.form

    with api.constants.AUTO_IMPORT_SCAN_LOCK:
        settings = api.load_settings()

        target_path = api.find_anime_path(target_anime)
        if not target_path or not api.is_valid_auto_import_resolve_source(source_path, settings):
            api.app_log(f"Auto import manual resolve rejected unsafe source: {source_path}", "WARN")
            if want_json:
                return json_error(
                    "invalid_auto_import_source",
                    "Auto import source or target is not valid.",
                    422,
                )
            return redirect("/settings?auto_import_scanned=1&processed=0&moved=0&unmatched=0&errors=1")

        source_path = os.path.realpath(os.path.abspath(source_path))
        clean_title = api.normalize_title_for_match(os.path.basename(source_path))

        try:
            api.move_auto_import_file(source_path, target_path, clean_title, 1)
            if add_mapping and clean_title:
                with api.AUTO_IMPORT_STATE_LOCK:
                    settings = api.load_settings()
                    mappings = settings.setdefault("auto_import_mappings", {})
                    mappings[clean_title] = target_anime
                    api.save_settings(settings)
            if want_json:
                return jsonify({
                    "ok": True,
                    "message": f"Successfully moved to {target_anime}",
                    "filename": os.path.basename(source_path),
                    "source_path": source_path,
                    "target_anime": target_anime,
                    "clean_title": clean_title,
                    "mapping_added": bool(add_mapping and clean_title),
                })
            return redirect("/settings?auto_import_resolved=1")
        except OSError as e:
            api.record_auto_import_unmatched(source_path, clean_title, str(e))
            api.app_log(f"Auto import manual resolve failed: {e}", "ERROR")
            if want_json:
                return json_error("move_failed", "Failed to move auto-import file.", 500)
            return redirect("/settings?auto_import_scanned=1&processed=0&moved=0&unmatched=0&errors=1")


@host_only
@require_action_token
def dismiss_auto_import_unmatched():
    """Remove an unmatched entry from the pending list (without moving the file)."""
    api = _api()
    source_path = request.form.get("source_path", "").strip()

    if not source_path:
        if request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html:
            return json_error("missing_source_path", "source_path is required.", 400)
        return redirect("/settings")

    want_json = (
        request.accept_mimetypes.accept_json
        and not request.accept_mimetypes.accept_html
    )

    with api.AUTO_IMPORT_STATE_LOCK:
        settings = api.load_settings()
        unmatched = settings.get("auto_import_unmatched", [])
        source_norm = os.path.normcase(os.path.realpath(os.path.abspath(source_path)))

        new_list = [
            item
            for item in unmatched
            if isinstance(item, dict)
            and os.path.normcase(os.path.realpath(os.path.abspath(item.get("source_path", ""))))
            != source_norm
        ]

        if len(new_list) == len(unmatched):
            if want_json:
                return jsonify({"ok": True, "removed": False})
            return redirect("/settings?auto_import_dismissed=1")

        settings["auto_import_unmatched"] = new_list
        api.save_settings(settings)

    api.app_log(f"Auto import unmatched dismissed: {source_path}", "INFO")

    if want_json:
        return jsonify({"ok": True, "removed": True})
    return redirect("/settings?auto_import_dismissed=1")


@host_only
@require_action_token
def dismiss_all_auto_import_unmatched():
    """Clear all unmatched entries without deleting any source files."""
    api = _api()
    removed_count = api.clear_auto_import_unmatched()
    api.app_log(f"Auto import unmatched list cleared: {removed_count} entries", "INFO")

    if request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html:
        return jsonify({"ok": True, "removed_count": removed_count})
    return redirect("/settings?auto_import_dismissed_all=1")


@host_only
@require_action_token
def cleanup_cache_settings():
    api = _api()
    payload, error = get_json_body() if request.is_json else (request.form, None)
    if error:
        return error
    target = payload.get("target", "orphan")
    if not isinstance(target, str) or len(target) > 32:
        return json_error("invalid_target", "Invalid maintenance target.", 400)
    target = target.strip().lower()

    want_json = (
        request.is_json
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
    )

    if target == "subtitles":
        summary = api.cleanup_all_subtitles_cache()
        message = f"Subtitles cache cleaned. Removed {summary['removed_files']} files and {summary['removed_dirs']} folders."
    elif target == "thumbnails":
        summary = api.cleanup_all_thumbnails_cache()
        message = f"Thumbnails cache cleaned. Removed {summary['removed_files']} files and {summary['removed_dirs']} folders."
    elif target in ("vacuum", "database"):
        opt_res = api.optimize_database()
        if opt_res.get("ok"):
            message = "SQLite database optimized and compacted (VACUUM & ANALYZE complete)."
        else:
            message = opt_res.get("error") or "Database optimization failed."
            if want_json:
                retryable = bool(opt_res.get("retryable"))
                return jsonify(ok=False, error=message, retryable=retryable), 503 if retryable else 500
            return redirect(f"/settings?cache_error={quote_plus(message)}")
        summary = api.make_cache_cleanup_summary()
    else:
        target = "orphan"
        summary = api.cleanup_orphan_cache()
        message = (
            f"Orphan cache cleaned. Removed {summary['removed_files']} files, "
            f"{summary['removed_dirs']} folders, and {summary['removed_watch_entries']} watch entries. "
            f"Skipped {summary['skipped']} items."
        )

    if want_json:
        return jsonify({
            "ok": True,
            "target": target,
            "message": message,
            "summary": summary,
            "sizes": api.get_cache_size_breakdown(),
        })

    return redirect(
        "/settings?cache_cleaned=1"
        f"&target={quote_plus(target)}"
        f"&cache_msg={quote_plus(message)}"
        f"&removed_files={summary['removed_files']}"
        f"&removed_dirs={summary['removed_dirs']}"
        f"&removed_watch_entries={summary['removed_watch_entries']}"
        f"&skipped={summary['skipped']}"
    )


@host_only
def api_get_cache_size():
    """Mengembalikan rincian kapasitas cache AniBase secara realtime."""
    api = _api()
    return jsonify({
        "ok": True,
        "sizes": api.get_cache_size_breakdown(),
    })


@host_only
def api_settings_detect_players():
    """Mendeteksi instalasi media player eksternal (VLC, MPV, MPC-HC, PotPlayer) di sistem."""
    if request.method == "POST" and not validate_action_token():
        return json_error(
            "invalid_action_token",
            "Invalid or missing action token.",
            403,
        )
    from anibase.player import detect_installed_media_players
    detected = detect_installed_media_players()
    return jsonify({
        "ok": True,
        "players": detected,
        "count": len(detected),
    })


@host_only
def api_settings_lan_info():
    """Mengembalikan status dan URL akses LAN aktif beserta representasi SVG QR Code."""
    api = _api()
    from anibase.utils import generate_qr_svg, get_local_lan_ip

    settings = api.load_settings()
    ip = get_local_lan_ip()
    url = f"http://{ip}:5000"
    lan_enabled = bool(settings.get("lan_access_enabled"))
    svg = generate_qr_svg(url)
    return jsonify({
        "ok": True,
        "lan_ip": ip,
        "port": 5000,
        "url": url,
        "lan_enabled": lan_enabled,
        "qr_svg": svg,
    })


@host_only
def api_settings_lan_qr():
    """Mengembalikan SVG QR Code untuk alamat LAN aktif."""
    from anibase.utils import generate_qr_svg, get_local_lan_ip

    ip = get_local_lan_ip()
    url = f"http://{ip}:5000"
    svg = generate_qr_svg(url)
    return Response(svg, mimetype="image/svg+xml")


@host_only
@require_action_token
def api_settings_test_discord():
    """Menguji koneksi ke aplikasi Discord Desktop lokal menggunakan client ID."""
    api = _api()
    data, error = get_json_body()
    if error:
        return error
    client_id = data.get("client_id") or ""
    if not isinstance(client_id, str) or len(client_id) > 32:
        return json_error("invalid_id", "Invalid Discord Client ID.", 400)
    client_id = client_id.strip()
    if not client_id:
        settings = api.load_settings()
        client_id = str(settings.get("discord_client_id") or "").strip()

    if not client_id:
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "missing_id",
            "message": "Discord Client ID is empty. Please enter a Client ID first.",
        })

    if not client_id.isdigit():
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "invalid_id",
            "message": "Invalid Discord Client ID format (must be numeric).",
        })

    if api.constants.Presence is None:
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "missing_dependency",
            "message": "pypresence library is not installed.",
        })

    test_client = None
    try:
        test_client = api.constants.Presence(client_id)
        test_client.connect()
        try:
            test_client.close()
        except Exception:
            pass
        return jsonify({
            "ok": True,
            "connected": True,
            "status": "connected",
            "message": "Connected! Discord Desktop is active and Client ID is valid.",
        })
    except Exception as e:
        err_name = type(e).__name__
        err_str = str(e)
        if err_name in {"DiscordNotFound", "InvalidPipe", "FileNotFoundError"} or "pipe" in err_str.lower():
            return jsonify({
                "ok": True,
                "connected": False,
                "status": "discord_not_running",
                "message": "Discord Desktop was not detected on this computer. Please open Discord.",
            })
        if err_name == "InvalidID" or "4000" in err_str:
            return jsonify({
                "ok": False,
                "connected": False,
                "status": "invalid_id",
                "message": "Invalid or unregistered Client ID in Discord Developer Portal.",
            })
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "error",
            "message": f"Connection failed: {err_str}",
        })
    finally:
        if test_client is not None:
            try:
                test_client.close()
            except Exception:
                pass


def schedule_alerts():
    api = _api()
    local_tz = datetime.now().astimezone().tzinfo
    now_dt = datetime.now(local_tz)
    now_ts = int(now_dt.timestamp())
    timezone_offset_minutes = int(now_dt.utcoffset().total_seconds() // 60)
    airing_list, schedule_error = api.get_cached_airing_schedule()

    if schedule_error:
        return jsonify({
            "ok": False,
            "error": schedule_error,
            "items": [],
            "badge_count": 0,
            "summary": "Schedule unavailable",
            "now_iso": now_dt.isoformat(),
            "timezone_offset_minutes": timezone_offset_minutes,
        }), 502

    today_key = now_dt.strftime("%Y-%m-%d")
    processed = [
        item
        for item in api.build_schedule_items(airing_list, local_tz, now_ts)
        if item["date_key"] == today_key
    ]
    payload = api.get_schedule_alert_payload(
        processed,
        now_ts,
        now_dt.isoformat(),
        timezone_offset_minutes,
    )
    payload["ok"] = True
    return jsonify(payload)
