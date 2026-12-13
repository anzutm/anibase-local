# anibase/web/api/desktop_tracker_routes.py
"""Desktop shell control, auto-updater, and ongoing watchlist tracker endpoints."""

import os
import signal
import threading
import time

from flask import jsonify, request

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
def api_desktop_activate():
    """Focus or restore the AniBase desktop window if running."""
    try:
        from anibase.desktop.shell import restore_desktop_window
        restored = restore_desktop_window()
        return jsonify({"status": "success", "ok": True, "restored": bool(restored)})
    except Exception as error:
        return jsonify({"status": "error", "ok": False, "error": str(error)}), 500


@host_only
@require_action_token
def api_desktop_reset_window():
    """Mereset ukuran dan posisi jendela desktop ke default (1280x800 di tengah layar)."""
    try:
        from anibase.desktop.shell import reset_desktop_window
        result = reset_desktop_window()
        return jsonify(result)
    except Exception as error:
        return jsonify({"status": "error", "ok": False, "error": str(error)}), 500


def _trigger_process_shutdown():
    import sys
    from anibase.utils import request_shutdown
    time.sleep(0.3)
    request_shutdown()
    tray_mod = sys.modules.get("tray_ui")
    if tray_mod is not None and hasattr(tray_mod, "request_tray_shutdown"):
        try:
            tray_mod.request_tray_shutdown()
            return
        except Exception:
            pass
    if os.name != "nt":
        try:
            os.kill(os.getpid(), signal.SIGTERM)
            return
        except Exception:
            pass
    try:
        from anibase.watcher import join_background_workers
        join_background_workers(timeout=3)
    except Exception:
        pass


@host_only
@require_action_token
def api_desktop_shutdown():
    """Trigger graceful shutdown of the desktop application."""
    try:
        from anibase.desktop.shell import close_desktop_window_permanent
        close_desktop_window_permanent()
    except Exception:
        pass
    threading.Thread(
        target=_trigger_process_shutdown,
        daemon=True,
    ).start()
    return jsonify({"status": "success", "ok": True})


@host_only
def api_desktop_status():
    """Mengembalikan status runtime desktop app dan konfigurasi startup lintas platform."""
    api = _api()
    from anibase.desktop.shell import _window_state, desktop_window, is_system_startup_enabled
    from anibase.desktop.updater import get_cached_update_status

    settings = api.load_settings()
    update_info = get_cached_update_status()
    return jsonify({
        "ok": True,
        "is_desktop": desktop_window is not None,
        "run_on_startup": is_system_startup_enabled(),
        "settings_startup": bool(settings.get("desktop_run_on_startup")),
        "minimize_to_tray": bool(settings.get("desktop_minimize_to_tray", True)),
        "start_minimized": bool(settings.get("desktop_start_minimized", False)),
        "window_state": _window_state,
        "app_version": api.APP_VERSION,
        "latest_known_release": update_info["latest_version"],
        "release_name": update_info["release_name"],
        "published_at": update_info["published_at"],
        "update_available": update_info["update_available"],
        "release_url": update_info["release_url"],
        "release_notes": update_info["release_notes"],
        "download_asset_name": update_info.get("download_asset_name", ""),
        "download_asset_size": update_info.get("download_asset_size", 0),
        "can_auto_update": bool(update_info.get("can_auto_update")),
        "auto_update_reason": update_info.get("auto_update_reason", ""),
        "last_checked_at": update_info["last_checked_at"],
        "has_checked": update_info["has_checked"],
        "github_repo": update_info["github_repo"],
    })


@host_only
def api_desktop_check_update():
    """Memeriksa pembaruan rilis AniBase melalui GitHub Releases API."""
    from anibase.desktop.updater import check_github_release

    if request.method == "POST":
        if not validate_action_token():
            return json_error(
                "invalid_action_token",
                "Invalid or missing action token.",
                403,
            )
        force = request.args.get("force", "true").lower() in ("1", "true", "yes")
        return jsonify(check_github_release(force=force, notify=True))

    return jsonify(check_github_release(force=False, notify=False))


@host_only
@require_action_token
def api_desktop_install_update():
    """Memulai unduhan 1-klik, ekstraksi aman, penggantian folder instalasi, dan restart otomatis."""
    from anibase.desktop.updater import start_auto_update

    result = start_auto_update()
    if not result.get("ok"):
        return json_error(
            "auto_update_failed",
            result.get("error") or "Failed to start auto-update.",
            400,
        )
    return jsonify(result)


@host_only
def api_desktop_update_status():
    """Mengembalikan progres pembaruan otomatis 1-klik yang sedang berjalan."""
    from anibase.desktop.updater import get_auto_update_status
    return jsonify({"ok": True, **get_auto_update_status()})


@host_only
def api_ongoing_tracker_list():
    """Mengambil daftar seluruh anime ongoing yang sedang dipantau beserta status episode terbarunya."""
    api = _api()
    from anibase.watchlist_tracker import scan_ongoing_anime

    tracked = scan_ongoing_anime()
    unread_count = api.get_unread_notification_count()
    return jsonify({
        "ok": True,
        "tracked_anime": tracked,
        "total_tracked": len(tracked),
        "unread_notifications_count": unread_count,
    })


@host_only
@require_action_token
def api_ongoing_tracker_check():
    """Memicu pemeriksaan rilis episode terbaru dari Samehadaku secara manual."""
    from anibase.watchlist_tracker import check_ongoing_releases

    body = request.get_json(silent=True) or {}
    deep = bool(body.get("deep") or request.args.get("deep") == "true")
    result = check_ongoing_releases(deep=deep)
    return jsonify({"ok": True, **result})


@host_only
@require_action_token
def api_ongoing_tracker_toggle():
    """Mengaktifkan atau menonaktifkan pemantauan untuk suatu judul anime."""
    api = _api()
    from anibase.db import set_ongoing_watchlist_tracked, upsert_ongoing_watchlist

    body, error_response = get_json_body()
    if error_response:
        return error_response
    anime_name = body.get("anime_name", "").strip()
    if not anime_name:
        return json_error("missing_anime_name", "Nama anime wajib disertakan", 400)
    is_tracked = bool(body.get("is_tracked", True))
    samehadaku_url = body.get("samehadaku_url", "").strip() or None

    with api.constants.WATCHLIST_TRACKER_STATE_LOCK:
        upsert_ongoing_watchlist(
            anime_name=anime_name,
            samehadaku_url=samehadaku_url,
            is_tracked=1 if is_tracked else 0,
            source="manual",
        )
        set_ongoing_watchlist_tracked(anime_name, is_tracked)
    return jsonify({"ok": True, "anime_name": anime_name, "is_tracked": is_tracked})


@host_only
@require_action_token
def api_ongoing_tracker_delete():
    """Menghapus anime dari daftar pantau ongoing tracker."""
    api = _api()
    from anibase.db import delete_ongoing_watchlist, set_ongoing_watchlist_tracked

    body, error_response = get_json_body()
    if error_response:
        return error_response
    anime_name = body.get("anime_name", "").strip()
    if not anime_name:
        return json_error("missing_anime_name", "Nama anime wajib disertakan", 400)

    with api.constants.WATCHLIST_TRACKER_STATE_LOCK:
        set_ongoing_watchlist_tracked(anime_name, False)
        delete_ongoing_watchlist(anime_name)
    return jsonify({"ok": True, "anime_name": anime_name, "deleted": True})


@host_only
def api_ongoing_tracker_notifications():
    """Mengambil riwayat notifikasi episode baru."""
    api = _api()
    unread_only = request.args.get("unread_only", "").lower() in ("true", "1")
    limit = request.args.get("limit", default=30, type=int)
    limit = max(1, min(100, limit))
    notifications = api.get_episode_notifications(unread_only=unread_only, limit=limit)
    unread_count = api.get_unread_notification_count()
    return jsonify({
        "ok": True,
        "notifications": notifications,
        "unread_count": unread_count,
    })


@host_only
@require_action_token
def api_ongoing_tracker_mark_read():
    """Menandai satu atau seluruh notifikasi sebagai sudah dibaca."""
    api = _api()
    body = request.get_json(silent=True) or {}
    mark_all = bool(body.get("all"))
    notif_id = body.get("id")
    affected = api.mark_notification_read(notification_id=notif_id, mark_all=mark_all)
    unread_count = api.get_unread_notification_count()
    return jsonify({"ok": True, "affected": affected, "unread_count": unread_count})


@host_only
@require_action_token
def api_ongoing_tracker_quick_download():
    """1-Klik mengunduh episode baru dari notifikasi."""
    from anibase.watchlist_tracker import quick_download_episode_alert

    body, error_response = get_json_body()
    if error_response:
        return error_response
    anime_name = body.get("anime_name", "").strip()
    episode_url = body.get("episode_url", "").strip()
    quality = body.get("quality", "1080p").strip()
    format_pref = body.get("format", "MKV").strip()
    if not anime_name or not episode_url:
        return json_error(
            "missing_parameters",
            "Parameter anime_name dan episode_url wajib disertakan",
            400,
        )

    result = quick_download_episode_alert(
        anime_name=anime_name,
        episode_url=episode_url,
        preferred_quality=quality,
        preferred_format=format_pref,
    )
    if not result.get("ok"):
        return json_error(
            "download_start_failed",
            result.get("error", "Failed to start download"),
            400,
        )
    return jsonify(result)
