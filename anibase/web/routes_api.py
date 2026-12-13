# anibase/web/routes_api.py
"""API and streaming routes facade & URL registration for AniBase.

Domain handlers live in `anibase.web.api.*` and resolve shared/mockable
dependencies from this facade module so imports and test patches remain
100% backwards-compatible.
"""

import os
import sys
import re
import json
import sqlite3
import time
import secrets
import base64
import shutil
import hashlib
import mimetypes
import subprocess
import threading
import socket
import select
import email.utils
from io import BytesIO
from datetime import datetime, timezone
from urllib.parse import urlparse, quote_plus, urljoin

import requests
from flask import (
    request,
    jsonify,
    redirect,
    url_for,
    abort,
    send_file,
    Response,
)

import anibase.constants as constants
from anibase.constants import (
    APP_VERSION,
    CACHE_DIR,
    SETTINGS_BACKUP_SCHEMA_VERSION,
    DEFAULT_PLAYER_SHORTCUTS,
    THEME_PRESETS,
    AUTO_IMPORT_STATE_LOCK,
    LIBRARY_SYNC_LOCK,
    ANILIST_METADATA_PROVIDER,
    TENRAI_METADATA_PROVIDER,
    METADATA_CACHE,
    POSTER_CACHE,
    BANNER_CACHE,
    VIDEO_EXTENSIONS,
    IMAGE_PROXY_CACHE,
    THUMBNAIL_CACHE,
    DEFAULT_MAL_CLIENT_ID,
    MAL_OAUTH_SESSIONS,
    MAL_OAUTH_AUTH_URL,
    MAL_OAUTH_TOKEN_URL,
    MAX_SCREENSHOT_DATA_URL_BYTES,
    RPC_STATE_LOCK,
)
from anibase.logging import app_log
from anibase.utils import (
    atomic_write_json_file,
    normalize_library_paths,
    normalize_shortcuts,
    normalize_screenshot_filename_prefix,
    normalize_int_setting,
    normalize_library_path,
    normalize_episode_path_key,
    clean_movie_title,
    safe_cache_name,
    safe_join_media_path,
    popen_hidden_subprocess,
    validate_external_provider_url,
    safe_provider_get,
    get_samehadaku_allowed_hosts,
    get_lendrive_allowed_hosts,
)
from anibase.settings import (
    load_settings,
    get_default_settings,
    save_settings,
    get_effective_mal_client_id,
)
from anibase.db import (
    db_connection,
    count_library_rows,
    sync_anime_fts,
    delete_anime_fts,
    get_episode_notifications,
    mark_notification_read,
    get_unread_notification_count,
)
from anibase.watch import (
    mark_episode_watched,
    mark_episode_unwatched,
    update_episode_watch_status,
    remove_watch_history_entry,
    load_history_data,
    save_watch_history,
    load_watch_status,
    save_watch_status,
    db_sync_all_watch_history,
    db_sync_all_watch_status,
    db_remove_episode_watch_status,
    update_watch_history,
    get_watch_history_key,
    get_watch_history_display_name,
    get_episode_watch_status,
)
from anibase.ffmpeg import (
    get_media_dependency_diagnostics,
    media_generation_error_response,
)
from anibase.player import diagnose_vlc_path
from anibase.media import (
    get_episode_number,
    normalize_episode_number,
    get_episode_default_display_name,
    format_timestamp,
    get_video_duration_seconds,
)
from anibase.thumbnails import (
    seek_preview_identity,
    read_seek_preview,
    request_seek_preview,
    get_thumbnail_result,
    get_hero_frame_result,
)
from anibase.subtitles import (
    get_subtitle_vtt_path,
    get_ass_subtitle_assets,
    subtitle_cache_is_current,
    generate_subtitle_vtt_result,
    get_available_subtitle_tracks,
)
from anibase.metadata import (
    get_cached_airing_schedule,
    build_schedule_items,
    get_schedule_alert_payload,
    normalize_provider_id,
    normalize_anime_metadata_identity,
    save_metadata_mapping,
    invalidate_anilist_cache,
    remove_anilist_mapping,
    get_metadata_mapping,
    get_season_metadata_name,
    resolve_episode_metadata,
    save_episode_display_override,
    remove_episode_display_overrides,
    get_anilist_poster,
    sanitize_external_url,
    get_cached_anilist_info,
    get_cached_metadata_only,
    get_episode_display_override,
)
from anibase.integrations.anilist import (
    search_anilist_anime,
    get_anilist_info,
)
from anibase.integrations.tenrai import (
    search_tenrai_anime,
    get_tenrai_anime_info,
)
from anibase.integrations.aniskip import get_aniskip_times
from anibase.integrations.samehadaku import (
    search_samehadaku,
    get_samehadaku_anime_details,
    get_samehadaku_download_links,
    get_samehadaku_latest_episodes,
)
from anibase.integrations.lendrive import (
    search_lendrive,
    get_lendrive_latest_episodes,
    get_lendrive_anime_details,
    get_lendrive_download_links,
)
from anibase.download_manager import (
    start_download,
    cancel_download,
    pause_download,
    resume_download,
    retry_download,
    get_download_task,
    get_all_download_tasks,
    clear_completed_download_tasks,
    get_queue_overview,
    get_max_concurrent_downloads,
    set_max_concurrent_downloads,
    get_anime_local_episodes,
    start_batch_download,
    get_batch_task,
    get_all_batch_tasks,
    cancel_batch_download,
)
from anibase.integrations.mal import (
    cleanup_mal_oauth_sessions,
    fetch_mal_user_profile,
    save_mal_auth,
    clear_mal_auth,
    load_mal_auth,
    is_mal_authenticated,
    clear_mal_profile_cache,
    get_mal_user_full_profile,
    update_mal_user_anime_status,
    trigger_mal_scrobble_if_enabled,
    get_pending_scrobbles,
    flush_pending_scrobbles,
    get_user_anime_review,
    save_user_anime_review,
    get_valid_mal_token,
    get_mal_token_info,
    get_recent_mal_scrobbles,
)
from anibase.integrations.discord import (
    start_external_discord_presence,
    clear_discord_rpc_when_process_exits,
    accept_discord_presence_event,
    dispatch_discord_rpc_task,
    dispatch_discord_rpc_clear,
)
from anibase.scanner import (
    get_setup_sync_state,
    update_setup_sync_state,
    sync_all_library,
    run_setup_metadata_job,
    find_anime_path,
    find_media_path,
    cleanup_orphan_cache,
    cleanup_anime_cache,
    cleanup_all_subtitles_cache,
    cleanup_all_thumbnails_cache,
    cleanup_thumbnails_for_video_paths,
    optimize_database,
    get_cache_size_breakdown,
    make_cache_cleanup_summary,
)
from anibase.watcher import (
    build_auto_import_mappings_from_pairs,
    reconfigure_library_observer,
    start_auto_import_worker,
    auto_import_scan_once,
    is_valid_auto_import_resolve_source,
    normalize_title_for_match,
    move_auto_import_file,
    record_auto_import_unmatched,
    clear_auto_import_unmatched,
)
from anibase.web.helpers import (
    host_only,
    require_action_token,
    validate_action_token,
    json_error,
    get_json_body,
    apply_settings,
    is_local_request,
    get_watch_status_payload,
    pick_native_path,
    pick_windows_path,
    get_character_image_cache_path,
    get_spotlight_results,
)
from anibase.web.api.backup_routes import (
    export_settings_backup,
    inspect_settings_backup,
    import_settings_backup,
)
from anibase.web.api.path_routes import (
    pick_settings_folder,
    pick_settings_file,
    inspect_folder_path,
    analyze_path_hierarchy,
    api_settings_validate_paths,
    api_settings_validate_path,
)
from anibase.web.api.settings_routes import (
    setup_sync,
    refresh_media_diagnostics_settings,
    update_settings,
    scan_auto_import_settings,
    resolve_auto_import_settings,
    dismiss_auto_import_unmatched,
    dismiss_all_auto_import_unmatched,
    cleanup_cache_settings,
    api_get_cache_size,
    api_settings_detect_players,
    api_settings_lan_info,
    api_settings_lan_qr,
    api_settings_test_discord,
    api_settings_test_lendrive,
    schedule_alerts,
)
from anibase.web.api.library_routes import (
    api_anilist_search,
    api_spotlight_search,
    api_update_anime_metadata_match,
    api_update_episode_display_name,
    refresh_library,
    poster,
    banner,
    character_img,
    image_proxy,
    api_delete_anime,
)
from anibase.web.api.media_routes import (
    STREAM_CHUNK_SIZE,
    _parse_stream_byte_range,
    _generate_video_chunks,
    seek_preview,
    thumbnail,
    hero_frame,
    stream_video,
    get_subtitle,
    get_media_subtitles,
    get_episode_skip_times,
    play_episode,
    save_screenshot,
)
from anibase.web.api.tracking_routes import (
    mal_oauth_login,
    mal_oauth_callback,
    mal_disconnect,
    mal_status,
    mal_test_connection,
    mal_recent_scrobbles,
    mal_resync_pending,
    mal_refresh_profile,
    mal_update_progress,
    api_mal_rate_review,
    update_progress,
    discord_presence_event,
    api_mark_episode_watched,
    api_mark_episode_unwatched,
    api_update_watch_status_progress,
    api_remove_watch_history_entry,
    clear_rpc_route,
)
from anibase.web.api.downloads_routes import (
    api_samehadaku_latest,
    api_samehadaku_search,
    api_samehadaku_episodes,
    api_samehadaku_downloads,
    api_samehadaku_start_download,
    api_samehadaku_start_batch_download,
    api_samehadaku_batch_status,
    api_samehadaku_cancel_batch,
    api_samehadaku_download_status,
    api_samehadaku_pause_download,
    api_samehadaku_resume_download,
    api_samehadaku_set_queue_settings,
    api_samehadaku_cancel_download,
    api_samehadaku_clear_downloads,
    api_lendrive_latest,
    api_lendrive_set_cookie,
    api_lendrive_search,
    api_lendrive_episodes,
    api_lendrive_downloads,
    api_lendrive_start_download,
)
from anibase.web.api.desktop_tracker_routes import (
    api_desktop_activate,
    api_desktop_reset_window,
    api_desktop_shutdown,
    api_desktop_status,
    api_desktop_check_update,
    api_desktop_install_update,
    api_desktop_update_status,
    api_ongoing_tracker_list,
    api_ongoing_tracker_check,
    api_ongoing_tracker_toggle,
    api_ongoing_tracker_delete,
    api_ongoing_tracker_notifications,
    api_ongoing_tracker_mark_read,
    api_ongoing_tracker_quick_download,
)


def register_api_routes(app):
    """Register all API, streaming, and RPC endpoints on the Flask application."""
    app.add_url_rule("/setup/sync", endpoint="setup_sync", view_func=setup_sync, methods=["GET", "POST"])
    app.add_url_rule("/settings/backup/export", endpoint="export_settings_backup", view_func=export_settings_backup, methods=["GET", "POST"])
    app.add_url_rule("/api/settings/backup/inspect", endpoint="inspect_settings_backup", view_func=inspect_settings_backup, methods=["POST"])
    app.add_url_rule("/settings/backup/import", endpoint="import_settings_backup", view_func=import_settings_backup, methods=["POST"])
    app.add_url_rule("/settings/media-diagnostics/check", endpoint="refresh_media_diagnostics_settings", view_func=refresh_media_diagnostics_settings, methods=["POST"])
    app.add_url_rule("/settings", endpoint="update_settings", view_func=update_settings, methods=["POST"])
    app.add_url_rule("/settings/auto-import/scan", endpoint="scan_auto_import_settings", view_func=scan_auto_import_settings, methods=["POST"])
    app.add_url_rule("/settings/auto-import/resolve", endpoint="resolve_auto_import_settings", view_func=resolve_auto_import_settings, methods=["POST"])
    app.add_url_rule("/settings/auto-import/dismiss", endpoint="dismiss_auto_import_unmatched", view_func=dismiss_auto_import_unmatched, methods=["POST"])
    app.add_url_rule("/settings/auto-import/dismiss-all", endpoint="dismiss_all_auto_import_unmatched", view_func=dismiss_all_auto_import_unmatched, methods=["POST"])
    app.add_url_rule("/settings/cleanup-cache", endpoint="cleanup_cache_settings", view_func=cleanup_cache_settings, methods=["POST"])
    app.add_url_rule("/api/settings/cache-size", endpoint="api_get_cache_size", view_func=api_get_cache_size, methods=["GET"])
    app.add_url_rule("/settings/pick-folder", endpoint="pick_settings_folder", view_func=pick_settings_folder, methods=["POST"])
    app.add_url_rule("/settings/pick-file", endpoint="pick_settings_file", view_func=pick_settings_file, methods=["POST"])
    app.add_url_rule("/api/settings/validate-paths", endpoint="api_settings_validate_paths", view_func=api_settings_validate_paths, methods=["GET", "POST"])
    app.add_url_rule("/api/settings/validate-path", endpoint="api_settings_validate_path", view_func=api_settings_validate_path, methods=["GET", "POST"])
    app.add_url_rule("/api/settings/detect-players", endpoint="api_settings_detect_players", view_func=api_settings_detect_players, methods=["GET", "POST"])
    app.add_url_rule("/api/settings/lan-info", endpoint="api_settings_lan_info", view_func=api_settings_lan_info, methods=["GET"])
    app.add_url_rule("/api/settings/lan-qr", endpoint="api_settings_lan_qr", view_func=api_settings_lan_qr, methods=["GET"])
    app.add_url_rule("/api/settings/test-discord", endpoint="api_settings_test_discord", view_func=api_settings_test_discord, methods=["POST"])
    app.add_url_rule("/api/settings/test-lendrive", endpoint="api_settings_test_lendrive", view_func=api_settings_test_lendrive, methods=["POST"])
    app.add_url_rule("/api/schedule-alerts", endpoint="schedule_alerts", view_func=schedule_alerts)
    app.add_url_rule("/api/search/spotlight", endpoint="api_spotlight_search", view_func=api_spotlight_search)
    app.add_url_rule("/api/anilist/search", endpoint="api_anilist_search", view_func=api_anilist_search)
    app.add_url_rule("/api/samehadaku/latest", endpoint="api_samehadaku_latest", view_func=api_samehadaku_latest)
    app.add_url_rule("/api/samehadaku/search", endpoint="api_samehadaku_search", view_func=api_samehadaku_search)
    app.add_url_rule("/api/samehadaku/episodes", endpoint="api_samehadaku_episodes", view_func=api_samehadaku_episodes)
    app.add_url_rule("/api/samehadaku/downloads", endpoint="api_samehadaku_downloads", view_func=api_samehadaku_downloads)
    app.add_url_rule("/api/samehadaku/download", endpoint="api_samehadaku_start_download", view_func=api_samehadaku_start_download, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/batch", endpoint="api_samehadaku_start_batch_download", view_func=api_samehadaku_start_batch_download, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/batch/status", endpoint="api_samehadaku_batch_status", view_func=api_samehadaku_batch_status)
    app.add_url_rule("/api/samehadaku/download/batch/cancel", endpoint="api_samehadaku_cancel_batch", view_func=api_samehadaku_cancel_batch, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/status", endpoint="api_samehadaku_download_status", view_func=api_samehadaku_download_status)
    app.add_url_rule("/api/samehadaku/download/pause", endpoint="api_samehadaku_pause_download", view_func=api_samehadaku_pause_download, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/resume", endpoint="api_samehadaku_resume_download", view_func=api_samehadaku_resume_download, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/cancel", endpoint="api_samehadaku_cancel_download", view_func=api_samehadaku_cancel_download, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/clear", endpoint="api_samehadaku_clear_downloads", view_func=api_samehadaku_clear_downloads, methods=["POST"])
    app.add_url_rule("/api/samehadaku/download/queue/settings", endpoint="api_samehadaku_set_queue_settings", view_func=api_samehadaku_set_queue_settings, methods=["POST"])
    app.add_url_rule("/api/lendrive/latest", endpoint="api_lendrive_latest", view_func=api_lendrive_latest)
    app.add_url_rule("/api/lendrive/cookie", endpoint="api_lendrive_set_cookie", view_func=api_lendrive_set_cookie, methods=["POST"])
    app.add_url_rule("/api/lendrive/search", endpoint="api_lendrive_search", view_func=api_lendrive_search)
    app.add_url_rule("/api/lendrive/episodes", endpoint="api_lendrive_episodes", view_func=api_lendrive_episodes)
    app.add_url_rule("/api/lendrive/downloads", endpoint="api_lendrive_downloads", view_func=api_lendrive_downloads)
    app.add_url_rule("/api/lendrive/download", endpoint="api_lendrive_start_download", view_func=api_lendrive_start_download, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/batch", endpoint="api_lendrive_start_batch_download", view_func=api_samehadaku_start_batch_download, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/batch/status", endpoint="api_lendrive_batch_status", view_func=api_samehadaku_batch_status)
    app.add_url_rule("/api/lendrive/download/batch/cancel", endpoint="api_lendrive_cancel_batch", view_func=api_samehadaku_cancel_batch, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/status", endpoint="api_lendrive_download_status", view_func=api_samehadaku_download_status)
    app.add_url_rule("/api/lendrive/download/pause", endpoint="api_lendrive_pause_download", view_func=api_samehadaku_pause_download, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/resume", endpoint="api_lendrive_resume_download", view_func=api_samehadaku_resume_download, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/cancel", endpoint="api_lendrive_cancel_download", view_func=api_samehadaku_cancel_download, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/clear", endpoint="api_lendrive_clear_downloads", view_func=api_samehadaku_clear_downloads, methods=["POST"])
    app.add_url_rule("/api/lendrive/download/queue/settings", endpoint="api_lendrive_set_queue_settings", view_func=api_samehadaku_set_queue_settings, methods=["POST"])
    app.add_url_rule("/api/ongoing-tracker/list", endpoint="api_ongoing_tracker_list", view_func=api_ongoing_tracker_list)
    app.add_url_rule("/api/ongoing-tracker/check", endpoint="api_ongoing_tracker_check", view_func=api_ongoing_tracker_check, methods=["POST"])
    app.add_url_rule("/api/ongoing-tracker/toggle", endpoint="api_ongoing_tracker_toggle", view_func=api_ongoing_tracker_toggle, methods=["POST"])
    app.add_url_rule("/api/ongoing-tracker/delete", endpoint="api_ongoing_tracker_delete", view_func=api_ongoing_tracker_delete, methods=["POST"])
    app.add_url_rule("/api/ongoing-tracker/notifications", endpoint="api_ongoing_tracker_notifications", view_func=api_ongoing_tracker_notifications)
    app.add_url_rule("/api/ongoing-tracker/notifications/read", endpoint="api_ongoing_tracker_mark_read", view_func=api_ongoing_tracker_mark_read, methods=["POST"])
    app.add_url_rule("/api/ongoing-tracker/quick-download", endpoint="api_ongoing_tracker_quick_download", view_func=api_ongoing_tracker_quick_download, methods=["POST"])
    app.add_url_rule("/api/anime/metadata-match", endpoint="api_update_anime_metadata_match", view_func=api_update_anime_metadata_match, methods=["POST"])
    app.add_url_rule("/api/episode/display-name", endpoint="api_update_episode_display_name", view_func=api_update_episode_display_name, methods=["POST"])
    app.add_url_rule("/api/library/refresh", endpoint="refresh_library", view_func=refresh_library, methods=["POST"])
    app.add_url_rule("/poster/<path:anime_name>", endpoint="poster", view_func=poster)
    app.add_url_rule("/banner/<anime_name>", endpoint="banner", view_func=banner)
    app.add_url_rule("/seek-preview/<anime_name>/<path:episode>", endpoint="seek_preview", view_func=seek_preview)
    app.add_url_rule("/thumbnail/<anime_name>/<path:episode>", endpoint="thumbnail", view_func=thumbnail)
    app.add_url_rule("/hero-frame/<anime_name>/<path:episode>", endpoint="hero_frame", view_func=hero_frame)
    app.add_url_rule("/stream/<anime_name>/<path:episode>", endpoint="stream_video", view_func=stream_video)
    app.add_url_rule("/character_img/<anime_name>/<filename>", endpoint="character_img", view_func=character_img)
    app.add_url_rule("/image-proxy", endpoint="image_proxy", view_func=image_proxy)
    app.add_url_rule("/subtitle/<anime_name>/<path:episode>", endpoint="get_subtitle", view_func=get_subtitle)
    app.add_url_rule("/api/media/<anime_name>/<path:episode>/subtitles", endpoint="get_available_subtitles", view_func=get_media_subtitles)
    app.add_url_rule("/api/media/<anime_name>/<path:episode>/skip-times", endpoint="get_episode_skip_times", view_func=get_episode_skip_times)
    app.add_url_rule("/api/mal/login", endpoint="mal_oauth_login", view_func=mal_oauth_login, methods=["GET", "POST"])
    app.add_url_rule("/api/mal/callback", endpoint="mal_oauth_callback", view_func=mal_oauth_callback)
    app.add_url_rule("/api/mal/disconnect", endpoint="mal_disconnect", view_func=mal_disconnect, methods=["POST"])
    app.add_url_rule("/api/mal/status", endpoint="mal_status", view_func=mal_status)
    app.add_url_rule("/api/mal/refresh-profile", endpoint="mal_refresh_profile", view_func=mal_refresh_profile, methods=["POST"])
    app.add_url_rule("/api/mal/update-progress", endpoint="mal_update_progress", view_func=mal_update_progress, methods=["POST"])
    app.add_url_rule("/api/mal/rate-review", endpoint="api_mal_rate_review", view_func=api_mal_rate_review, methods=["POST"])
    app.add_url_rule("/api/mal/resync-pending", endpoint="mal_resync_pending", view_func=mal_resync_pending, methods=["POST"])
    app.add_url_rule("/api/mal/test-connection", endpoint="mal_test_connection", view_func=mal_test_connection, methods=["POST"])
    app.add_url_rule("/api/mal/recent-scrobbles", endpoint="mal_recent_scrobbles", view_func=mal_recent_scrobbles, methods=["GET"])
    app.add_url_rule("/play/<anime_name>/<path:episode>", endpoint="play_episode", view_func=play_episode, methods=["POST"])
    app.add_url_rule("/screenshot", endpoint="save_screenshot", view_func=save_screenshot, methods=["POST"])
    app.add_url_rule("/update_progress", endpoint="update_progress", view_func=update_progress, methods=["POST"])
    app.add_url_rule("/api/discord/presence", endpoint="discord_presence_event", view_func=discord_presence_event, methods=["POST"])
    app.add_url_rule("/api/watch-status/mark-watched", endpoint="api_mark_episode_watched", view_func=api_mark_episode_watched, methods=["POST"])
    app.add_url_rule("/api/watch-status/mark-unwatched", endpoint="api_mark_episode_unwatched", view_func=api_mark_episode_unwatched, methods=["POST"])
    app.add_url_rule("/api/watch-status/progress", endpoint="api_update_watch_status_progress", view_func=api_update_watch_status_progress, methods=["POST"])
    app.add_url_rule("/api/watch-history/remove", endpoint="api_remove_watch_history_entry", view_func=api_remove_watch_history_entry, methods=["POST"])
    app.add_url_rule("/api/anime/delete", endpoint="api_delete_anime", view_func=api_delete_anime, methods=["POST"])
    app.add_url_rule("/api/desktop/activate", endpoint="api_desktop_activate", view_func=api_desktop_activate, methods=["POST"])
    app.add_url_rule("/api/desktop/reset-window", endpoint="api_desktop_reset_window", view_func=api_desktop_reset_window, methods=["POST"])
    app.add_url_rule("/api/desktop/shutdown", endpoint="api_desktop_shutdown", view_func=api_desktop_shutdown, methods=["POST"])
    app.add_url_rule("/api/desktop/status", endpoint="api_desktop_status", view_func=api_desktop_status, methods=["GET"])
    app.add_url_rule("/api/desktop/check-update", endpoint="api_desktop_check_update", view_func=api_desktop_check_update, methods=["GET", "POST"])
    app.add_url_rule("/api/desktop/update/install", endpoint="api_desktop_install_update", view_func=api_desktop_install_update, methods=["POST"])
    app.add_url_rule("/api/desktop/update/status", endpoint="api_desktop_update_status", view_func=api_desktop_update_status, methods=["GET"])
    app.add_url_rule("/clear_rpc", endpoint="clear_rpc_route", view_func=clear_rpc_route, methods=["POST"])
