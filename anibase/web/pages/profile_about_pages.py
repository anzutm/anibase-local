# anibase/web/pages/profile_about_pages.py
"""About and MyAnimeList Profile HTML page handlers."""

import os
import random
import re
import sys
from datetime import datetime
from urllib.parse import quote

from flask import redirect, render_template, request, url_for
from anibase.web.helpers import host_only


def _rp():
    return sys.modules["anibase.web.routes_pages"]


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
            anime_dir = _rp().find_anime_path(name)
            if not anime_dir or not os.path.isdir(anime_dir):
                continue
            cached_eps = []
            try:
                for root, _dirs, files in os.walk(anime_dir):
                    for filename in files:
                        if not filename.lower().endswith(_rp().VIDEO_EXTENSIONS):
                            continue
                        ep_path = os.path.join(root, filename)
                        if os.path.exists(_rp().get_thumbnail_cache_path(ep_path)):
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
        banner_cache = getattr(_rp().constants, "BANNER_CACHE", "")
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
        _rp().app_log(f"About closing art selection failed: {exc}", "WARN")
        return None


def _build_about_context():
    """Build read-only local runtime and library context for /about without network calls."""
    stats_unavailable = False

    try:
        is_local_client = bool(_rp().is_local_request())
    except Exception:
        is_local_client = False

    settings = {}
    settings_ok = False
    try:
        loaded = _rp().load_settings()
        if isinstance(loaded, dict):
            settings = loaded
            settings_ok = True
        else:
            stats_unavailable = True
    except Exception as exc:
        _rp().app_log(f"About context failed to load settings: {exc}", "WARN")
        stats_unavailable = True

    if settings_ok:
        lan_enabled = bool(settings.get("lan_access_enabled", False))
        discord_enabled = bool(settings.get("discord_rpc_enabled", False))
        library_paths_count = (
            len(_rp().get_settings_library_paths(settings))
            if is_local_client
            else None
        )
    else:
        lan_enabled = None
        discord_enabled = None
        library_paths_count = None

    try:
        theme_key = _rp().get_current_theme()
    except Exception:
        theme_key = "dark-blue"
    active_theme_label = _ABOUT_THEME_LABELS.get(theme_key, "Cobalt Blue")

    anime_count = None
    poster_wall_columns = []
    closing_art = None
    try:
        anime_result = _rp().get_anime(return_error=True)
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
        _rp().app_log(f"About context failed to load library stats: {exc}", "WARN")
        stats_unavailable = True

    mal_connected = None
    try:
        mal_auth = _rp().load_mal_auth()
        mal_connected = bool(isinstance(mal_auth, dict) and mal_auth.get("access_token"))
    except Exception as exc:
        _rp().app_log(f"About context failed to load MAL auth state: {exc}", "WARN")
        stats_unavailable = True

    ffmpeg_ready = None
    try:
        diagnostics = _rp().get_media_dependency_diagnostics(settings if settings_ok else None)
        if isinstance(diagnostics, dict) and isinstance(diagnostics.get("ffmpeg"), dict):
            ffmpeg_ready = bool(diagnostics["ffmpeg"].get("available"))
        else:
            stats_unavailable = True
    except Exception as exc:
        _rp().app_log(f"About context failed to load media diagnostics: {exc}", "WARN")
        stats_unavailable = True

    return {
        "app_version": _rp().APP_VERSION,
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
    session = _rp().get_mal_session()
    authenticated = session is not None
    settings = _rp().load_settings()
    theme = _rp().get_current_theme()

    if not authenticated:
        return render_template(
            "mal_profile.html",
            authenticated=False,
            client_id_configured=bool(_rp().get_effective_mal_client_id(settings)),
            current_theme=theme,
            user=None,
            animelist=[],
            status_filter="watching",
            status_label=_rp().format_mal_status_label("watching"),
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

    profile_data = _rp().get_mal_user_full_profile(force=force_refresh)
    user_info = profile_data.get("user") or {}
    list_result = _rp().get_mal_user_animelist(status=status_filter, force=force_refresh, with_status=True)
    enriched_list = _rp().enrich_mal_list_with_local_library(list_result["items"])

    is_stale = bool(profile_data.get("is_stale") or list_result["error"])
    cached_at = profile_data.get("cached_at")
    list_has_more = bool((list_result["paging"] or {}).get("next"))

    current_session = _rp().get_mal_session()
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
        status_label=_rp().format_mal_status_label(status_filter),
        animelist=enriched_list,
        local_matched_count=local_matched_count,
        current_theme=theme,
        cached_at=cached_at,
        cached_at_label=_format_mal_cached_at_label(cached_at),
        is_stale=is_stale,
        list_has_more=list_has_more,
        list_error=list_error,
    )

