# anibase/web/api/settings_routes.py
"""Setup sync, settings management, auto-import, cache cleanup, LAN, diagnostics, and alerts."""

import os
import threading
from datetime import datetime
from urllib.parse import quote_plus, urljoin, urlparse

import requests
from flask import Response, jsonify, redirect, request

from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import (
    host_only,
    json_error,
    require_action_token,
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

    raw_lendrive_url = request.form.get("lendrive_base_url", "").strip()
    if raw_lendrive_url and api.validate_external_provider_url(raw_lendrive_url)[0]:
        resolved_lendrive_url = raw_lendrive_url.rstrip("/")
    else:
        resolved_lendrive_url = existing_settings.get("lendrive_base_url", "https://lendrive.web.id")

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
        "desktop_window": existing_settings.get("desktop_window", {}),
        "ongoing_tracker_enabled": (
            "ongoing_tracker_enabled" in request.form
            if "downloader_settings_present" in request.form
            else existing_settings.get("ongoing_tracker_enabled", True)
        ),
        "ongoing_tracker_interval_minutes": api.normalize_int_setting(
            request.form.get("ongoing_tracker_interval_minutes"),
            existing_settings.get("ongoing_tracker_interval_minutes", 30),
            5,
            1440,
        ),
        "ongoing_tracker_notify_toast": (
            "ongoing_tracker_notify_toast" in request.form
            if "downloader_settings_present" in request.form
            else existing_settings.get("ongoing_tracker_notify_toast", True)
        ),
        "download_max_concurrent": api.normalize_int_setting(
            request.form.get("download_max_concurrent"),
            existing_settings.get("download_max_concurrent", 2),
            1,
            10,
        ),
        "lendrive_base_url": resolved_lendrive_url,
        "lendrive_cookie": (
            request.form.get("lendrive_cookie", "").strip()
            if "lendrive_cookie" in request.form
            else existing_settings.get("lendrive_cookie", "")
        ),
    })

    if settings["theme_preset"] not in api.THEME_PRESETS:
        settings["theme_preset"] = "dark-blue"

    api.save_settings(settings)
    api.apply_settings(settings)
    try:
        from anibase.download_manager import set_max_concurrent_downloads
        set_max_concurrent_downloads(settings.get("download_max_concurrent", 2), save=False)
    except Exception:
        pass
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
    payload = request.get_json(silent=True) or {}
    target = (request.form.get("target") or payload.get("target") or "orphan").strip().lower()

    if target == "subtitles":
        summary = api.cleanup_all_subtitles_cache()
        message = f"Subtitles cache cleaned. Removed {summary['removed_files']} files and {summary['removed_dirs']} folders."
    elif target == "thumbnails":
        summary = api.cleanup_all_thumbnails_cache()
        message = f"Thumbnails cache cleaned. Removed {summary['removed_files']} files and {summary['removed_dirs']} folders."
    elif target in ("vacuum", "database"):
        opt_res = api.optimize_database()
        if opt_res.get("ok"):
            message = "Database SQLite berhasil dioptimalkan dan dikompresi (VACUUM & ANALYZE selesai)."
        else:
            message = f"Optimasi database gagal: {opt_res.get('error')}"
        summary = api.make_cache_cleanup_summary()
    else:
        target = "orphan"
        summary = api.cleanup_orphan_cache()
        message = (
            f"Orphan cache cleaned. Removed {summary['removed_files']} files, "
            f"{summary['removed_dirs']} folders, and {summary['removed_watch_entries']} watch entries. "
            f"Skipped {summary['skipped']} items."
        )

    want_json = (
        request.is_json
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in request.headers.get("Accept", "")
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
    data = request.get_json(silent=True) or {}
    client_id = str(data.get("client_id") or "").strip()
    if not client_id:
        settings = api.load_settings()
        client_id = str(settings.get("discord_client_id") or "").strip()

    if not client_id:
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "missing_id",
            "message": "Discord Client ID belum diisi. Masukkan Client ID terlebih dahulu.",
        })

    if not client_id.isdigit():
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "invalid_id",
            "message": "Format Discord Client ID tidak valid (harus berupa deretan angka).",
        })

    if api.constants.Presence is None:
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "missing_dependency",
            "message": "Library pypresence tidak tersedia.",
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
            "message": "Koneksi berhasil! Discord Desktop terdeteksi aktif dan Client ID valid.",
        })
    except Exception as e:
        err_name = type(e).__name__
        err_str = str(e)
        if err_name in {"DiscordNotFound", "InvalidPipe", "FileNotFoundError"} or "pipe" in err_str.lower():
            return jsonify({
                "ok": True,
                "connected": False,
                "status": "discord_not_running",
                "message": "Discord Desktop tidak terdeteksi berjalan di komputer ini. Silakan buka aplikasi Discord.",
            })
        if err_name == "InvalidID" or "4000" in err_str:
            return jsonify({
                "ok": False,
                "connected": False,
                "status": "invalid_id",
                "message": "Client ID tidak valid atau tidak terdaftar di Discord Developer Portal.",
            })
        return jsonify({
            "ok": False,
            "connected": False,
            "status": "error",
            "message": f"Koneksi gagal: {err_str}",
        })
    finally:
        if test_client is not None:
            try:
                test_client.close()
            except Exception:
                pass


@host_only
@require_action_token
def api_settings_test_lendrive():
    """Menguji koneksi ke server Lendrive dan memvalidasi cookie anti-bot / WAF."""
    api = _api()
    from anibase.integrations.lendrive import DEFAULT_USER_AGENT, is_lendrive_challenge_page

    data = request.get_json(silent=True) or {}
    settings = api.load_settings()
    raw_base_url = str(
        data.get("base_url") or settings.get("lendrive_base_url") or "https://lendrive.web.id"
    ).strip().rstrip("/")
    is_valid, base_url, err_msg = api.validate_external_provider_url(raw_base_url)
    if not is_valid:
        return jsonify({
            "ok": False,
            "valid": False,
            "challenge": False,
            "error": "invalid_url",
            "message": err_msg or "URL server Lendrive tidak valid atau tidak diizinkan.",
        }), 400

    parsed_target = urlparse(base_url)
    saved_base_url = str(settings.get("lendrive_base_url") or "https://lendrive.web.id").strip().rstrip("/")
    parsed_saved = urlparse(saved_base_url)
    trusted_cookie_origins = {
        (parsed_saved.scheme.lower(), (parsed_saved.hostname or "").lower()),
        ("https", "lendrive.web.id"),
    }
    target_origin = (parsed_target.scheme.lower(), (parsed_target.hostname or "").lower())

    if "cookie" in data:
        cookie = str(data.get("cookie") or "").strip()
    elif target_origin in trusted_cookie_origins:
        cookie = str(settings.get("lendrive_cookie") or "").strip()
    else:
        cookie = ""

    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "id,en-US;q=0.9,en;q=0.8",
        "Referer": base_url,
    }
    if cookie:
        headers["Cookie"] = f"wssplashchk={cookie}" if "=" not in cookie else cookie

    resp = None
    try:
        current_url = base_url
        current_host = (parsed_target.hostname or "").lower()
        current_headers = dict(headers)
        for _ in range(4):
            resp = api.requests.get(
                current_url,
                headers=current_headers,
                timeout=8,
                allow_redirects=False,
            )
            if resp.status_code not in (301, 302, 303, 307, 308):
                break
            location = resp.headers.get("Location") if hasattr(resp.headers, "get") else None
            try:
                resp.close()
            except Exception:
                pass
            if not isinstance(location, str) or not location.strip():
                break
            next_url = urljoin(current_url, location.strip())
            hop_valid, safe_next_url, hop_err = api.validate_external_provider_url(next_url)
            if not hop_valid:
                return jsonify({
                    "ok": False,
                    "valid": False,
                    "challenge": False,
                    "error": "invalid_redirect",
                    "message": hop_err or "Redirect menuju host yang tidak diizinkan.",
                }), 400
            next_host = (urlparse(safe_next_url).hostname or "").lower()
            if next_host != current_host:
                current_headers.pop("Cookie", None)
                current_host = next_host
            current_url = safe_next_url

        is_challenge = is_lendrive_challenge_page(resp.text, resp.status_code)
        if is_challenge:
            return jsonify({
                "ok": True,
                "valid": False,
                "challenge": True,
                "status_code": resp.status_code,
                "message": "Proteksi Cloudflare/WAF terdeteksi aktif. Cookie belum diisi atau sudah kedaluwarsa.",
            })
        if resp.status_code == 200:
            return jsonify({
                "ok": True,
                "valid": True,
                "challenge": False,
                "status_code": 200,
                "message": "Koneksi ke Lendrive berhasil! Akses web terbuka dan tidak terhalang WAF challenge.",
            })
        return jsonify({
            "ok": True,
            "valid": False,
            "challenge": False,
            "status_code": resp.status_code,
            "message": f"Server Lendrive merespon dengan kode HTTP {resp.status_code}.",
        })
    except requests.exceptions.Timeout:
        return jsonify({
            "ok": False,
            "valid": False,
            "challenge": False,
            "message": "Waktu koneksi ke server Lendrive habis (Timeout 8s). Pastikan koneksi internet stabil atau coba URL Mirror lain.",
        })
    except Exception as e:
        return jsonify({
            "ok": False,
            "valid": False,
            "challenge": False,
            "message": f"Gagal menghubungi server Lendrive: {str(e)}",
        })
    finally:
        if resp is not None and hasattr(resp, "close"):
            try:
                resp.close()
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
