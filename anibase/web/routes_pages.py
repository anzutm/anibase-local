# anibase/web/routes_pages.py
"""HTML view routes for AniBase."""

import os
import re
import sys
import random
import secrets
import shutil
from datetime import datetime, timedelta
from urllib.parse import urlparse, unquote
from collections import Counter

from flask import render_template, redirect, url_for, request, abort, send_file, make_response

import anibase.constants as constants
from anibase.constants import (
    APP_VERSION,
    RESOURCE_DIR,
    TENRAI_METADATA_PROVIDER,
    ANILIST_METADATA_PROVIDER,
    SCHEDULE_LOOKAHEAD_DAYS,
    VIDEO_EXTENSIONS,
    MOVIE_HISTORY_PREFIX,
    DEFAULT_MAL_CLIENT_ID,
    THEME_PRESETS,
    SETTINGS_BACKUP_SCHEMA_VERSION,
)
from anibase.logging import app_log, debug_log
from anibase.utils import (
    safe_join_media_path,
    clean_movie_title,
    normalize_library_paths,
    get_local_lan_ip,
    generate_qr_svg,
)
from anibase.settings import (
    load_settings,
    get_default_settings,
    save_settings,
    is_setup_complete,
    get_effective_mal_client_id,
    get_settings_library_paths,
)
from anibase.watch import (
    load_history_data,
    load_watch_status,
    get_watch_history_key,
    get_watch_history_display_name,
    get_continue_progress_percent,
    get_episode_watch_status,
    get_episode_watch_status_batch,
)
from anibase.media import (
    get_episode_sort_key,
    parse_episode_identity,
    get_episode_cache,
    get_episode_cache_batch,
    probe_movie_tech_info,
)
from anibase.metadata import (
    get_cached_airing_schedule,
    build_schedule_items,
    build_local_anime_match_index,
    get_studio_project_identity,
    get_project_title_options,
    normalize_anime_match_name,
    normalize_season_match_title,
    extract_season_part_signature,
    normalize_provider_id,
    get_cached_metadata_only,
    build_studio_project_item,
    build_local_studio_fallback_projects,
    build_person_bio_content,
    sanitize_external_url,
    get_cached_external_anime_info,
    get_anilist_mapping,
    get_metadata_mapping,
    get_cached_anilist_info,
    get_season_anilist_info,
    get_season_metadata_name,
    get_episode_display_override,
)
from anibase.integrations.anilist import (
    fetch_anilist_studio_projects,
    fetch_anilist_seiyuu_detail,
)
from anibase.ffmpeg import get_media_dependency_diagnostics
from anibase.thumbnails import get_thumbnail_cache_path
from anibase.integrations.tenrai import (
    get_tenrai_studio_projects,
    get_cached_tenrai_seiyuu_detail,
)
from anibase.integrations.mal import (
    get_mal_session,
    load_mal_auth,
    get_mal_user_full_profile,
    get_mal_user_animelist,
    enrich_mal_list_with_local_library,
    format_mal_status_label,
    _list_local_season_folders,
    get_pending_scrobbles,
    get_mal_token_info,
    get_recent_mal_scrobbles,
)
from anibase.scanner import (
    find_anime_path,
    find_media_path,
    get_anime_folder_index,
    clear_media_path_cache,
    get_cache_size_breakdown,
)
from anibase.watcher import (
    reconfigure_library_observer,
    start_auto_import_worker,
    build_auto_import_overview,
)
from anibase.web.helpers import (
    _schedule_metadata_refresh,
    host_only,
    is_local_request,
    validate_action_token,
    json_error,
    apply_settings,
    build_settings_status_cards,
    get_anime,
    get_movies,
    get_title_language,
    internal_url_for,
    get_current_theme,
)


@host_only
def setup_page():
    settings = load_settings()
    if request.method == "GET" and is_setup_complete(settings):
        return redirect(url_for("index"))

    error = ""
    if request.method == "POST":
        if not validate_action_token():
            return json_error(
                "invalid_action_token",
                "Invalid or missing action token.",
                403
            )

        library_paths = normalize_library_paths(request.form.getlist("library_paths"))
        if not library_paths:
            error = "Add at least one anime library folder to continue."
        else:
            theme_preset = request.form.get("theme_preset", "dark-blue").strip()
            if theme_preset not in THEME_PRESETS:
                theme_preset = "dark-blue"

            existing_settings = load_settings()
            setup_settings = get_default_settings()
            setup_settings.update(existing_settings)
            setup_settings.update({
                "setup_completed": True,
                "library_paths": library_paths,
                "watchlist_path": library_paths[0] if library_paths else "",
                "ongoing_path": library_paths[1] if len(library_paths) > 1 else "",
                "lan_access_enabled": False,
                "theme_preset": theme_preset,
                "auto_import_enabled": False,
                "auto_import_downloads_path": "",
                "auto_import_destination_root": "",
                "auto_import_create_ongoing_folders": False,
                "action_token": existing_settings.get("action_token", "")
            })

            save_settings(setup_settings)
            apply_settings(setup_settings)
            reconfigure_library_observer()
            start_auto_import_worker()
            return render_template("setup_loading.html")

    return render_template(
        "setup.html",
        settings=settings,
        error=error
    )


@host_only
def settings_page():
    settings = load_settings()
    media_diagnostics = get_media_dependency_diagnostics(
        settings,
        force=request.args.get("diagnostics_refreshed") == "1"
    )
    anime_folders = get_anime_folder_index()
    auto_import_overview = build_auto_import_overview(settings, anime_folders)
    auto_import_destination_paths = get_settings_library_paths(settings)
    auto_import_mappings = settings.get("auto_import_mappings", {})
    auto_import_mapping_rows = []
    if isinstance(auto_import_mappings, dict):
        auto_import_mapping_rows = [
            {"source": str(source), "target": str(target)}
            for source, target in auto_import_mappings.items()
            if str(source).strip() and str(target).strip()
        ]

    lan_ip = get_local_lan_ip()
    lan_url = f"http://{lan_ip}:5000"
    lan_qr_svg = generate_qr_svg(lan_url)

    try:
        from anibase.desktop.shell import desktop_window, is_system_startup_enabled
        is_desktop_active = desktop_window is not None
        is_startup_registered = is_system_startup_enabled()
    except Exception:
        is_desktop_active = False
        is_startup_registered = False

    try:
        from anibase.desktop.updater import get_cached_update_status
        update_info = get_cached_update_status()
    except Exception:
        from anibase.constants import APP_VERSION
        update_info = {
            "current_version": APP_VERSION,
            "latest_version": APP_VERSION,
            "release_name": f"v{APP_VERSION}",
            "published_at": "",
            "update_available": False,
            "release_url": "https://github.com/anzutm/anibase-local/releases",
            "release_notes": "",
            "last_checked_at": 0,
            "has_checked": False,
            "github_repo": "anzutm/anibase-local",
        }

    cache_sizes = get_cache_size_breakdown()
    theme_preview_posters = [
        {"title": item["name"], "url": url_for("poster", anime_name=item["name"])}
        for item in (anime_folders or [])[:3]
        if item.get("name")
    ]

    return render_template(
        "settings.html",
        settings=settings,
        cache_sizes=cache_sizes,
        is_linux=sys.platform.startswith("linux"),
        theme_preview_posters=theme_preview_posters,
        settings_status_cards=build_settings_status_cards(settings, media_diagnostics),
        media_diagnostics=media_diagnostics,
        anime_folders=anime_folders,
        auto_import_overview=auto_import_overview,
        auto_import_destination_paths=auto_import_destination_paths,
        auto_import_mapping_rows=auto_import_mapping_rows,
        lan_ip=lan_ip,
        lan_url=lan_url,
        lan_qr_svg=lan_qr_svg,
        is_desktop_active=is_desktop_active,
        is_startup_registered=is_startup_registered,
        update_info=update_info,
        saved=request.args.get("saved") == "1",
        auto_import_scanned=request.args.get("auto_import_scanned") == "1",
        auto_import_processed=request.args.get("processed", "0"),
        auto_import_moved=request.args.get("moved", "0"),
        auto_import_unmatched_count=request.args.get("unmatched", "0"),
        auto_import_errors=request.args.get("errors", "0"),
        auto_import_resolved=request.args.get("auto_import_resolved") == "1",
        cache_cleaned=request.args.get("cache_cleaned") == "1",
        cache_removed_files=request.args.get("removed_files", "0"),
        cache_removed_dirs=request.args.get("removed_dirs", "0"),
        cache_removed_watch_entries=request.args.get("removed_watch_entries", "0"),
        cache_skipped=request.args.get("skipped", "0"),
        sync_busy=request.args.get("sync_busy") == "1",
        diagnostics_refreshed=request.args.get("diagnostics_refreshed") == "1",
        mal_auth=load_mal_auth(),
        mal_token_info=get_mal_token_info(),
        mal_recent_scrobbles=get_recent_mal_scrobbles(limit=5),
        mal_connected=request.args.get("mal_connected") == "1",
        mal_disconnected=request.args.get("mal_disconnected") == "1",
        mal_error=request.args.get("mal_error"),
        mal_pending_count=len(get_pending_scrobbles(limit=100)),
        has_mal_client_id=bool(get_effective_mal_client_id(settings)),
        default_mal_client_id=DEFAULT_MAL_CLIENT_ID
    )


_ABOUT_THEME_LABELS = {
    "dark-blue": "Cobalt Blue",
    "dark-orange": "Amber Gold",
    "dark-green": "Emerald Jade",
    "dark-rose": "Crimson Rose",
}


def _select_closing_art(anime_list):
    """Select one random library anime visual for the About closing backdrop.

    Priority:
    1) Random cached episode thumbnail from the local library (rotates on every visit/refresh).
    2) Fallback to a random cached anime banner.
    Never exposes filesystem paths. Returns None on empty library or error.
    """
    if not isinstance(anime_list, list) or not anime_list:
        return None

    try:
        anime_titles = {}
        for item in anime_list:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            if not name or name == "Movies":
                continue
            anime_titles[name] = item.get("display_name") or item.get("title") or name

        if not anime_titles:
            return None

        # Priority 1: random cached episode thumbnail from the library (bounded scan, zero FFmpeg)
        shuffled_names = list(anime_titles.keys())
        random.shuffle(shuffled_names)
        for name in shuffled_names[:24]:
            anime_dir = find_anime_path(name)
            if not anime_dir or not os.path.isdir(anime_dir):
                continue
            cached_eps = []
            try:
                for root, _dirs, files in os.walk(anime_dir):
                    for filename in files:
                        if not filename.lower().endswith(VIDEO_EXTENSIONS):
                            continue
                        ep_path = os.path.join(root, filename)
                        if os.path.exists(get_thumbnail_cache_path(ep_path)):
                            rel_ep = os.path.relpath(ep_path, anime_dir).replace(os.sep, "/")
                            cached_eps.append(rel_ep)
            except OSError:
                cached_eps = []
            if cached_eps:
                chosen_ep = random.choice(cached_eps)
                return {
                    "url": url_for(
                        "hero_frame",
                        anime_name=name,
                        episode=chosen_ep,
                        scene=random.randint(0, 3),
                    ),
                    "title": anime_titles[name],
                    "anime_url": url_for("anime_detail", anime_name=name),
                }

        # Priority 2: fallback to a random cached anime banner
        banner_cache = getattr(constants, "BANNER_CACHE", "")
        if not banner_cache:
            return None

        banner_candidates = {}
        for name, display_title in anime_titles.items():
            safe_name = re.sub(r'[<>:"/\\|?*]', "_", name)
            banner_path = os.path.join(banner_cache, f"{safe_name}.jpg")
            if os.path.exists(banner_path):
                banner_candidates[name] = display_title

        if not banner_candidates:
            return None

        chosen_name = random.choice(list(banner_candidates.keys()))
        return {
            "url": url_for("banner", anime_name=chosen_name),
            "title": banner_candidates[chosen_name],
            "anime_url": url_for("anime_detail", anime_name=chosen_name),
        }
    except Exception as exc:
        app_log(f"About closing art selection failed: {exc}", "WARN")
        return None


def _build_about_context():
    """Build read-only local runtime and library context for /about without network calls."""
    stats_unavailable = False

    try:
        is_local_client = bool(is_local_request())
    except Exception:
        is_local_client = False

    settings = {}
    settings_ok = False
    try:
        loaded = load_settings()
        if isinstance(loaded, dict):
            settings = loaded
            settings_ok = True
        else:
            stats_unavailable = True
    except Exception as exc:
        app_log(f"About context failed to load settings: {exc}", "WARN")
        stats_unavailable = True

    if settings_ok:
        lan_enabled = bool(settings.get("lan_access_enabled", False))
        discord_enabled = bool(settings.get("discord_rpc_enabled", False))
        library_paths_count = (
            len(get_settings_library_paths(settings))
            if is_local_client
            else None
        )
    else:
        lan_enabled = None
        discord_enabled = None
        library_paths_count = None

    try:
        theme_key = get_current_theme()
    except Exception:
        theme_key = "dark-blue"
    active_theme_label = _ABOUT_THEME_LABELS.get(theme_key, "Cobalt Blue")

    anime_count = None
    poster_wall_columns = []
    closing_art = None
    try:
        anime_result = get_anime(return_error=True)
        if isinstance(anime_result, tuple):
            anime_list, library_error = anime_result
        else:
            anime_list, library_error = anime_result, None

        if library_error:
            stats_unavailable = True
        if isinstance(anime_list, list):
            if not (library_error and not anime_list):
                anime_count = len(anime_list)
            poster_items = []
            for item in anime_list:
                name = item.get("name") if isinstance(item, dict) else None
                if not name:
                    continue
                poster_items.append({
                    "title": name,
                    "url": url_for("poster", anime_name=name),
                })
                if len(poster_items) >= 18:
                    break
            if poster_items:
                poster_wall_columns = [poster_items[i::3] for i in range(3)]
            closing_art = _select_closing_art(anime_list)
        else:
            stats_unavailable = True
    except Exception as exc:
        app_log(f"About context failed to load library stats: {exc}", "WARN")
        stats_unavailable = True

    mal_connected = None
    try:
        mal_auth = load_mal_auth()
        mal_connected = bool(isinstance(mal_auth, dict) and mal_auth.get("access_token"))
    except Exception as exc:
        app_log(f"About context failed to load MAL auth state: {exc}", "WARN")
        stats_unavailable = True

    ffmpeg_ready = None
    try:
        diagnostics = get_media_dependency_diagnostics(settings if settings_ok else None)
        if isinstance(diagnostics, dict) and isinstance(diagnostics.get("ffmpeg"), dict):
            ffmpeg_ready = bool(diagnostics["ffmpeg"].get("available"))
        else:
            stats_unavailable = True
    except Exception as exc:
        app_log(f"About context failed to load media diagnostics: {exc}", "WARN")
        stats_unavailable = True

    return {
        "app_version": APP_VERSION,
        "anime_count": anime_count,
        "library_paths_count": library_paths_count,
        "poster_wall_columns": poster_wall_columns,
        "closing_art": closing_art,
        "lan_enabled": lan_enabled,
        "is_local_client": is_local_client,
        "active_theme_label": active_theme_label,
        "mal_connected": mal_connected,
        "ffmpeg_ready": ffmpeg_ready,
        "discord_enabled": discord_enabled,
        "stats_unavailable": stats_unavailable,
    }


def about():
    return render_template("project-overview.html", **_build_about_context())


def schedule():
    local_tz = datetime.now().astimezone().tzinfo
    now_dt = datetime.now(local_tz)
    now_ts = int(now_dt.timestamp())
    timezone_offset_minutes = int(now_dt.utcoffset().total_seconds() // 60)
    timezone_label = now_dt.tzname() or f"UTC{timezone_offset_minutes / 60:+g}"
    schedule_scope = request.args.get("scope", "all").strip().lower()
    if schedule_scope not in {"all", "library"}:
        schedule_scope = "all"

    airing_list, schedule_error = get_cached_airing_schedule()
    all_processed = build_schedule_items(airing_list, local_tz, now_ts)
    library_processed = [
        item for item in all_processed
        if item.get("is_in_library")
    ]
    processed = library_processed if schedule_scope == "library" else all_processed
    schedule_provider = (
        "Tenrai fallback"
        if any(item.get("provider") == TENRAI_METADATA_PROVIDER for item in airing_list)
        else "AniList"
    )

    current_items = [
        item for item in processed
        if item["airing_at"] <= now_ts < item["airing_at"] + 1800
    ]
    upcoming_items = [
        item for item in processed
        if item["airing_at"] > now_ts
    ]
    schedule_focus = None

    if current_items:
        schedule_focus = dict(current_items[0])
        schedule_focus["focus_mode"] = "live"
        schedule_focus["focus_badge"] = "LIVE NOW"
        schedule_focus["focus_status"] = "Airing now"
        schedule_focus["more_count"] = max(0, len(current_items) - 1)
    elif upcoming_items:
        schedule_focus = dict(upcoming_items[0])
        schedule_focus["focus_mode"] = "next"
        schedule_focus["focus_badge"] = "NEXT UP"
        schedule_focus["focus_status"] = "Upcoming"
        schedule_focus["more_count"] = 0

    schedule_start = now_dt.strftime("%A, %d %B %Y")
    schedule_end = (now_dt + timedelta(days=SCHEDULE_LOOKAHEAD_DAYS - 1)).strftime("%A, %d %B %Y")

    return render_template(
        "schedule.html",
        schedule=all_processed,
        schedule_focus=schedule_focus,
        schedule_error=schedule_error,
        now_ts=now_ts,
        now_iso=now_dt.isoformat(),
        timezone_offset_minutes=timezone_offset_minutes,
        timezone_label=timezone_label,
        today=schedule_start,
        schedule_range=f"{schedule_start} - {schedule_end}",
        schedule_lookahead_days=SCHEDULE_LOOKAHEAD_DAYS,
        schedule_scope=schedule_scope,
        schedule_all_count=len(all_processed),
        schedule_library_count=len(library_processed),
        schedule_visible_count=len(processed),
        schedule_provider=schedule_provider
    )


_STUDIO_FORMAT_MAP = {
    "TV": "TV",
    "TV_SHORT": "TV Short",
    "MOVIE": "Movie",
    "SPECIAL": "Special",
    "OVA": "OVA",
    "ONA": "ONA",
    "MUSIC": "Music",
}

_STUDIO_STATUS_MAP = {
    "FINISHED": "Finished",
    "RELEASING": "Releasing",
    "NOT_YET_RELEASED": "Upcoming",
    "CANCELLED": "Cancelled",
    "HIATUS": "Hiatus",
}

_STUDIO_PROXY_HOSTS = {
    "cdn.myanimelist.net",
    "s4.anilist.co",
    "img.anili.st",
}


def _normalize_studio_format(raw_value):
    key = str(raw_value or "").strip().upper()
    if not key:
        return "", ""
    return key, _STUDIO_FORMAT_MAP.get(key, key.replace("_", " ").title())


def _normalize_studio_status(raw_value):
    key = str(raw_value or "").strip().upper()
    if not key:
        return "", ""
    return key, _STUDIO_STATUS_MAP.get(key, key.replace("_", " ").title())


def _normalize_studio_score(raw_value):
    if raw_value is None or raw_value == "":
        return None
    try:
        val = float(raw_value)
    except (TypeError, ValueError):
        return None
    if val <= 0:
        return None
    if val > 10.0:
        val = val / 10.0
    return round(min(10.0, val), 1)


def _build_studio_canvas_poster(raw_url):
    fallback = url_for("static", filename="img/arcana.jpg")
    url = str(raw_url or "").strip()
    if not url:
        return fallback
    if url.startswith("/"):
        return url
    parsed = urlparse(url)
    host = (parsed.hostname or "").casefold()
    if parsed.scheme in {"http", "https"} and host in _STUDIO_PROXY_HOSTS:
        return url_for("image_proxy", url=url)
    return fallback


def _clean_studio_synopsis(raw_desc, max_len=240):
    from anibase.utils import sanitize_anilist_description_text
    return sanitize_anilist_description_text(raw_desc, max_len=max_len)


def studio_page(studio_name):
    return_to = request.args.get("return_to", "").strip()
    parsed_return_to = urlparse(return_to)
    if (
        parsed_return_to.scheme
        or parsed_return_to.netloc
        or not parsed_return_to.path.startswith("/anime/")
    ):
        return_to = url_for("index")

    local_anime = get_anime()
    local_match_index = build_local_anime_match_index(local_anime)
    studio_payload, studio_error = fetch_anilist_studio_projects(studio_name)
    studio_info = None
    studio_projects = []
    fallback_used = bool(
        studio_payload and studio_payload.get("provider") == TENRAI_METADATA_PROVIDER
    )

    if not studio_payload:
        tenrai_payload, tenrai_error = get_tenrai_studio_projects(studio_name)
        if tenrai_payload:
            studio_payload = tenrai_payload
            studio_error = tenrai_error
            fallback_used = True
        elif tenrai_error:
            studio_error = f"{studio_error or 'AniList unavailable.'} {tenrai_error}"

    if studio_payload:
        studio_info = studio_payload.get("studio_info")
        seen_projects = set()

        for project in studio_payload.get("projects", []):
            project_identity = get_studio_project_identity(project)
            if project_identity in seen_projects:
                continue
            seen_projects.add(project_identity)

            local_match = None

            for title in get_project_title_options(project):
                normalized_title = normalize_anime_match_name(title)
                if normalized_title and normalized_title in local_match_index:
                    local_match = local_match_index[normalized_title]
                    break

            studio_projects.append(
                build_studio_project_item(
                    project,
                    local_match
                )
            )

    if not studio_payload:
        fallback_used = True
        studio_projects = build_local_studio_fallback_projects(
            studio_name,
            local_anime,
            allow_fetch_missing=False
        )

    return_path = request.full_path if request.full_path else request.path
    if return_path.endswith("?"):
        return_path = return_path[:-1]

    # Enrich each project with normalized display metadata & same-origin canvas poster URL
    format_counter = Counter()
    studio_catalog = []
    for idx, p in enumerate(studio_projects):
        fmt_key, fmt_label = _normalize_studio_format(p.get("format"))
        status_key, status_label = _normalize_studio_status(p.get("status"))
        score_10 = _normalize_studio_score(p.get("score"))
        season_raw = str(p.get("season") or "").strip()
        season_label = season_raw.title() if season_raw else ""
        canvas_poster = _build_studio_canvas_poster(p.get("poster"))

        if p.get("in_library") and p.get("local_detail_url"):
            detail_url = p["local_detail_url"]
        elif fallback_used and p.get("mal_id"):
            detail_url = url_for("external_anime_detail", mal_id=p["mal_id"], return_to=return_path)
        elif p.get("id"):
            detail_url = url_for("external_anime_detail", anilist_id=p["id"], return_to=return_path)
        else:
            detail_url = ""

        synopsis = _clean_studio_synopsis(p.get("description"))

        p["format_key"] = fmt_key
        p["format_label"] = fmt_label or "TV"
        p["status_key"] = status_key
        p["status_label"] = status_label
        p["score_10"] = score_10
        p["score_display"] = f"{score_10:.1f}" if score_10 is not None else ""
        p["season_label"] = season_label
        p["canvas_poster"] = canvas_poster
        p["detail_url"] = detail_url
        p["synopsis"] = synopsis
        p["catalog_index"] = idx

        if fmt_key:
            format_counter[fmt_key] += 1

        search_parts = [
            p.get("name"),
            p.get("title_romaji"),
            p.get("title_english"),
            p.get("title_native"),
        ]
        search_text = " ".join(str(part).strip() for part in search_parts if part).lower()

        studio_catalog.append({
            "index": idx,
            "id": p.get("id"),
            "name": p.get("name") or "Untitled",
            "search_text": search_text,
            "poster": p.get("poster") or url_for("static", filename="img/arcana.jpg"),
            "canvas_poster": canvas_poster,
            "format_key": fmt_key,
            "format_label": p["format_label"],
            "status_key": status_key,
            "status_label": status_label,
            "season_label": season_label,
            "year": int(p.get("year") or 0),
            "episodes": int(p.get("episodes") or 0),
            "score": score_10 if score_10 is not None else 0,
            "score_display": p["score_display"],
            "popularity": int(p.get("popularity") or 0),
            "in_library": bool(p.get("in_library")),
            "detail_url": detail_url,
            "synopsis": synopsis,
        })

    library_projects = [
        project for project in studio_projects
        if project.get("in_library")
    ]
    outside_projects_count = len(studio_projects) - len(library_projects)

    # Compute additional profile statistics
    years = [p.get("year") for p in studio_projects if p.get("year") and p.get("year") != 0]
    earliest_year = min(years) if years else None
    newest_year = max(years) if years else None

    clean_doms = [
        _STUDIO_FORMAT_MAP.get(fmt, fmt.replace("_", " ").title())
        for fmt, _count in format_counter.most_common(2)
    ]
    dominant_formats_str = ", ".join(clean_doms) if clean_doms else ""

    studio_formats = [
        {
            "key": fmt,
            "label": _STUDIO_FORMAT_MAP.get(fmt, fmt.replace("_", " ").title()),
            "count": count,
        }
        for fmt, count in format_counter.most_common()
    ]

    # Group projects by year (kept for template context parity)
    by_year = {}
    for p in studio_projects:
        year = p.get("year")
        y_key = year if (year and year != 0) else 0
        by_year.setdefault(y_key, []).append(p)

    sorted_years = sorted([yk for yk in by_year.keys() if yk > 0], reverse=True)
    if 0 in by_year:
        sorted_years.append(0)

    projects_by_year = [(yk, by_year[yk]) for yk in sorted_years]

    return render_template(
        "studio.html",
        studio_name=studio_name,
        studio_info=studio_info,
        studio_projects=studio_projects,
        studio_catalog=studio_catalog,
        studio_formats=studio_formats,
        projects_by_year=projects_by_year,
        library_projects=library_projects,
        total_projects=len(studio_projects),
        total_in_library=len(library_projects),
        total_outside_library=outside_projects_count,
        studio_error=studio_error,
        fallback_used=fallback_used,
        studio_provider=(studio_payload or {}).get("provider", ANILIST_METADATA_PROVIDER),
        studio_anime=library_projects,
        total_anime=len(library_projects),
        earliest_year=earliest_year,
        newest_year=newest_year,
        dominant_formats=dominant_formats_str,
        studio_return_url=return_to,
        studio_return_label="Back to Anime" if return_to != url_for("index") else "Back to Library"
    )


_SEIYUU_MONTH_ABBR = (
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

_SEIYUU_FORMAT_MAP = {
    "TV": "TV",
    "TV_SHORT": "TV Short",
    "MOVIE": "Movie",
    "SPECIAL": "Special",
    "OVA": "OVA",
    "ONA": "ONA",
    "MUSIC": "Music",
    "ANIME": "",
}


def _format_seiyuu_birth_date(raw_value):
    text = str(raw_value or "").strip()
    if not text:
        return ""
    if text.startswith("--"):
        parts = text[2:].split("-")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            m, d = int(parts[0]), int(parts[1])
            if 1 <= m <= 12 and 1 <= d <= 31:
                return f"{_SEIYUU_MONTH_ABBR[m]} {d}"
        return text
    parts = text.split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        if 1 <= m <= 12 and 1 <= d <= 31:
            return f"{d} {_SEIYUU_MONTH_ABBR[m]} {y}"
    return text


def _normalize_seiyuu_media_format(raw_format):
    token = str(raw_format or "").strip().upper()
    if not token:
        return ""
    if token in _SEIYUU_FORMAT_MAP:
        return _SEIYUU_FORMAT_MAP[token]
    return token.replace("_", " ").title()


def _normalize_seiyuu_language(raw_lang):
    text = str(raw_lang or "").strip()
    if not text:
        return ""
    return text.replace("_", " ").title()


def seiyuu_page(staff_id):
    """Display seiyuu/voice actor profile and voice roles"""
    return_to = request.args.get("return_to", "").strip()
    parsed_return_to = urlparse(return_to)
    if (
        parsed_return_to.scheme
        or parsed_return_to.netloc
        or not parsed_return_to.path.startswith("/anime/")
    ):
        return_to = url_for("index")
    return_label = "Back to Anime" if return_to != url_for("index") else "Back to Library"

    local_anime = get_anime()
    local_match_index = build_local_anime_match_index(local_anime)
    fallback_name = request.args.get("name", "").strip() or None
    requested_provider = request.args.get("provider", ANILIST_METADATA_PROVIDER).strip().lower()
    if requested_provider == TENRAI_METADATA_PROVIDER:
        seiyuu_data, seiyuu_error = get_cached_tenrai_seiyuu_detail(
            staff_id,
            staff_name=fallback_name,
        )
    else:
        seiyuu_data, seiyuu_error = fetch_anilist_seiyuu_detail(
            staff_id,
            fallback_name=fallback_name,
        )

    if not seiyuu_data:
        return render_template(
            "seiyuu.html",
            seiyuu_data=None,
            seiyuu_error=seiyuu_error or "Seiyuu not found",
            voice_roles=[],
            library_roles=[],
            seiyuu_return_url=return_to,
            seiyuu_return_label=return_label
        ), 404

    # Process voice roles and check if in library
    all_roles = [dict(role) for role in (seiyuu_data.get("voice_roles") or []) if isinstance(role, dict)]
    library_roles = []

    for role in all_roles:
        role["media_format_label"] = _normalize_seiyuu_media_format(
            role.get("media_format") or role.get("media_type")
        )
        media_title = role.get("media_title", "")
        for title in [media_title, role.get("media_title_romaji", "")]:
            if title:
                normalized_title = normalize_anime_match_name(title)
                if normalized_title and normalized_title in local_match_index:
                    local_match = local_match_index[normalized_title]
                    role["in_library"] = True
                    role["local_anime_name"] = local_match.get("name")
                    role["local_detail_url"] = url_for("anime_detail", anime_name=local_match.get("name"))
                    library_roles.append(role)
                    break

    other_roles = [role for role in all_roles if not role.get("in_library")]
    bio_content = build_person_bio_content(seiyuu_data.get("description"))
    profile_url = sanitize_external_url(seiyuu_data.get("site_url"))
    social_links = list(bio_content["social_links"])
    if profile_url:
        social_links.append({"label": "AniList Profile" if seiyuu_data.get("source") == "AniList" else "Profile", "url": profile_url})

    backdrop_image = next(
        (role.get("media_poster") for role in library_roles + other_roles if role.get("media_poster")),
        None
    )
    formatted_birth_date = _format_seiyuu_birth_date(seiyuu_data.get("date_of_birth"))
    formatted_language = _normalize_seiyuu_language(seiyuu_data.get("language"))

    return render_template(
        "seiyuu.html",
        seiyuu_data=seiyuu_data,
        seiyuu_error=seiyuu_error,
        voice_roles=all_roles,
        library_roles=library_roles,
        other_roles=other_roles,
        bio_paragraphs=bio_content["paragraphs"],
        social_links=social_links,
        backdrop_image=backdrop_image,
        formatted_birth_date=formatted_birth_date,
        formatted_language=formatted_language,
        seiyuu_return_url=return_to,
        seiyuu_return_label=return_label
    )


def _build_season_aware_local_matcher(local_anime, local_match_index):
    """Build a matcher resolving (anim, season_name) by MAL ID, AniList ID, or season-safe title."""
    mal_id_map = {}
    anilist_id_map = {}
    season_title_map = {}

    def _register(anim, season_name, meta_key):
        entry = (anim, season_name)
        cached = get_cached_metadata_only(meta_key) or {}
        m_map = get_metadata_mapping(meta_key) or {}

        m_id = normalize_provider_id(cached.get("mal_id")) or normalize_provider_id(m_map.get("mal_id"))
        if m_id:
            mal_id_map.setdefault(str(m_id), entry)

        al_id = (
            normalize_provider_id(cached.get("anilist_id"))
            or normalize_provider_id(cached.get("id"))
            or normalize_provider_id(m_map.get("anilist_id"))
        )
        if al_id:
            anilist_id_map.setdefault(str(al_id), entry)

        names = {meta_key}
        if season_name and anim.get("name"):
            names.add(f"{anim['name']} {season_name}")
        if cached.get("title"):
            names.add(cached["title"])
        for t in names:
            norm_s = normalize_season_match_title(t)
            if norm_s:
                season_title_map.setdefault(norm_s, []).append((entry, extract_season_part_signature(t)))

    for anim in (local_anime or []):
        name = anim.get("name")
        if not name:
            continue
        for season_name in _list_local_season_folders(name):
            _register(anim, season_name, get_season_metadata_name(name, season_name))
        _register(anim, None, name)

    def _match(anilist_id=None, mal_id=None, title_candidates=None):
        if mal_id:
            hit = mal_id_map.get(str(mal_id))
            if hit:
                return hit
        if anilist_id:
            hit = anilist_id_map.get(str(anilist_id))
            if hit:
                return hit
        for cand in (title_candidates or []):
            if not cand:
                continue
            norm_s = normalize_season_match_title(cand)
            cand_sig = extract_season_part_signature(cand)
            if norm_s and norm_s in season_title_map:
                for entry, entry_sig in season_title_map[norm_s]:
                    if cand_sig == entry_sig:
                        return entry
        for cand in (title_candidates or []):
            if not cand:
                continue
            norm = normalize_anime_match_name(cand)
            if norm and norm in local_match_index:
                anim = local_match_index[norm]
                cand_sig = extract_season_part_signature(cand)
                anim_sig = extract_season_part_signature(anim.get("name"))
                if cand_sig == anim_sig or cand_sig == (None, None):
                    return (anim, None)
        return (None, None)

    return _match


def external_anime_detail(anilist_id=None, mal_id=None):
    """Informational detail page for anime outside user's local library."""
    return_to = request.args.get("return_to", "").strip()
    parsed_return_to = urlparse(return_to)
    allowed_paths = (
        parsed_return_to.path.startswith("/studio/")
        or parsed_return_to.path.startswith("/seiyuu/")
        or parsed_return_to.path.startswith("/anime/")
        or parsed_return_to.path.startswith("/movie/")
        or parsed_return_to.path in ("/", "/profile", "/mal/profile", "/schedule", "/movies")
    )
    if parsed_return_to.scheme or parsed_return_to.netloc or not allowed_paths:
        return_to = url_for("index")
        parsed_return_to = urlparse(return_to)

    return_label = "Back to Library"
    if parsed_return_to.path.startswith("/studio/"):
        studio_part = unquote(parsed_return_to.path.split("/studio/")[-1])
        return_label = f"Back to {studio_part}" if studio_part else "Back to Studio"
    elif parsed_return_to.path.startswith("/seiyuu/"):
        return_label = "Back to Seiyuu"
    elif parsed_return_to.path.startswith("/anime/"):
        return_label = "Back to Anime"
    elif parsed_return_to.path.startswith("/movie/"):
        return_label = "Back to Movie"
    elif parsed_return_to.path in ("/profile", "/mal/profile"):
        return_label = "Back to Profile"
    elif parsed_return_to.path == "/schedule":
        return_label = "Back to Schedule"
    elif parsed_return_to.path == "/movies":
        return_label = "Back to Movies"

    title_hint = request.args.get("title", "").strip() or None
    if title_hint:
        anime_info = get_cached_external_anime_info(anilist_id=anilist_id, mal_id=mal_id, title_hint=title_hint)
    else:
        anime_info = get_cached_external_anime_info(anilist_id=anilist_id, mal_id=mal_id)
    if not anime_info:
        return render_template(
            "external_anime_error.html",
            anilist_id=anilist_id or f"MAL-{mal_id}",
            return_to=return_to,
            return_label=return_label,
            current_theme=load_settings().get("theme_preset", "dark-blue")
        ), 404

    anime_view = dict(anime_info)
    _, fmt_label = _normalize_studio_format(anime_view.get("format"))
    status_key, status_label = _normalize_studio_status(anime_view.get("status"))
    if fmt_label:
        anime_view["format"] = fmt_label
    if status_label:
        anime_view["status"] = status_label
    anime_view["status_key"] = status_key

    # Bridge with local library (per-season ID + season-safe title matching)
    local_anime = get_anime()
    local_match_index = build_local_anime_match_index(local_anime)
    match_local = _build_season_aware_local_matcher(local_anime, local_match_index)

    title_candidates = [
        anime_view.get("title_english"),
        anime_view.get("title_romaji"),
        anime_view.get("name"),
    ] + (anime_view.get("synonyms") or [])

    local_match, local_match_season = match_local(
        anilist_id=anime_view.get("id"),
        mal_id=anime_view.get("id_mal"),
        title_candidates=title_candidates,
    )
    local_match_url = None
    if local_match:
        if local_match_season:
            local_match_url = url_for("anime_detail", anime_name=local_match["name"], season=local_match_season)
        else:
            local_match_url = url_for("anime_detail", anime_name=local_match["name"])

    # Enrich relations with normalized format/status & local library match
    enriched_relations = []
    for rel in anime_view.get("relations", []):
        r_item = dict(rel)
        _, rel_fmt = _normalize_studio_format(r_item.get("format"))
        _, rel_status = _normalize_studio_status(r_item.get("status"))
        if rel_fmt:
            r_item["format"] = rel_fmt
        if rel_status:
            r_item["status"] = rel_status

        rel_match, rel_season = match_local(
            anilist_id=r_item.get("id"),
            mal_id=r_item.get("id_mal"),
            title_candidates=[r_item.get("title"), r_item.get("title_romaji")],
        )
        r_item["in_library"] = rel_match is not None
        if rel_match:
            if rel_season:
                r_item["detail_url"] = url_for("anime_detail", anime_name=rel_match["name"], season=rel_season)
            else:
                r_item["detail_url"] = url_for("anime_detail", anime_name=rel_match["name"])
            r_item["local_name"] = rel_match["name"]
        elif r_item.get("id"):
            r_item["detail_url"] = url_for("external_anime_detail", anilist_id=r_item["id"], return_to=request.full_path if hasattr(request, "full_path") else request.path)
            r_item["local_name"] = None
        elif r_item.get("id_mal"):
            r_item["detail_url"] = url_for("external_anime_detail", mal_id=r_item["id_mal"], return_to=request.full_path if hasattr(request, "full_path") else request.path)
            r_item["local_name"] = None
        else:
            r_item["detail_url"] = None
            r_item["local_name"] = None
        enriched_relations.append(r_item)

    # Enrich recommendations with normalized format/status & local library match
    enriched_recommendations = []
    for rec in anime_view.get("recommendations", []):
        rec_item = dict(rec)
        _, rec_fmt = _normalize_studio_format(rec_item.get("format"))
        _, rec_status = _normalize_studio_status(rec_item.get("status"))
        if rec_fmt:
            rec_item["format"] = rec_fmt
        if rec_status:
            rec_item["status"] = rec_status

        rec_match, rec_season = match_local(
            anilist_id=rec_item.get("id"),
            mal_id=rec_item.get("id_mal"),
            title_candidates=[rec_item.get("title"), rec_item.get("title_romaji")],
        )
        rec_item["in_library"] = rec_match is not None
        if rec_match:
            if rec_season:
                rec_item["detail_url"] = url_for("anime_detail", anime_name=rec_match["name"], season=rec_season)
            else:
                rec_item["detail_url"] = url_for("anime_detail", anime_name=rec_match["name"])
            rec_item["local_name"] = rec_match["name"]
        elif rec_item.get("id"):
            rec_item["detail_url"] = url_for("external_anime_detail", anilist_id=rec_item["id"], return_to=request.full_path if hasattr(request, "full_path") else request.path)
            rec_item["local_name"] = None
        elif rec_item.get("id_mal"):
            rec_item["detail_url"] = url_for("external_anime_detail", mal_id=rec_item["id_mal"], return_to=request.full_path if hasattr(request, "full_path") else request.path)
            rec_item["local_name"] = None
        else:
            rec_item["detail_url"] = None
            rec_item["local_name"] = None
        enriched_recommendations.append(rec_item)

    return render_template(
        "external_anime.html",
        anime=anime_view,
        local_match=local_match,
        local_match_url=local_match_url,
        relations=enriched_relations,
        recommendations=enriched_recommendations,
        return_to=return_to,
        return_label=return_label,
        current_theme=load_settings().get("theme_preset", "dark-blue")
    )


def movies():
    movie_list = get_movies()
    featured_movies = random.sample(
        movie_list,
        k=min(5, len(movie_list)),
    ) if movie_list else []

    return render_template(
        "movies.html",
        movies=movie_list,
        featured_movies=featured_movies,
    )


def _parse_duration_string_seconds(raw_duration):
    text = str(raw_duration or "").strip()
    if not text:
        return 0
    if text.lower().endswith("min"):
        try:
            return int(float(text[:-3].strip()) * 60)
        except ValueError:
            return 0
    parts = text.split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return 0
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    return 0


def movie_detail_page(filename):
    video_path = safe_join_media_path(
        constants.MOVIE_PATH,
        filename
    )

    if (
        not video_path
        or not os.path.isfile(video_path)
        or not video_path.lower().endswith(VIDEO_EXTENSIONS)
    ):
        return "Movie not found", 404

    clean_title = clean_movie_title(filename)
    anime_info = get_cached_anilist_info(clean_title)

    # Ambil durasi dan resolusi
    episode_info = get_episode_cache("Movies", video_path)

    # Buat list episode buatan (hanya 1 item)
    episodes = [{
        "file": filename,
        "episode": 1,
        "thumbnail": internal_url_for("thumbnail", anime_name="Movies", episode=filename),
        "duration": episode_info["duration"],
        "resolution": episode_info["resolution"]
    }]

    history = load_history_data()
    watch_history_key = get_watch_history_key("Movies", filename)
    h_data = history.get(watch_history_key)
    if not h_data:
        legacy_data = history.get("Movies")
        if legacy_data and legacy_data.get("episode") == filename:
            h_data = legacy_data

    resume_time = 0
    if h_data and h_data.get("episode") == filename:
        resume_time = h_data.get("last_seconds", 0)

    _fmt_key, movie_format_label = _normalize_studio_format(
        anime_info.get("format") if anime_info else None
    )
    movie_format_label = movie_format_label or "Movie"
    _status_key, movie_status_label = _normalize_studio_status(
        anime_info.get("status") if anime_info else None
    )
    movie_score_10 = _normalize_studio_score(
        anime_info.get("score") if anime_info else None
    )
    movie_score_display = f"{movie_score_10:.1f}" if movie_score_10 is not None else ""

    tech_info = probe_movie_tech_info(video_path)
    duration_seconds = int(tech_info.get("duration_seconds") or 0)
    if duration_seconds <= 0:
        duration_seconds = _parse_duration_string_seconds(episode_info.get("duration"))
    if duration_seconds <= 0 and anime_info and anime_info.get("duration"):
        try:
            duration_seconds = int(anime_info["duration"]) * 60
        except (TypeError, ValueError):
            duration_seconds = 0

    watched_min = int(resume_time // 60) if resume_time and resume_time > 0 else 0
    total_min = int(round(duration_seconds / 60.0)) if duration_seconds > 0 else 0
    remaining_min = max(0, total_min - watched_min) if total_min > 0 else 0
    progress_pct = (
        int(round(min(100.0, (float(resume_time) / float(duration_seconds)) * 100.0)))
        if resume_time and resume_time > 0 and duration_seconds > 0
        else 0
    )
    video_info = tech_info.get("video") or episode_info.get("resolution") or ""

    movie_film = {
        "start_over_url": url_for("player", anime_name="Movies", episode=filename, t=0),
        "has_progress": bool(resume_time and resume_time > 0),
        "watched_min": watched_min,
        "total_min": total_min,
        "remaining_min": remaining_min,
        "progress_pct": progress_pct,
        "file_name": filename,
        "file_size": tech_info.get("file_size") or "",
        "video": video_info,
        "audio": tech_info.get("audio") or "",
        "subtitles": tech_info.get("subtitles") or "",
    }

    return render_template(
        "anime.html",
        anime_name=clean_title,      # Used for metadata/poster
        folder_name="Movies",       # Used for searching files on disk
        episodes=episodes,
        anime_info=anime_info,
        anilist_mapping=get_anilist_mapping(clean_title),
        metadata_mapping=get_metadata_mapping(clean_title),
        metadata_search_name=clean_title,
        is_movie=True,
        resume_time=resume_time,
        movie_format_label=movie_format_label,
        movie_status_label=movie_status_label,
        movie_score_display=movie_score_display,
        movie_film=movie_film,
    )


def index():
    status_filter = str(request.args.get("status", "ALL") or "ALL").strip().upper()
    if status_filter not in {"ALL", "RELEASING", "FINISHED"}:
        status_filter = "ALL"

    status_data = load_watch_status()
    anime_result = get_anime(return_error=True, status_data=status_data)
    if isinstance(anime_result, tuple):
        anime_list, library_error = anime_result
    else:
        anime_list, library_error = anime_result, None
    home_movies = get_movies(status_data=status_data)

    all_count = len(anime_list) + len(home_movies)
    library_is_empty = all_count == 0 and not library_error

    releasing_count = len([
        anime
        for anime in anime_list
        if anime.get("status") == "RELEASING"
    ])

    finished_count = len([
        anime
        for anime in anime_list
        if anime.get("status") == "FINISHED"
    ])

    featured_slides = []
    if anime_list:
        banner_cache = getattr(constants, "BANNER_CACHE", "")
        banner_candidates = []
        if banner_cache:
            for item in anime_list:
                name = item.get("name") if isinstance(item, dict) else None
                if not name:
                    continue
                safe_name = re.sub(r'[<>:"/\\|?*]', "_", name)
                if os.path.exists(os.path.join(banner_cache, f"{safe_name}.jpg")):
                    banner_candidates.append(item)

        if banner_candidates:
            # Rotate featured hero slides every 30 minutes (banner-only).
            hero_seed = int(datetime.now().timestamp() // 1800)
            slot_rng = random.Random(hero_seed)
            slider_candidates = slot_rng.sample(
                banner_candidates,
                min(len(banner_candidates), 5)
            )
            for item in slider_candidates:
                info = get_cached_metadata_only(item["name"])
                _schedule_metadata_refresh(item["name"])
                featured_slides.append({
                    "anime": item,
                    "info": info
                })

    history = load_history_data()
    valid_anime_names = {item.get("name") for item in anime_list if item.get("name")}
    valid_movie_files = {item.get("file") for item in home_movies if item.get("file")}

    continue_watching = []
    recent_items = sorted(
        ((key, data) for key, data in history.items() if isinstance(data, dict)),
        key=lambda entry: str(entry[1].get("updated_at") or ""),
        reverse=True,
    )
    for history_key, data in recent_items:
        episode = data.get("episode")
        if not episode:
            continue

        try:
            watched_seconds = float(data.get("last_seconds", 0) or 0)
        except (TypeError, ValueError):
            watched_seconds = 0
        if watched_seconds <= 0:
            continue

        is_movie = (
            history_key.startswith(MOVIE_HISTORY_PREFIX)
            or history_key == "Movies"
            or data.get("media_name") == "Movies"
        )

        if is_movie:
            if episode not in valid_movie_files:
                continue
        elif history_key not in valid_anime_names:
            continue

        media_name = "Movies" if is_movie else data.get("media_name", history_key)
        display_name = (
            data.get("display_name")
            or get_watch_history_display_name(media_name, episode)
        )

        continue_watching.append({
            "history_key": history_key,
            "name": media_name,
            "display_name": display_name,
            "title_lang": get_title_language(display_name),
            "is_movie": is_movie,
            "episode": episode,
            "episode_num": data.get("episode_num"),
            "episode_display_name": data.get("episode_display_name"),
            "time_str": data.get("time_str"),
            "updated_at": data.get("updated_at", ""),
            "image_url": url_for(
                "thumbnail",
                anime_name="Movies",
                episode=episode
            ) if is_movie else url_for(
                "banner",
                anime_name=media_name
            ),
            "progress_percent": get_continue_progress_percent(data)
        })

        if len(continue_watching) == 6:
            break

    response = make_response(render_template(
        "index.html",
        anime_list=anime_list,
        home_movies=home_movies,
        library_is_empty=library_is_empty,
        library_error=library_error,
        featured_slides=featured_slides,
        continue_watching=continue_watching,
        status_filter=status_filter,
        all_count=all_count,
        releasing_count=releasing_count,
        finished_count=finished_count
    ))
    return response


_DEFAULT_GET_EPISODE_CACHE = get_episode_cache
_DEFAULT_GET_EPISODE_WATCH_STATUS = get_episode_watch_status


def _episode_page_data(anime_name, folder, season, files, *, movie_catalog=False):
    if not files:
        return

    paths = [os.path.join(folder, filename) for filename in files]
    cache_season = None if movie_catalog else season
    cache = None
    if get_episode_cache is _DEFAULT_GET_EPISODE_CACHE:
        cache = get_episode_cache_batch(anime_name, paths, cache_season)

    statuses = None
    if get_episode_watch_status is _DEFAULT_GET_EPISODE_WATCH_STATUS:
        statuses = get_episode_watch_status_batch(anime_name)

    for filename, path in zip(files, paths):
        relative_path = os.path.join(season, filename) if season else filename
        relative_path = relative_path.replace(os.sep, "/")
        if cache is not None:
            info = cache[path]
        elif movie_catalog:
            info = get_episode_cache(anime_name, path)
        else:
            info = get_episode_cache(anime_name, path, season)
        status = (
            statuses.get(relative_path, {}) if statuses is not None
            else get_episode_watch_status(anime_name, relative_path)
        )
        yield filename, relative_path, info, status


def anime_detail(anime_name):
    anime_path = find_anime_path(
        anime_name
    )

    if not anime_path or not os.path.isdir(anime_path):
        clear_media_path_cache()
        return render_template("anime_not_found.html", anime_name=anime_name), 404

    seasons = []

    try:
        dir_items = os.listdir(anime_path)
    except OSError:
        clear_media_path_cache()
        return render_template("anime_not_found.html", anime_name=anime_name), 404

    for item in dir_items:
        item_path = os.path.join(
            anime_path,
            item
        )

        if not os.path.isdir(item_path):
            continue

        try:
            has_video = any(
                filename.lower().endswith(VIDEO_EXTENSIONS)
                for filename in os.listdir(item_path)
            )
        except OSError:
            has_video = False

        if has_video:
            short_label = re.sub(r'^season[\s._-]*', '', item, flags=re.IGNORECASE).strip()
            seasons.append({
                "name": item,
                "label": short_label or item,
            })

    seasons.sort(key=lambda item: get_episode_sort_key(item["name"]))
    selected_season = None
    episode_source_path = anime_path

    if seasons:
        requested_season = request.args.get("season", "").strip()
        season_names = {item["name"] for item in seasons}
        selected_season = requested_season if requested_season in season_names else seasons[0]["name"]
        episode_source_path = safe_join_media_path(anime_path, selected_season)
        if not episode_source_path or not os.path.isdir(episode_source_path):
            abort(404)

    episodes = []
    video_files = []

    try:
        source_files = os.listdir(episode_source_path)
    except OSError:
        clear_media_path_cache()
        return render_template("anime_not_found.html", anime_name=anime_name), 404

    for file in source_files:
        if file.lower().endswith(
            VIDEO_EXTENSIONS
        ):
            video_files.append(
                file
            )

    video_files.sort(
        key=get_episode_sort_key
    )
    episode_name_settings = load_settings()

    page_data = _episode_page_data(anime_name, episode_source_path, selected_season, video_files)
    for index, (file, relative_file, episode_info, watch_status) in enumerate(page_data, start=1):
        episode_identity = parse_episode_identity(file)
        episode_number = episode_identity["number"]
        episode_label = episode_identity["label"]

        custom_display_name = get_episode_display_override(
            anime_name,
            relative_file,
            settings=episode_name_settings,
        )

        episodes.append({
            "file": relative_file,
            "episode": episode_number,
            "episode_label": episode_label,
            "display_name": custom_display_name or episode_identity["display_name"],
            "default_display_name": episode_identity["display_name"],
            "display_name_custom": bool(custom_display_name),
            "episode_kind": episode_identity["kind"],
            "episode_end": episode_identity["end_number"],
            "list_position": index,
            "thumbnail": internal_url_for("thumbnail", anime_name=anime_name, episode=relative_file),
            "duration": episode_info["duration"],
            "resolution": episode_info["resolution"],
            "watched": watch_status.get("watched", False),
            "progress": watch_status.get("progress", 0),
            "resume_seconds": watch_status.get("current_seconds", 0)
        })

    resume_episode = None
    resume_label = "Start Watching"
    all_episodes_watched = bool(episodes) and all(
        episode.get("watched", False)
        for episode in episodes
    )

    in_progress_episodes = [
        episode
        for episode in episodes
        if episode.get("progress", 0) > 0 and not episode.get("watched", False)
    ]

    if in_progress_episodes:
        resume_episode = max(
            in_progress_episodes,
            key=lambda episode: episode.get("episode", 0)
        )
        resume_label = "Resume Watching"
    else:
        history = load_history_data()
        history_data = history.get(get_watch_history_key(anime_name, ""))
        history_episode_file = history_data.get("episode") if isinstance(history_data, dict) else None
        history_episode = next(
            (
                episode
                for episode in episodes
                if episode.get("file") == history_episode_file
            ),
            None
        )

        if history_episode and not all_episodes_watched:
            resume_episode = history_episode
            resume_label = "Resume Watching"

        unwatched_episode = next(
            (
                episode
                for episode in episodes
                if not episode.get("watched", False)
            ),
            None
        )

        if not resume_episode and unwatched_episode:
            resume_episode = unwatched_episode
            resume_label = "Start Watching" if unwatched_episode.get("episode") == 1 else "Continue Watching"
        elif not resume_episode and episodes:
            resume_episode = episodes[0]
            resume_label = "Rewatch"

    anime_info = (
        get_season_anilist_info(anime_name, selected_season)
        if selected_season
        else get_cached_anilist_info(anime_name)
    )
    metadata_name = (
        get_season_metadata_name(anime_name, selected_season)
        if selected_season
        else anime_name
    )

    debug_log(f"Anime info loaded for {anime_name}: {anime_info}")

    return render_template(
        "anime.html",
        anime_name=anime_name,
        folder_name=anime_name,
        episodes=episodes,
        resume_episode=resume_episode,
        resume_label=resume_label,
        anime_info=anime_info,
        anilist_mapping=get_anilist_mapping(metadata_name),
        metadata_mapping=get_metadata_mapping(metadata_name),
        metadata_search_name=metadata_name,
        seasons=seasons,
        selected_season=selected_season
    )


def player(anime_name, episode):
    anime_path = find_media_path(
        anime_name
    )

    if not anime_path or not os.path.isdir(anime_path):
        clear_media_path_cache()
        return render_template("anime_not_found.html", anime_name=anime_name), 404

    current_video_path = safe_join_media_path(
        anime_path,
        episode
    )

    if (
        not current_video_path
        or not os.path.isfile(current_video_path)
        or not current_video_path.lower().endswith(VIDEO_EXTENSIONS)
    ):
        abort(404)

    episode_dir = os.path.dirname(
        current_video_path
    )

    try:
        season_name = os.path.relpath(
            episode_dir,
            anime_path
        )
    except ValueError:
        abort(404)

    if season_name == ".":
        season_name = None

    current_file = os.path.basename(
        current_video_path
    )

    if anime_name == "Movies":
        all_movies = get_movies()
        movie_file_map = {m["file"]: m for m in all_movies}
        video_files = [m["file"] for m in all_movies]
        if current_file not in video_files:
            video_files.insert(0, current_file)
    else:
        video_files = []
        try:
            ep_dir_files = os.listdir(episode_dir)
        except OSError:
            ep_dir_files = []
        for file in ep_dir_files:
            if file.lower().endswith(
                VIDEO_EXTENSIONS
            ):
                video_files.append(
                    file
                )
        video_files.sort(
            key=get_episode_sort_key
        )

    episodes = []
    settings = load_settings()
    episode_name_settings = settings

    page_data = _episode_page_data(
        anime_name, episode_dir, season_name, video_files, movie_catalog=anime_name == "Movies"
    )
    for index, (file, relative_url, episode_info, watch_status) in enumerate(page_data, start=1):
        if anime_name == "Movies":
            m_item = movie_file_map.get(file) if "movie_file_map" in locals() else None
            m_title = (m_item.get("title") if m_item else None) or clean_movie_title(file)
            episode_identity = {
                "number": index,
                "label": "Movie",
                "display_name": m_title,
                "kind": "movie",
                "end_number": None
            }
            custom_display_name = m_title
        else:
            episode_identity = parse_episode_identity(file)
            custom_display_name = get_episode_display_override(
                anime_name,
                relative_url,
                settings=episode_name_settings,
            )

        episode_number = episode_identity["number"]
        episode_label = episode_identity["label"]

        episodes.append({
            "file": relative_url,
            "episode": episode_number,
            "episode_label": episode_label,
            "display_name": custom_display_name or episode_identity["display_name"],
            "default_display_name": episode_identity["display_name"],
            "display_name_custom": bool(custom_display_name),
            "episode_kind": episode_identity["kind"],
            "episode_end": episode_identity["end_number"],
            "list_position": index,
            "thumbnail": internal_url_for("thumbnail", anime_name=anime_name, episode=relative_url),
            "duration": episode_info["duration"],
            "resolution": episode_info["resolution"],
            "watched": watch_status.get("watched", False),
            "progress": watch_status.get("progress", 0),
            "resume_seconds": watch_status.get("current_seconds", 0)
        })

    current_index = 0
    for i, file in enumerate(
        video_files
    ):
        if file == current_file:
            current_index = i
            break

    previous_episode = None
    next_episode = None

    if current_index > 0:
        previous_episode = (
            video_files[
                current_index - 1
            ]
        )
        if season_name:
            previous_episode = os.path.join(
                season_name,
                previous_episode
            ).replace(
                os.sep,
                "/"
            )

    if current_index < len(video_files) - 1:
        next_episode = (
            video_files[
                current_index + 1
            ]
        )
        if season_name:
            next_episode = os.path.join(
                season_name,
                next_episode
            ).replace(
                os.sep,
                "/"
            )

    if anime_name == "Movies":
        back_url = url_for(
            "movie_detail_page",
            filename=episode
        )
    else:
        back_url = url_for(
            "anime_detail",
            anime_name=anime_name
        )

    if season_name and anime_name != "Movies":
        back_url = url_for(
            "anime_detail",
            anime_name=anime_name,
            season=season_name.replace(os.sep, "/")
        )

    watch_history_key = get_watch_history_key(
        anime_name,
        episode
    )
    watch_display_name = get_watch_history_display_name(
        anime_name,
        episode
    )

    # Get last watch time for resume feature
    history_keys = (watch_history_key, "Movies") if anime_name == "Movies" else (watch_history_key,)
    history = load_history_data(history_keys=history_keys)
    resume_time = 0
    h_data = history.get(watch_history_key)
    if not h_data and anime_name == "Movies":
        legacy_data = history.get("Movies")
        if legacy_data and legacy_data.get("episode") == episode:
            h_data = legacy_data

    if h_data:
        if h_data.get("episode") == episode:
            resume_time = h_data.get("last_seconds", 0)

    initial_seek_time = None
    raw_start_t = request.args.get("t", "").strip()
    if raw_start_t:
        try:
            parsed_t = float(raw_start_t)
            if parsed_t >= 0 and parsed_t < 86400:
                initial_seek_time = parsed_t
        except (TypeError, ValueError):
            initial_seek_time = None

    if anime_name == "Movies":
        current_episode_number = current_index + 1
        current_episode_label = "Movie"
        current_episode_display_name = watch_display_name
    else:
        current_episode_identity = parse_episode_identity(current_file)
        current_episode_number = current_episode_identity["number"]
        current_episode_label = current_episode_identity["label"]
        current_episode_display_name = get_episode_display_override(
            anime_name,
            episode,
            settings=episode_name_settings,
        ) or current_episode_identity["display_name"]

    return render_template(
        "player.html",
        anime_name=anime_name,
        episode=episode,
        season_name=season_name,
        back_url=back_url,
        current_episode=current_episode_number,
        current_episode_label=current_episode_label,
        current_episode_display_name=current_episode_display_name,
        current_position=current_index + 1,
        total_episodes=len(video_files),
        previous_episode=previous_episode,
        next_episode=next_episode,
        resume_time=resume_time,
        initial_seek_time=initial_seek_time,
        watch_history_key=watch_history_key,
        watch_display_name=watch_display_name,
        is_movie=anime_name == "Movies",
        vlc_available=bool(
            (constants.VLC_PATH and os.path.isfile(constants.VLC_PATH))
            or shutil.which("vlc")
            or shutil.which("mpv")
        ),
        player_auto_next=settings.get("player_auto_next", True),
        player_default_audio_lang=settings.get("player_default_audio_lang", "jpn"),
        player_default_sub_lang=settings.get("player_default_sub_lang", "ind"),
        episodes=episodes
    )


def _format_mal_cached_at_label(cached_at):
    if not cached_at:
        return ""
    try:
        ts = float(cached_at)
    except (TypeError, ValueError):
        return ""
    diff = max(0, int(datetime.now().timestamp() - ts))
    if diff < 60:
        return "Just now"
    if diff < 3600:
        return f"{diff // 60}m ago"
    if diff < 86400:
        return f"{diff // 3600}h ago"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


@host_only
def mal_profile_page():
    session = get_mal_session()
    authenticated = session is not None
    settings = load_settings()
    theme = get_current_theme()

    if not authenticated:
        return render_template(
            "mal_profile.html",
            authenticated=False,
            client_id_configured=bool(get_effective_mal_client_id(settings)),
            current_theme=theme,
            user=None,
            animelist=[],
            status_filter="watching",
            status_label=format_mal_status_label("watching"),
            local_matched_count=0,
            cached_at=None,
            cached_at_label="",
            is_stale=False,
            list_has_more=False,
            list_error=False,
        )

    force_refresh = request.args.get("refresh") == "1"
    status_filter = request.args.get("status", "watching").strip().lower()
    valid_statuses = ["watching", "plan_to_watch", "completed", "on_hold", "dropped", "all"]
    if status_filter not in valid_statuses:
        status_filter = "watching"

    profile_data = get_mal_user_full_profile(force=force_refresh)
    user_info = profile_data.get("user") or {}
    list_result = get_mal_user_animelist(status=status_filter, force=force_refresh, with_status=True)
    enriched_list = enrich_mal_list_with_local_library(list_result["items"])

    is_stale = bool(profile_data.get("is_stale") or list_result["error"])
    cached_at = profile_data.get("cached_at")
    list_has_more = bool((list_result["paging"] or {}).get("next"))

    current_session = get_mal_session()
    if current_session is None or (
        session.auth_path != current_session.auth_path or session.generation != current_session.generation
    ):
        return redirect(url_for("mal_profile_page", status=status_filter))

    list_error = bool(list_result["error"] and not enriched_list)
    local_matched_count = sum(1 for item in enriched_list if item.get("in_library"))

    return render_template(
        "mal_profile.html",
        authenticated=True,
        client_id_configured=True,
        user=user_info,
        status_filter=status_filter,
        status_label=format_mal_status_label(status_filter),
        animelist=enriched_list,
        local_matched_count=local_matched_count,
        current_theme=theme,
        cached_at=cached_at,
        cached_at_label=_format_mal_cached_at_label(cached_at),
        is_stale=is_stale,
        list_has_more=list_has_more,
        list_error=list_error,
    )


def season_list(anime_name):
    """Redirect the removed season index to the integrated anime detail page."""
    return redirect(url_for("anime_detail", anime_name=anime_name))


def season_detail(anime_name, season_name):
    """Keep old season bookmarks working with the integrated season selector."""
    anime_path = find_anime_path(anime_name)
    if not anime_path or not os.path.isdir(anime_path):
        clear_media_path_cache()
        return render_template("anime_not_found.html", anime_name=anime_name), 404

    season_path = safe_join_media_path(anime_path, season_name)
    if not season_path or not os.path.isdir(season_path):
        return "Season not found", 404

    return redirect(
        url_for("anime_detail", anime_name=anime_name, season=season_name)
    )


def favicon():
    ico_path = os.path.join(RESOURCE_DIR, "static", "favicon.ico")
    if os.path.isfile(ico_path):
        return send_file(ico_path, mimetype="image/x-icon")
    return send_file(
        os.path.join(RESOURCE_DIR, "static", "img/arcana.jpg"),
        mimetype="image/jpeg"
    )


def register_page_routes(app):
    """Register all HTML page routes on the Flask application."""
    app.add_url_rule("/setup", endpoint="setup_page", view_func=setup_page, methods=["GET", "POST"])
    app.add_url_rule("/settings", endpoint="settings_page", view_func=settings_page)
    app.add_url_rule("/about", endpoint="about", view_func=about)
    app.add_url_rule("/schedule", endpoint="schedule", view_func=schedule)
    app.add_url_rule("/studio/<path:studio_name>", endpoint="studio_page", view_func=studio_page)
    app.add_url_rule("/seiyuu/<int:staff_id>", endpoint="seiyuu_page", view_func=seiyuu_page)
    app.add_url_rule("/anime/external/<int:anilist_id>", endpoint="external_anime_detail", view_func=external_anime_detail)
    app.add_url_rule("/anime/external/mal/<int:mal_id>", endpoint="external_anime_detail", view_func=external_anime_detail)
    app.add_url_rule("/movies", endpoint="movies", view_func=movies)
    app.add_url_rule("/movie/<path:filename>", endpoint="movie_detail_page", view_func=movie_detail_page)
    app.add_url_rule("/", endpoint="index", view_func=index)
    app.add_url_rule("/anime/<anime_name>", endpoint="anime_detail", view_func=anime_detail)
    app.add_url_rule("/player/<anime_name>/<path:episode>", endpoint="player", view_func=player)
    app.add_url_rule("/profile", endpoint="mal_profile_page", view_func=mal_profile_page)
    app.add_url_rule("/mal/profile", endpoint="mal_profile_page_alias", view_func=mal_profile_page)
    app.add_url_rule("/anime/<anime_name>/seasons", endpoint="season_list", view_func=season_list)
    app.add_url_rule("/anime/<anime_name>/<season_name>", endpoint="season_detail", view_func=season_detail)
    app.add_url_rule("/favicon.ico", endpoint="favicon", view_func=favicon)
