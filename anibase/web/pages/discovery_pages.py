# anibase/web/pages/discovery_pages.py
"""Discovery HTML page handlers: Schedule, Studio, Seiyuu, and External Anime Detail."""

import os
import re
from collections import Counter
import sys
import time
from datetime import timedelta, timezone
from urllib.parse import quote, unquote, urlparse

from flask import abort, redirect, render_template, request, url_for


def _rp():
    return sys.modules["anibase.web.routes_pages"]


def schedule():
    local_tz = _rp().datetime.now().astimezone().tzinfo
    now_dt = _rp().datetime.now(local_tz)
    now_ts = int(now_dt.timestamp())
    timezone_offset_minutes = int(now_dt.utcoffset().total_seconds() // 60)
    timezone_label = now_dt.tzname() or f"UTC{timezone_offset_minutes / 60:+g}"
    schedule_scope = request.args.get("scope", "all").strip().lower()
    if schedule_scope not in {"all", "library"}:
        schedule_scope = "all"

    airing_list, schedule_error = _rp().get_cached_airing_schedule()
    all_processed = _rp().build_schedule_items(airing_list, local_tz, now_ts)
    library_processed = [
        item for item in all_processed
        if item.get("is_in_library")
    ]
    processed = library_processed if schedule_scope == "library" else all_processed
    schedule_provider = (
        "Tenrai fallback"
        if any(item.get("provider") == _rp().TENRAI_METADATA_PROVIDER for item in airing_list)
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
    schedule_end = (now_dt + timedelta(days=_rp().SCHEDULE_LOOKAHEAD_DAYS - 1)).strftime("%A, %d %B %Y")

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
        schedule_lookahead_days=_rp().SCHEDULE_LOOKAHEAD_DAYS,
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

    local_anime = _rp().get_anime()
    local_match_index = _rp().build_local_anime_match_index(local_anime)
    studio_payload, studio_error = _rp().fetch_anilist_studio_projects(studio_name)
    studio_info = None
    studio_projects = []
    fallback_used = bool(
        studio_payload and studio_payload.get("provider") == _rp().TENRAI_METADATA_PROVIDER
    )

    if not studio_payload:
        tenrai_payload, tenrai_error = _rp().get_tenrai_studio_projects(studio_name)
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
            project_identity = _rp().get_studio_project_identity(project)
            if project_identity in seen_projects:
                continue
            seen_projects.add(project_identity)

            local_match = None

            for title in _rp().get_project_title_options(project):
                normalized_title = _rp().normalize_anime_match_name(title)
                if normalized_title and normalized_title in local_match_index:
                    local_match = local_match_index[normalized_title]
                    break

            studio_projects.append(
                _rp().build_studio_project_item(
                    project,
                    local_match
                )
            )

    if not studio_payload:
        fallback_used = True
        studio_projects = _rp().build_local_studio_fallback_projects(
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
        studio_provider=(studio_payload or {}).get("provider", _rp().ANILIST_METADATA_PROVIDER),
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

    local_anime = _rp().get_anime()
    local_match_index = _rp().build_local_anime_match_index(local_anime)
    fallback_name = request.args.get("name", "").strip() or None
    requested_provider = request.args.get("provider", _rp().ANILIST_METADATA_PROVIDER).strip().lower()
    if requested_provider == _rp().TENRAI_METADATA_PROVIDER:
        seiyuu_data, seiyuu_error = _rp().get_cached_tenrai_seiyuu_detail(
            staff_id,
            staff_name=fallback_name,
        )
    else:
        seiyuu_data, seiyuu_error = _rp().fetch_anilist_seiyuu_detail(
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
                normalized_title = _rp().normalize_anime_match_name(title)
                if normalized_title and normalized_title in local_match_index:
                    local_match = local_match_index[normalized_title]
                    role["in_library"] = True
                    role["local_anime_name"] = local_match.get("name")
                    role["local_detail_url"] = url_for("anime_detail", anime_name=local_match.get("name"))
                    library_roles.append(role)
                    break

    other_roles = [role for role in all_roles if not role.get("in_library")]
    bio_content = _rp().build_person_bio_content(seiyuu_data.get("description"))
    profile_url = _rp().sanitize_external_url(seiyuu_data.get("site_url"))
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
        cached = _rp().get_cached_metadata_only(meta_key) or {}
        m_map = _rp().get_metadata_mapping(meta_key) or {}

        m_id = _rp().normalize_provider_id(cached.get("mal_id")) or _rp().normalize_provider_id(m_map.get("mal_id"))
        if m_id:
            mal_id_map.setdefault(str(m_id), entry)

        al_id = (
            _rp().normalize_provider_id(cached.get("anilist_id"))
            or _rp().normalize_provider_id(cached.get("id"))
            or _rp().normalize_provider_id(m_map.get("anilist_id"))
        )
        if al_id:
            anilist_id_map.setdefault(str(al_id), entry)

        names = {meta_key}
        if season_name and anim.get("name"):
            names.add(f"{anim['name']} {season_name}")
        if cached.get("title"):
            names.add(cached["title"])
        for t in names:
            norm_s = _rp().normalize_season_match_title(t)
            if norm_s:
                season_title_map.setdefault(norm_s, []).append((entry, _rp().extract_season_part_signature(t)))

    for anim in (local_anime or []):
        name = anim.get("name")
        if not name:
            continue
        for season_name in _rp()._list_local_season_folders(name):
            _register(anim, season_name, _rp().get_season_metadata_name(name, season_name))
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
            norm_s = _rp().normalize_season_match_title(cand)
            cand_sig = _rp().extract_season_part_signature(cand)
            if norm_s and norm_s in season_title_map:
                for entry, entry_sig in season_title_map[norm_s]:
                    if cand_sig == entry_sig:
                        return entry
        for cand in (title_candidates or []):
            if not cand:
                continue
            norm = _rp().normalize_anime_match_name(cand)
            if norm and norm in local_match_index:
                anim = local_match_index[norm]
                cand_sig = _rp().extract_season_part_signature(cand)
                anim_sig = _rp().extract_season_part_signature(anim.get("name"))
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
        anime_info = _rp().get_cached_external_anime_info(anilist_id=anilist_id, mal_id=mal_id, title_hint=title_hint)
    else:
        anime_info = _rp().get_cached_external_anime_info(anilist_id=anilist_id, mal_id=mal_id)
    if not anime_info:
        return render_template(
            "external_anime_error.html",
            anilist_id=anilist_id or f"MAL-{mal_id}",
            return_to=return_to,
            return_label=return_label,
            current_theme=_rp().load_settings().get("theme_preset", "dark-blue")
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
    local_anime = _rp().get_anime()
    local_match_index = _rp().build_local_anime_match_index(local_anime)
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
        current_theme=_rp().load_settings().get("theme_preset", "dark-blue")
    )

