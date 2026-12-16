# anibase/integrations/mal.py
"""Integrasi MyAnimeList: autentikasi OAuth PKCE, profil, scrobbling, dan daftar tontonan."""

import hashlib
import math
import os
import re
import json
import time
import threading
from typing import NamedTuple
from uuid import uuid4
from urllib.parse import quote, quote_plus
import logging
import requests
from flask import request, url_for
import anibase.constants as _constants
from anibase.logging import app_log
from anibase.utils import atomic_write_json_file, safe_join_media_path, sanitize_log_text
from anibase.settings import load_settings, get_effective_mal_client_id
from anibase.db import db_connection
from anibase.media import get_episode_number
from anibase.crypto import encrypt_auth_payload, decrypt_auth_payload


_MAL_AUTH_CACHE_KEY = None
_MAL_AUTH_CACHE_VALUE = None
_MAL_OAUTH_ATTEMPT = None


def load_mal_auth():
    global _MAL_AUTH_CACHE_KEY, _MAL_AUTH_CACHE_VALUE
    with _constants.MAL_AUTH_LOCK:
        target = _constants.MAL_AUTH_FILE
        if not os.path.exists(target):
            _MAL_AUTH_CACHE_KEY = None
            _MAL_AUTH_CACHE_VALUE = None
            return {}
        try:
            st = os.stat(target)
            cache_key = (os.path.abspath(target), st.st_ino, st.st_mtime_ns, st.st_size)
            if _MAL_AUTH_CACHE_KEY == cache_key and isinstance(_MAL_AUTH_CACHE_VALUE, dict):
                return dict(_MAL_AUTH_CACHE_VALUE)

            with open(target, "r", encoding="utf-8") as handle:
                raw_data = json.load(handle)
        except (OSError, ValueError):
            return {}

        if not isinstance(raw_data, dict):
            return {}

        decrypted = decrypt_auth_payload(raw_data)

        # Auto-migration: jika berkas di disk masih plaintext lama dan berisi token, segera upgrade ke ciphertext
        if raw_data.get("encrypted") is not True and decrypted.get("access_token"):
            try:
                _write_mal_auth(decrypted)
            except Exception as e:
                app_log(f"Auto-migrasi enkripsi kredensial MAL gagal: {e}", level=logging.WARNING)

        try:
            st = os.stat(target)
            _MAL_AUTH_CACHE_KEY = (os.path.abspath(target), st.st_ino, st.st_mtime_ns, st.st_size)
            _MAL_AUTH_CACHE_VALUE = dict(decrypted)
        except OSError:
            pass
        return decrypted


def _write_mal_auth(auth_data):
    global _MAL_AUTH_CACHE_KEY, _MAL_AUTH_CACHE_VALUE
    envelope = encrypt_auth_payload(auth_data) if auth_data else {}
    atomic_write_json_file(_constants.MAL_AUTH_FILE, envelope, "MyAnimeList Auth", private=True)
    _MAL_AUTH_CACHE_KEY = _MAL_AUTH_CACHE_VALUE = None


def save_mal_auth(auth_data):
    with _constants.MAL_AUTH_LOCK:
        payload = dict(auth_data, auth_generation=uuid4().hex) if auth_data else {}
        _write_mal_auth(payload)
        _constants.MAL_OAUTH_SESSIONS.clear()
        global _MAL_OAUTH_ATTEMPT
        _MAL_OAUTH_ATTEMPT = None
        with _MAL_USER_ANIME_STATUS_CACHE_LOCK:
            _MAL_USER_ANIME_STATUS_CACHE.clear()


def clear_mal_auth():
    global _MAL_AUTH_CACHE_KEY, _MAL_AUTH_CACHE_VALUE, _MAL_OAUTH_ATTEMPT
    with _constants.MAL_AUTH_LOCK:
        _MAL_OAUTH_ATTEMPT = None
        _constants.MAL_OAUTH_SESSIONS.clear()
        try:
            os.unlink(_constants.MAL_AUTH_FILE)
        except FileNotFoundError:
            pass
        _MAL_AUTH_CACHE_KEY = _MAL_AUTH_CACHE_VALUE = None
        clear_mal_profile_cache()
        with _MAL_USER_ANIME_STATUS_CACHE_LOCK:
            _MAL_USER_ANIME_STATUS_CACHE.clear()


def _owner_id(value):
    if type(value) is int and 0 < value <= 2**63 - 1:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 18:
        return int(value) or None
    return None


class MalSession(NamedTuple):
    auth_path: str
    generation: str
    owner_id: int | None


def _session_for_auth(auth):
    token = auth.get("access_token")
    if not isinstance(token, str) or not token:
        return None
    generation = auth.get("auth_generation")
    if not generation:
        generation = hashlib.sha256(token.encode()).hexdigest()
    return MalSession(os.path.abspath(_constants.MAL_AUTH_FILE), generation, _owner_id(auth.get("user_id")))


def get_mal_session():
    with _constants.MAL_AUTH_LOCK:
        return _session_for_auth(load_mal_auth())


def validate_mal_token_response(data, *, refresh_token=None):
    if not isinstance(data, dict):
        raise ValueError("Invalid MyAnimeList token response")
    access = data.get("access_token")
    refresh = data.get("refresh_token", refresh_token)
    lifetime = data.get("expires_in", 2592000)
    if not all(isinstance(token, str) and token.strip() and not any(c.isspace() for c in token)
               for token in (access, refresh)):
        raise ValueError("Invalid MyAnimeList credentials")
    if not isinstance(lifetime, (int, float)) or isinstance(lifetime, bool) or not math.isfinite(lifetime) or lifetime <= 0:
        raise ValueError("Invalid MyAnimeList token expiry")
    return {"access_token": access, "refresh_token": refresh, "expires_at": time.time() + lifetime}


def mal_profile_identity(profile):
    if not isinstance(profile, dict):
        return None
    user_id = _owner_id(profile.get("id"))
    name = profile.get("name")
    if not user_id or not isinstance(name, str) or not name.strip():
        return None
    picture = profile.get("picture")
    if isinstance(picture, dict):
        picture = picture.get("large")
    return {"user_id": user_id, "username": name, "picture": picture if isinstance(picture, str) else ""}


def update_mal_identity(session, profile):
    identity = mal_profile_identity(profile)
    with _constants.MAL_AUTH_LOCK:
        auth = load_mal_auth()
        if not session or session != _session_for_auth(auth) or not identity:
            return None
        if session.owner_id is not None and session.owner_id != identity["user_id"]:
            return None
        if any(auth.get(key) != value for key, value in identity.items()):
            auth.update(identity, auth_generation=session.generation)
            _write_mal_auth(auth)
        return auth


def is_mal_authenticated():
    return bool(load_mal_auth().get("access_token"))


def _scrobble_history_for(data, session):
    accounts = data.get("_accounts", {})
    if not session or session.owner_id is None or not isinstance(accounts, dict):
        return {}
    history = accounts.get(str(session.owner_id))
    return history if isinstance(history, dict) else {}


def load_mal_scrobble_history():
    with _constants.MAL_AUTH_LOCK, _constants.MAL_SCROBBLE_LOCK:
        return _scrobble_history_for(_read_mal_cache(_constants.MAL_SCROBBLE_CACHE), get_mal_session())


def record_mal_scrobble(mal_id, ep_num, status="watching", title=None):
    with _constants.MAL_AUTH_LOCK, _constants.MAL_SCROBBLE_LOCK:
        session = get_mal_session()
        if not session or session.owner_id is None:
            return False
        data = _read_mal_cache(_constants.MAL_SCROBBLE_CACHE)
        history = _scrobble_history_for(data, session)
        history[f"{mal_id}_{int(ep_num)}"] = {
            "timestamp": time.time(), "status": status,
            "mal_id": int(mal_id) if str(mal_id).isdigit() else mal_id,
            "ep_num": int(ep_num), "title": title, "auth_generation": session.generation,
        }
        accounts = data.get("_accounts")
        if not isinstance(accounts, dict):
            accounts = {}
            data["_accounts"] = accounts
        accounts[str(session.owner_id)] = history
        atomic_write_json_file(_constants.MAL_SCROBBLE_CACHE, data, "MAL Scrobble History")
        return True


def get_mal_token_info(auth=None):
    """Mengembalikan status kesehatan dan masa berlaku token OAuth MyAnimeList."""
    if auth is None:
        auth = load_mal_auth()

    if not auth or not auth.get("access_token"):
        return {
            "authenticated": False,
            "status": "disconnected",
            "status_label": "Tidak Terhubung",
            "badge_class": "badge-neutral",
            "expires_at": None,
            "expires_at_str": "-",
            "expires_in_days": None,
            "is_expired": False,
        }

    raw_expires = auth.get("expires_at", 0)
    try:
        expires_at = float(raw_expires)
    except (ValueError, TypeError):
        expires_at = 0.0

    if expires_at <= 0:
        return {
            "authenticated": True,
            "status": "unknown",
            "status_label": "Aktif (Masa berlaku tidak diketahui)",
            "badge_class": "badge-neutral",
            "expires_at": None,
            "expires_at_str": "-",
            "expires_in_days": None,
            "is_expired": False,
        }

    from datetime import datetime
    try:
        expires_str = datetime.fromtimestamp(expires_at).strftime("%d %b %Y, %H:%M")
    except Exception:
        expires_str = "-"

    remaining = expires_at - time.time()
    if remaining <= 0:
        return {
            "authenticated": True,
            "status": "expired",
            "status_label": "Token Kadaluarsa",
            "badge_class": "badge-danger",
            "expires_at": expires_at,
            "expires_at_str": expires_str,
            "expires_in_days": 0,
            "is_expired": True,
        }
    elif remaining < 86400 * 3:
        hours = max(1, int(remaining // 3600))
        return {
            "authenticated": True,
            "status": "expiring_soon",
            "status_label": f"Kadaluarsa dlm {hours} jam",
            "badge_class": "badge-warning",
            "expires_at": expires_at,
            "expires_at_str": expires_str,
            "expires_in_days": int(remaining // 86400),
            "is_expired": False,
        }
    else:
        days = int(remaining // 86400)
        return {
            "authenticated": True,
            "status": "valid",
            "status_label": f"Aktif ({days} hari tersisa)",
            "badge_class": "badge-success",
            "expires_at": expires_at,
            "expires_at_str": expires_str,
            "expires_in_days": days,
            "is_expired": False,
        }


def get_recent_mal_scrobbles(limit=10):
    """Mengambil daftar riwayat scrobble MyAnimeList terbaru, diurutkan descending."""
    history = load_mal_scrobble_history()
    if not history or not isinstance(history, dict):
        return []

    from datetime import datetime
    records = []
    for key, val in history.items():
        if not isinstance(val, dict):
            continue
        raw_ts = val.get("timestamp", 0)
        try:
            ts = float(raw_ts)
            dt_str = datetime.fromtimestamp(ts).strftime("%d %b %Y, %H:%M") if ts > 0 else "-"
        except Exception:
            ts = 0.0
            dt_str = "-"

        mal_id = val.get("mal_id")
        ep_num = val.get("ep_num")
        if mal_id is None or ep_num is None:
            parts = str(key).split("_")
            if len(parts) >= 2:
                if mal_id is None and parts[0].isdigit():
                    mal_id = int(parts[0])
                if ep_num is None:
                    try:
                        ep_num = int(parts[1])
                    except ValueError:
                        ep_num = parts[1]

        title = val.get("title")
        if not title:
            title = f"MAL Anime #{mal_id}" if mal_id else "Anime"

        status = str(val.get("status") or "watching").strip().lower()

        records.append({
            "key": key,
            "mal_id": mal_id,
            "ep_num": ep_num,
            "title": title,
            "status": status,
            "timestamp": ts,
            "timestamp_str": dt_str,
        })

    records.sort(key=lambda r: r["timestamp"], reverse=True)
    return records[:max(1, int(limit))]


def clear_mal_scrobble_record(anime_name, episode):
    from anibase.metadata import resolve_episode_metadata

    session = get_mal_session()
    if not session or session.owner_id is None:
        return
    mal_id = resolve_episode_metadata(anime_name, episode).get("mal_id")
    ep_num = get_episode_number(os.path.basename(episode))
    if not mal_id or not ep_num or ep_num <= 0:
        return
    with _constants.MAL_AUTH_LOCK, _constants.MAL_SCROBBLE_LOCK:
        if session != get_mal_session():
            return
        data = _read_mal_cache(_constants.MAL_SCROBBLE_CACHE)
        history = _scrobble_history_for(data, session)
        if history.pop(f"{mal_id}_{int(ep_num)}", None) is not None:
            atomic_write_json_file(_constants.MAL_SCROBBLE_CACHE, data, "MAL Scrobble History")


def cleanup_mal_oauth_sessions():
    with _constants.MAL_AUTH_LOCK:
        now = time.time()
        expired = [k for k, v in _constants.MAL_OAUTH_SESSIONS.items() if now - v["timestamp"] > 600]
        for key in expired:
            _constants.MAL_OAUTH_SESSIONS.pop(key, None)


def start_mal_oauth(state, verifier, redirect_uri, client_id):
    global _MAL_OAUTH_ATTEMPT
    with _constants.MAL_AUTH_LOCK:
        _MAL_OAUTH_ATTEMPT = state
        _constants.MAL_OAUTH_SESSIONS.clear()
        _constants.MAL_OAUTH_SESSIONS[state] = {
            "verifier": verifier, "redirect_uri": redirect_uri, "client_id": client_id,
            "timestamp": time.time(),
        }


def claim_mal_oauth(state):
    with _constants.MAL_AUTH_LOCK:
        cleanup_mal_oauth_sessions()
        if state != _MAL_OAUTH_ATTEMPT:
            return None
        return _constants.MAL_OAUTH_SESSIONS.pop(state, None)


def complete_mal_oauth(state, client_id, auth):
    with _constants.MAL_AUTH_LOCK:
        if state != _MAL_OAUTH_ATTEMPT or client_id != get_effective_mal_client_id(load_settings()):
            return False
        save_mal_auth(dict(auth, client_id=client_id))
        return True


def get_valid_mal_token():
    with _constants.MAL_AUTH_LOCK:
        auth = load_mal_auth()
        session = _session_for_auth(auth)
    if not session:
        return None
    token = auth["access_token"]
    expires_at = auth.get("expires_at") or 0
    refresh_token = auth.get("refresh_token")
    client_id = auth.get("client_id") or get_effective_mal_client_id(load_settings())
    if expires_at - time.time() > 300 or not refresh_token or not client_id:
        return token

    try:
        resp = requests.post(
            _constants.MAL_OAUTH_TOKEN_URL,
            data={"client_id": client_id, "grant_type": "refresh_token", "refresh_token": refresh_token},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
        if resp.status_code != 200:
            app_log(f"Failed to refresh MAL token: HTTP {resp.status_code}", "WARN")
            return None
        update = validate_mal_token_response(resp.json(), refresh_token=refresh_token)
        with _constants.MAL_AUTH_LOCK:
            current = load_mal_auth()
            if session != _session_for_auth(current):
                return None
            if current.get("access_token") != token or current.get("refresh_token") != refresh_token:
                return current.get("access_token")
            current.update(update, auth_generation=session.generation, client_id=client_id)
            _write_mal_auth(current)
            return current["access_token"]
    except (requests.RequestException, ValueError, OSError, RuntimeError, OverflowError) as error:
        app_log(f"MyAnimeList token refresh failed: {type(error).__name__}", "WARN")
        if time.time() < expires_at and session == get_mal_session():
            return token
        return None


def fetch_mal_user_profile(access_token, fields="id,name,picture"):
    resp = requests.get(
        f"{_constants.MAL_API_BASE_URL}/users/@me",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"fields": fields},
        timeout=10,
    )
    if resp.status_code != 200:
        raise requests.HTTPError(response=resp)
    profile = resp.json()
    if mal_profile_identity(profile) is None:
        raise ValueError("Invalid MyAnimeList profile")
    return profile


def _read_mal_cache(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _load_owned_cache(path, session):
    if not session or session.owner_id is None:
        return None
    data = _read_mal_cache(path)
    if data.get("owner_id") == session.owner_id and data.get("auth_generation") == session.generation:
        return data
    return None


def _save_owned_cache(path, data, label, session):
    if not session or session.owner_id is None or session != get_mal_session():
        return False
    atomic_write_json_file(path, dict(data, owner_id=session.owner_id, auth_generation=session.generation), label)
    return True


def load_mal_profile_cache():
    with _constants.MAL_AUTH_LOCK:
        return _load_owned_cache(_constants.MAL_PROFILE_CACHE, get_mal_session())


def save_mal_profile_cache(profile_data):
    with _constants.MAL_AUTH_LOCK:
        session = get_mal_session()
        if not session or _owner_id((profile_data.get("user") or {}).get("id")) != session.owner_id:
            return False
        return _save_owned_cache(_constants.MAL_PROFILE_CACHE, profile_data, "MAL Profile Cache", session)


def clear_mal_profile_cache():
    with _constants.MAL_AUTH_LOCK:
        try:
            os.remove(_constants.MAL_PROFILE_CACHE)
        except OSError:
            pass
        try:
            for fname in os.listdir(_constants.CACHE_DIR):
                if fname.startswith("mal_animelist_") and fname.endswith(".json"):
                    try:
                        os.remove(os.path.join(_constants.CACHE_DIR, fname))
                    except OSError:
                        pass
        except OSError:
            pass


def get_mal_user_full_profile(force=False):
    now = time.time()
    with _constants.MAL_AUTH_LOCK:
        auth = load_mal_auth()
        session = _session_for_auth(auth)
        cached = load_mal_profile_cache()
    if not force and cached and now - cached.get("cached_at", 0) < _constants.MAL_PROFILE_CACHE_TTL:
        return cached

    token = get_valid_mal_token() if session else None
    if token and session == get_mal_session():
        try:
            user_data = fetch_mal_user_profile(
                token, "id,name,picture,gender,birthday,location,joined_at,anime_statistics,time_zone,is_supporter",
            )
            with _constants.MAL_AUTH_LOCK:
                if update_mal_identity(session, user_data):
                    payload = {"cached_at": now, "is_stale": False, "user": user_data}
                    try:
                        save_mal_profile_cache(payload)
                    except OSError:
                        app_log("Could not save the MyAnimeList profile cache.", "WARN")
                    return payload
        except (requests.RequestException, ValueError, OSError, RuntimeError) as error:
            app_log(f"Failed to fetch MAL full profile: {type(error).__name__}", "WARN")

    if not session or session != get_mal_session():
        return {"cached_at": now, "is_stale": True, "user": None}
    if cached:
        return dict(cached, is_stale=True)
    return {
        "cached_at": now, "is_stale": True,
        "user": {
            "name": auth.get("username", "MAL User"), "picture": auth.get("picture", ""),
            "id": auth.get("user_id"), "anime_statistics": {},
        },
    }


def get_mal_animelist_cache_path(status, limit=100, offset=0):
    safe_status = "".join(c for c in (status or "all") if c.isalnum() or c in "_-")
    safe_limit = min(max(1, int(limit or 100)), 100)
    safe_offset = max(0, int(offset or 0))
    if safe_limit == 100 and safe_offset == 0:
        return os.path.join(_constants.CACHE_DIR, f"mal_animelist_{safe_status}.json")
    return os.path.join(_constants.CACHE_DIR, f"mal_animelist_{safe_status}_l{safe_limit}_o{safe_offset}.json")


def load_mal_animelist_cache(status, limit=100, offset=0):
    cache_path = get_mal_animelist_cache_path(status, limit=limit, offset=offset)
    with _constants.MAL_AUTH_LOCK:
        return _load_owned_cache(cache_path, get_mal_session())


def save_mal_animelist_cache(status, items_data, limit=100, offset=0):
    cache_path = get_mal_animelist_cache_path(status, limit=limit, offset=offset)
    with _constants.MAL_AUTH_LOCK:
        return _save_owned_cache(cache_path, items_data, "MAL Animelist Cache", get_mal_session())


def get_mal_user_animelist(status="watching", limit=100, offset=0, force=False):
    now = time.time()
    safe_limit = min(max(1, int(limit or 100)), 100)
    safe_offset = max(0, int(offset or 0))
    with _constants.MAL_AUTH_LOCK:
        session = get_mal_session()
        cached = load_mal_animelist_cache(status, limit=safe_limit, offset=safe_offset)
    if not force and cached and (now - cached.get("cached_at", 0) < _constants.MAL_ANIMELIST_CACHE_TTL):
        return cached.get("items", [])

    token = get_valid_mal_token() if session and session.owner_id is not None else None
    if session != get_mal_session():
        return []
    if not token:
        return cached.get("items", []) if cached and session == get_mal_session() else []

    params = {
        "limit": safe_limit,
        "offset": safe_offset,
        "sort": "list_updated_at",
        "fields": "list_status{score,num_episodes_watched,is_rewatching,updated_at,status},num_episodes,mean,media_type,status,genres,main_picture,alternative_titles"
    }
    if status and status != "all":
        params["status"] = status

    try:
        resp = requests.get(
            f"{_constants.MAL_API_BASE_URL}/users/@me/animelist",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=15
        )
        if resp.status_code == 200:
            data = resp.json()
            items = data.get("data") if isinstance(data, dict) else None
            if not isinstance(items, list):
                raise ValueError("Invalid MyAnimeList anime list")
            with _constants.MAL_AUTH_LOCK:
                if session != get_mal_session():
                    return []
                save_mal_animelist_cache(
                    status, {"cached_at": now, "items": items, "paging": data.get("paging") or {}},
                    limit=safe_limit, offset=safe_offset,
                )
                return items
        else:
            app_log(f"MAL animelist API error {resp.status_code}: {sanitize_log_text(resp.text)}", "WARN")
    except Exception as e:
        app_log(f"MAL animelist API exception: {e}", "WARN")

    return cached.get("items", []) if cached and session == get_mal_session() else []


def _resolve_local_play_target(anime_name, season_name=None):
    """Return the first or active relative episode path for a local anime folder (or specific season)."""
    if not anime_name:
        return None
    try:
        from anibase.scanner import find_anime_path
        from anibase.media import get_episode_sort_key
        from anibase.watch import get_episode_watch_status
    except Exception:
        return None

    anime_path = find_anime_path(anime_name)
    if not anime_path or not os.path.isdir(anime_path):
        return None

    selected_season = None
    source_path = anime_path

    if season_name:
        candidate_path = safe_join_media_path(anime_path, season_name)
        if candidate_path and os.path.isdir(candidate_path):
            selected_season = season_name
            source_path = candidate_path
    else:
        try:
            dir_items = os.listdir(anime_path)
        except OSError:
            return None

        seasons = []
        for item in dir_items:
            item_path = os.path.join(anime_path, item)
            if not os.path.isdir(item_path):
                continue
            try:
                if any(fname.lower().endswith(_constants.VIDEO_EXTENSIONS) for fname in os.listdir(item_path)):
                    seasons.append(item)
            except OSError:
                continue

        if seasons:
            seasons.sort(key=get_episode_sort_key)
            selected_season = seasons[0]
            source_path = safe_join_media_path(anime_path, selected_season)
            if not source_path or not os.path.isdir(source_path):
                return None

    try:
        video_files = [
            fname for fname in os.listdir(source_path)
            if fname.lower().endswith(_constants.VIDEO_EXTENSIONS)
        ]
    except OSError:
        return None

    if not video_files:
        return None

    video_files.sort(key=get_episode_sort_key)
    relative_files = [
        (os.path.join(selected_season, fname).replace(os.sep, "/") if selected_season else fname)
        for fname in video_files
    ]
    for rel_file in relative_files:
        try:
            if not get_episode_watch_status(anime_name, rel_file).get("watched", False):
                return rel_file
        except Exception:
            break
    return relative_files[0]


MAL_MEDIA_TYPE_LABELS = {
    "tv": "TV",
    "tv_short": "TV Short",
    "tv_special": "TV Special",
    "movie": "Movie",
    "ova": "OVA",
    "ona": "ONA",
    "special": "Special",
    "music": "Music",
    "cm": "CM",
    "pv": "PV",
    "unknown": "",
}

MAL_STATUS_LABELS = {
    "watching": "Watching",
    "plan_to_watch": "Plan to Watch",
    "completed": "Completed",
    "on_hold": "On-Hold",
    "dropped": "Dropped",
    "all": "All Entries",
}


def format_mal_media_type(raw_media_type):
    key = str(raw_media_type or "").strip().lower()
    if not key:
        return ""
    if key in MAL_MEDIA_TYPE_LABELS:
        return MAL_MEDIA_TYPE_LABELS[key]
    return key.replace("_", " ").title()


def format_mal_status_label(raw_status):
    key = str(raw_status or "").strip().lower()
    if not key:
        return ""
    if key in MAL_STATUS_LABELS:
        return MAL_STATUS_LABELS[key]
    return key.replace("_", " ").title()


def _list_local_season_folders(anime_name):
    """Return video-containing season subfolder names inside an anime folder."""
    if not anime_name:
        return []
    try:
        from anibase.scanner import find_anime_path
        from anibase.media import get_episode_sort_key
    except Exception:
        return []

    anime_path = find_anime_path(anime_name)
    if not anime_path or not os.path.isdir(anime_path):
        return []
    try:
        dir_items = os.listdir(anime_path)
    except OSError:
        return []

    seasons = []
    for item in dir_items:
        item_path = os.path.join(anime_path, item)
        if not os.path.isdir(item_path):
            continue
        try:
            if any(fname.lower().endswith(_constants.VIDEO_EXTENSIONS) for fname in os.listdir(item_path)):
                seasons.append(item)
        except OSError:
            continue
    seasons.sort(key=get_episode_sort_key)
    return seasons


_LOCAL_MAL_INDEX_LOCK = threading.Lock()
_LOCAL_MAL_INDEX_CACHE = {
    "key": None,
    "expires_at": 0.0,
    "value": None,
}
_LOCAL_MAL_INDEX_TTL_SECONDS = 15.0


def invalidate_local_mal_library_index():
    with _LOCAL_MAL_INDEX_LOCK:
        _LOCAL_MAL_INDEX_CACHE["key"] = None
        _LOCAL_MAL_INDEX_CACHE["expires_at"] = 0.0
        _LOCAL_MAL_INDEX_CACHE["value"] = None


def _build_local_mal_library_index(local_anime, local_index=None):
    from anibase.metadata import (
        get_cached_metadata_only,
        get_season_metadata_name,
        normalize_provider_id,
        normalize_season_match_title,
        extract_season_part_signature,
        build_local_anime_match_index,
    )

    anime_names = tuple(
        anim.get("name")
        for anim in (local_anime or ())
        if isinstance(anim, dict) and anim.get("name")
    )
    anime_paths = tuple(getattr(_constants, "ANIME_PATHS", ()) or ())
    try:
        st_settings = os.stat(_constants.SETTINGS_FILE)
        settings_sig = (os.path.abspath(_constants.SETTINGS_FILE), st_settings.st_mtime_ns, st_settings.st_size)
    except OSError:
        settings_sig = (os.path.abspath(_constants.SETTINGS_FILE), 0, 0)
    try:
        st_meta = os.stat(_constants.METADATA_CACHE)
        meta_dir_sig = (os.path.abspath(_constants.METADATA_CACHE), st_meta.st_mtime_ns)
    except OSError:
        meta_dir_sig = (os.path.abspath(_constants.METADATA_CACHE), 0)

    cache_key = (anime_names, anime_paths, settings_sig, meta_dir_sig)
    now = time.monotonic()

    if local_index is None:
        with _LOCAL_MAL_INDEX_LOCK:
            if (
                _LOCAL_MAL_INDEX_CACHE["key"] == cache_key
                and _LOCAL_MAL_INDEX_CACHE["value"] is not None
                and now < _LOCAL_MAL_INDEX_CACHE["expires_at"]
            ):
                return _LOCAL_MAL_INDEX_CACHE["value"]

    resolved_local_index = local_index if local_index is not None else build_local_anime_match_index(local_anime)
    try:
        all_mappings = (load_settings() or {}).get("anilist_mappings") or {}
    except Exception:
        all_mappings = {}
    if not isinstance(all_mappings, dict):
        all_mappings = {}

    mal_id_to_local = {}
    anilist_id_to_local = {}
    season_title_index = {}

    def _register_candidate(anim, season_name, meta_key):
        entry = (anim, season_name)
        cached_info = get_cached_metadata_only(meta_key) or {}
        m_map = all_mappings.get(meta_key) or {}
        if not isinstance(m_map, dict):
            m_map = {}

        m_id = normalize_provider_id(cached_info.get("mal_id")) or normalize_provider_id(m_map.get("mal_id"))
        if m_id:
            mal_id_to_local.setdefault(str(m_id), entry)

        al_id = (
            normalize_provider_id(cached_info.get("anilist_id"))
            or normalize_provider_id(cached_info.get("id"))
            or normalize_provider_id(m_map.get("anilist_id"))
        )
        if al_id:
            anilist_id_to_local.setdefault(str(al_id), entry)

        title_candidates = {meta_key}
        if season_name and anim.get("name"):
            title_candidates.add(f"{anim['name']} {season_name}")
        if cached_info.get("title"):
            title_candidates.add(cached_info["title"])
        for t in title_candidates:
            norm_s = normalize_season_match_title(t)
            if norm_s:
                sig = extract_season_part_signature(t)
                season_title_index.setdefault(norm_s, []).append((entry, sig))

    for anim in (local_anime or ()):
        name = anim.get("name")
        if not name:
            continue
        # Index season subfolders first so Season 2 / Season 3 resolve specifically.
        for season_name in _list_local_season_folders(name):
            season_meta_key = get_season_metadata_name(name, season_name)
            _register_candidate(anim, season_name, season_meta_key)
        _register_candidate(anim, None, name)

    result = (resolved_local_index, mal_id_to_local, anilist_id_to_local, season_title_index)
    if local_index is None:
        with _LOCAL_MAL_INDEX_LOCK:
            _LOCAL_MAL_INDEX_CACHE["key"] = cache_key
            _LOCAL_MAL_INDEX_CACHE["expires_at"] = now + _LOCAL_MAL_INDEX_TTL_SECONDS
            _LOCAL_MAL_INDEX_CACHE["value"] = result
    return result


def enrich_mal_list_with_local_library(items, local_index=None):
    from anibase.web.helpers import get_anime
    from anibase.metadata import (
        normalize_anime_match_name,
        normalize_season_match_title,
        extract_season_part_signature,
        titles_have_season_part_conflict,
    )
    local_anime = get_anime()
    local_index, mal_id_to_local, anilist_id_to_local, season_title_index = _build_local_mal_library_index(
        local_anime,
        local_index=local_index,
    )

    enriched = []
    for item in (items or []):
        node = item.get("node", {})
        list_status = item.get("list_status", {})
        mal_id = str(node.get("id")) if node.get("id") else ""
        anilist_id = str(node.get("anilist_id")) if node.get("anilist_id") else ""

        matched_entry = mal_id_to_local.get(mal_id) if mal_id else None
        if not matched_entry and anilist_id:
            matched_entry = anilist_id_to_local.get(anilist_id)

        if not matched_entry:
            alt_titles = node.get("alternative_titles") or {}
            candidates = [
                node.get("title"),
                alt_titles.get("en"),
                alt_titles.get("ja"),
            ]
            for syn in alt_titles.get("synonyms") or []:
                candidates.append(syn)

            # 1) Season-normalized title match with strict (season_num, part_num) guard
            for cand in candidates:
                if not cand:
                    continue
                norm_s = normalize_season_match_title(cand)
                cand_sig = extract_season_part_signature(cand)
                if norm_s and norm_s in season_title_index:
                    for entry, entry_sig in season_title_index[norm_s]:
                        if cand_sig == entry_sig:
                            matched_entry = entry
                            break
                if matched_entry:
                    break

            # 2) Fallback to root local_index (still enforcing season/part signature parity)
            if not matched_entry:
                for cand in candidates:
                    if not cand:
                        continue
                    norm = normalize_anime_match_name(cand)
                    if norm and norm in local_index:
                        candidate_anim = local_index[norm]
                        cand_sig = extract_season_part_signature(cand)
                        anim_sig = extract_season_part_signature(candidate_anim.get("name"))
                        if not titles_have_season_part_conflict(cand, candidate_anim.get("name")):
                            matched_entry = (candidate_anim, None)
                            break

        local_match = matched_entry[0] if matched_entry else None
        matched_season = matched_entry[1] if matched_entry else None

        local_url = None
        play_url = None
        if local_match:
            matched_name = local_match["name"]
            try:
                if matched_season:
                    local_url = url_for("anime_detail", anime_name=matched_name, season=matched_season)
                else:
                    local_url = url_for("anime_detail", anime_name=matched_name)
            except Exception:
                local_url = f"/anime/{quote(matched_name, safe='')}"
                if matched_season:
                    local_url = f"{local_url}?season={quote(matched_season, safe='')}"

            play_episode = (
                _resolve_local_play_target(matched_name, season_name=matched_season)
                if matched_season
                else _resolve_local_play_target(matched_name)
            )
            if play_episode:
                try:
                    play_url = url_for("player", anime_name=matched_name, episode=play_episode)
                except Exception:
                    play_url = f"/player/{quote(matched_name, safe='')}/{quote(play_episode, safe='/')}"
            else:
                play_url = local_url

        try:
            return_to = request.full_path if request else "/profile"
            external_url = url_for("external_anime_detail", mal_id=mal_id, return_to=return_to) if mal_id else None
        except Exception:
            external_url = f"/anime/external/mal/{mal_id}" if mal_id else None

        enriched.append({
            "node": node,
            "list_status": list_status,
            "in_library": local_match is not None,
            "local_anime": local_match,
            "local_url": local_url,
            "external_url": external_url,
            "play_url": play_url,
            "media_type_label": format_mal_media_type(node.get("media_type")),
            "status_label": format_mal_status_label(list_status.get("status")),
        })
    return enriched


def get_user_anime_review(anime_name):
    """Mengambil rating dan review lokal untuk sebuah anime jika ada."""
    try:
        with db_connection() as conn:
            row = conn.execute(
                "SELECT mal_id, score, comments, updated_at FROM anime_user_reviews WHERE anime_name = ?",
                (anime_name,)
            ).fetchone()
            if row:
                return {
                    "anime_name": anime_name,
                    "mal_id": row[0],
                    "score": row[1],
                    "comments": row[2] or "",
                    "updated_at": row[3]
                }
    except Exception:
        pass
    return None


def save_user_anime_review(anime_name, mal_id=None, score=0, comments=""):
    """Menyimpan rating dan review lokal pengguna ke SQLite."""
    try:
        with db_connection() as conn:
            conn.execute("""
                INSERT INTO anime_user_reviews (anime_name, mal_id, score, comments, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(anime_name) DO UPDATE SET
                    mal_id = COALESCE(excluded.mal_id, anime_user_reviews.mal_id),
                    score = excluded.score,
                    comments = excluded.comments,
                    updated_at = excluded.updated_at
            """, (anime_name, int(mal_id) if mal_id else None, int(score or 0), str(comments or ""), time.time()))
            return True
    except Exception as e:
        app_log(f"Failed to save user review locally: {e}", "WARN")
        return False


_MAL_USER_ANIME_STATUS_CACHE = {}
_MAL_USER_ANIME_STATUS_CACHE_LOCK = threading.Lock()
_MAL_USER_ANIME_STATUS_CACHE_TTL = 3600  # 1 hour


def _cache_anime_status(session, mal_id, status):
    with _MAL_USER_ANIME_STATUS_CACHE_LOCK:
        _MAL_USER_ANIME_STATUS_CACHE[(session, mal_id)] = {"cached_at": time.time(), "data": status}


def get_mal_user_anime_status(mal_id, token=None, force=False):
    try:
        norm_id = int(mal_id)
    except (ValueError, TypeError):
        return None

    with _constants.MAL_AUTH_LOCK:
        auth = load_mal_auth()
        session = _session_for_auth(auth)
        if not session or (token is not None and token != auth.get("access_token")):
            return None
        with _MAL_USER_ANIME_STATUS_CACHE_LOCK:
            cached = _MAL_USER_ANIME_STATUS_CACHE.get((session, norm_id))
        if not force and cached and time.time() - cached["cached_at"] < _MAL_USER_ANIME_STATUS_CACHE_TTL:
            return cached["data"]

        for list_type in ("completed", "watching") if not force else ():
            cached_list = load_mal_animelist_cache(list_type) or {}
            for item in cached_list.get("items", []):
                if (item.get("node") or {}).get("id") == norm_id:
                    status = item.get("list_status") or {"status": list_type}
                    _cache_anime_status(session, norm_id, status)
                    return status

    token = token or get_valid_mal_token()
    if not token or session != get_mal_session():
        return None
    try:
        resp = requests.get(
            f"{_constants.MAL_API_BASE_URL}/anime/{norm_id}?fields=my_list_status",
            headers={"Authorization": f"Bearer {token}"}, timeout=10,
        )
        if resp.status_code in (200, 404):
            status = resp.json().get("my_list_status") if resp.status_code == 200 else None
            with _constants.MAL_AUTH_LOCK:
                if session != get_mal_session():
                    return None
                if session.owner_id is not None:
                    _cache_anime_status(session, norm_id, status)
                return status
    except (requests.RequestException, ValueError, AttributeError) as error:
        app_log(f"Failed to check MAL user status for anime {norm_id}: {type(error).__name__}", "DEBUG")
    return None


def update_mal_user_anime_status(mal_id, num_watched=None, score=None, status=None, comments=None,
                                 anime_name=None, is_rewatching=None, *, expected_session=None):
    from anibase.metadata import normalize_provider_id
    session = expected_session or get_mal_session()
    if session != get_mal_session():
        return {"ok": False, "reason": "account_changed"}
    token = get_valid_mal_token() if session else None
    if not token:
        return {"ok": False, "reason": "not_authenticated"}

    mal_id = normalize_provider_id(mal_id)
    if not mal_id:
        return {"ok": False, "reason": "invalid_mal_id"}

    payload = {}
    if num_watched is not None:
        try:
            payload["num_watched_episodes"] = max(0, int(num_watched))
        except (ValueError, TypeError):
            pass
    if score is not None:
        try:
            payload["score"] = max(0, min(10, int(score)))
        except (ValueError, TypeError):
            pass
    if status is not None and status in ["watching", "completed", "on_hold", "dropped", "plan_to_watch"]:
        payload["status"] = status
    if is_rewatching is not None:
        payload["is_rewatching"] = "true" if is_rewatching else "false"
    if comments is not None:
        payload["comments"] = str(comments)

    if not payload:
        return {"ok": False, "reason": "no_updates"}

    url = f"{_constants.MAL_API_BASE_URL}/anime/{int(mal_id)}/my_list_status"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    if session != get_mal_session():
        return {"ok": False, "reason": "account_changed"}
    try:
        resp = requests.patch(url, data=payload, headers=headers, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            with _constants.MAL_AUTH_LOCK:
                if session != get_mal_session():
                    return {"ok": False, "reason": "account_changed"}
                clear_mal_profile_cache()
                if session.owner_id is not None:
                    _cache_anime_status(session, mal_id, data)
                if anime_name and (score is not None or comments is not None):
                    save_user_anime_review(anime_name, mal_id=mal_id, score=score or 0, comments=comments or "")
                return {"ok": True, "data": data}
        return {"ok": False, "reason": f"http_{resp.status_code}", "text": resp.text}
    except Exception as e:
        return {"ok": False, "reason": "network_error", "error": str(e)}



def enqueue_pending_scrobble(anime_name, episode, ep_num=None, mal_id=None, status="watching",
                              error_message="", *, expected_session=None):
    session = expected_session or get_mal_session()
    if not session or session.owner_id is None:
        return False
    if ep_num is None:
        ep_num = get_episode_number(os.path.basename(episode))
    if not ep_num or ep_num <= 0:
        return False
    if not mal_id:
        from anibase.metadata import resolve_episode_metadata
        mal_id = resolve_episode_metadata(anime_name, episode).get("mal_id")

    now = time.time()
    try:
        with _constants.MAL_AUTH_LOCK:
            if session != get_mal_session():
                return False
            with db_connection(timeout=0.3) as conn:
                conn.execute("""
                    INSERT INTO mal_pending_scrobbles (
                        owner_id, auth_generation, anime_name, episode, ep_num, mal_id, status,
                        attempts, last_attempt_at, last_error, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                    ON CONFLICT(owner_id, anime_name, episode) DO UPDATE SET
                        auth_generation = excluded.auth_generation,
                        ep_num = excluded.ep_num,
                        mal_id = COALESCE(excluded.mal_id, mal_pending_scrobbles.mal_id),
                        status = excluded.status,
                        attempts = mal_pending_scrobbles.attempts + 1,
                        last_attempt_at = excluded.last_attempt_at,
                        last_error = excluded.last_error
                """, (
                    session.owner_id, session.generation, anime_name, episode, int(ep_num),
                    int(mal_id) if mal_id else None, status, now,
                    str(error_message)[:255] if error_message else None, now,
                ))
        app_log(f"Queued pending offline MAL scrobble for {anime_name} Ep {int(ep_num)}.", "INFO")
        return True
    except Exception as error:
        app_log(f"Failed to enqueue pending MAL scrobble: {error}", "WARN")
        return False


def get_pending_scrobbles(limit=50):
    with _constants.MAL_AUTH_LOCK:
        session = get_mal_session()
        if not session or session.owner_id is None:
            return []
        try:
            with db_connection(timeout=0.3) as conn:
                conn.row_factory = lambda cursor, row: dict(zip((col[0] for col in cursor.description), row))
                return conn.execute("""
                    SELECT id, anime_name, episode, ep_num, mal_id, status,
                           attempts, last_attempt_at, last_error, created_at
                    FROM mal_pending_scrobbles
                    WHERE owner_id = ?
                    ORDER BY created_at ASC
                    LIMIT ?
                """, (session.owner_id, max(1, int(limit)))).fetchall()
        except Exception as error:
            app_log(f"Failed to query pending MAL scrobbles: {error}", "WARN")
            return []


def remove_pending_scrobble(item_id):
    with _constants.MAL_AUTH_LOCK:
        session = get_mal_session()
        if not session or session.owner_id is None:
            return False
        try:
            with db_connection(timeout=0.3) as conn:
                return conn.execute(
                    "DELETE FROM mal_pending_scrobbles WHERE id = ? AND owner_id = ?",
                    (int(item_id), session.owner_id),
                ).rowcount > 0
        except Exception as error:
            app_log(f"Failed to remove pending scrobble item {item_id}: {error}", "WARN")
            return False


_PENDING_FLUSH_LOCK = threading.Lock()


def flush_pending_scrobbles(max_items=25):
    """Menyinkronkan antrean scrobble offline ke MyAnimeList saat koneksi tersedia."""
    settings = load_settings()
    if not settings.get("mal_scrobble_enabled") or not is_mal_authenticated():
        return {"processed": 0, "succeeded": 0, "failed": 0, "remaining": 0}

    if not _PENDING_FLUSH_LOCK.acquire(blocking=False):
        return {"processed": 0, "succeeded": 0, "failed": 0, "reason": "already_running"}

    try:
        with _constants.MAL_AUTH_LOCK:
            session = get_mal_session()
            pending_items = get_pending_scrobbles(limit=max_items)
        if not pending_items:
            return {"processed": 0, "succeeded": 0, "failed": 0, "remaining": 0}
        token = get_valid_mal_token()
        if not token:
            return {"processed": 0, "succeeded": 0, "failed": 0, "reason": "token_unavailable"}

        succeeded = 0
        failed = 0
        for item in pending_items:
            if session != get_mal_session():
                break
            res = scrobble_episode_to_mal(
                anime_name=item["anime_name"], episode=item["episode"], ep_num=item["ep_num"],
                force=True, allow_queue=False, expected_session=session,
            )
            with _constants.MAL_AUTH_LOCK:
                if session != get_mal_session():
                    break
                if res.get("ok") and remove_pending_scrobble(item["id"]):
                    succeeded += 1
                else:
                    failed += 1
                    try:
                        with db_connection(timeout=0.3) as conn:
                            conn.execute("""
                                UPDATE mal_pending_scrobbles
                                SET attempts = attempts + 1, last_attempt_at = ?, last_error = ?
                                WHERE id = ? AND owner_id = ?
                            """, (time.time(), str(res.get("reason", "sync_failed"))[:255], item["id"], session.owner_id))
                    except Exception as error:
                        app_log(f"Failed to update pending MAL scrobble: {error}", "WARN")
            time.sleep(0.5)

        with _constants.MAL_AUTH_LOCK:
            changed = session != get_mal_session()
            remaining = 0 if changed else len(get_pending_scrobbles(limit=100))
        result = {"processed": succeeded + failed, "succeeded": succeeded, "failed": failed, "remaining": remaining}
        if changed:
            result["reason"] = "account_changed"
        return result
    finally:
        _PENDING_FLUSH_LOCK.release()


def scrobble_episode_to_mal(anime_name, episode, ep_num=None, force=False, allow_queue=True, *, expected_session=None):
    from anibase.metadata import resolve_episode_metadata

    session = expected_session or get_mal_session()
    settings = load_settings()
    if not settings.get("mal_scrobble_enabled") or not session:
        return {"ok": False, "reason": "not_enabled"}

    if session != get_mal_session():
        return {"ok": False, "reason": "account_changed"}
    token = get_valid_mal_token()
    if session != get_mal_session():
        return {"ok": False, "reason": "account_changed"}
    if not token:
        if allow_queue:
            enqueue_pending_scrobble(anime_name, episode, ep_num=ep_num, error_message="token_unavailable", expected_session=session)
        return {"ok": False, "reason": "token_unavailable"}

    meta = resolve_episode_metadata(anime_name, episode)
    info = meta.get("info") or {}
    mal_id = meta.get("mal_id")
    metadata_name = meta.get("metadata_name") or anime_name
    if not mal_id:
        app_log(f"Cannot scrobble {anime_name}: MAL ID not found in metadata.", "INFO")
        return {"ok": False, "reason": "no_mal_id"}

    if ep_num is None:
        ep_num = get_episode_number(os.path.basename(episode))
    if not ep_num or ep_num <= 0:
        app_log(f"Cannot scrobble {anime_name}/{episode}: episode number could not be determined.", "INFO")
        return {"ok": False, "reason": "invalid_episode_number"}

    cache_key = f"{mal_id}_{int(ep_num)}"
    with _constants.MAL_AUTH_LOCK:
        if session != get_mal_session():
            return {"ok": False, "reason": "account_changed"}
        history = load_mal_scrobble_history()
    if not force and cache_key in history:
        return {"ok": True, "already_scrobbled": True, "mal_id": mal_id, "ep_num": int(ep_num)}

    anime_status = (info.get("status") or "").strip().upper()
    if not anime_status:
        try:
            with db_connection() as conn:
                row = conn.execute("SELECT status FROM anime_library WHERE name = ?", (anime_name,)).fetchone()
                if row and row[0]:
                    anime_status = str(row[0]).strip().upper()
        except Exception:
            pass

    is_airing = bool(
        anime_status in {"RELEASING", "CURRENTLY_AIRING", "AIRING", "NOT_YET_RELEASED"}
        or info.get("next_airing")
    )

    total_episodes = meta.get("total_episodes") or 0

    user_status_obj = get_mal_user_anime_status(mal_id, token=token)
    current_status = ""
    is_rewatching_flag = False
    if isinstance(user_status_obj, dict):
        current_status = str(user_status_obj.get("status") or "").strip().lower()
        is_rewatching_flag = bool(user_status_obj.get("is_rewatching"))

    local_review = get_user_anime_review(metadata_name)
    if not local_review and metadata_name != anime_name:
        local_review = get_user_anime_review(anime_name)
    was_completed_before = bool(
        current_status == "completed"
        or is_rewatching_flag
        or (local_review and local_review.get("score"))
    )

    rewatch_mode = str(settings.get("mal_rewatch_mode", "ignore")).strip().lower()
    is_final_episode = bool(
        (anime_name == "Movies")
        or (not is_airing and total_episodes > 0 and ep_num >= total_episodes)
    )

    payload = {
        "num_watched_episodes": int(ep_num)
    }

    if was_completed_before:
        if rewatch_mode == "ignore":
            with _constants.MAL_AUTH_LOCK:
                if session != get_mal_session():
                    return {"ok": False, "reason": "account_changed"}
                record_mal_scrobble(mal_id, ep_num, "completed", title=metadata_name or anime_name)
            app_log(f"Scrobble skipped for {metadata_name} Ep {ep_num}: anime is already completed on MAL (rewatch_mode=ignore).", "INFO")
            return {"ok": True, "already_completed": True, "mal_id": mal_id, "ep_num": int(ep_num), "status": "completed"}
        elif rewatch_mode == "rewatch":
            mal_status = "completed"
            is_rewatching = not is_final_episode
            payload["status"] = "completed"
            payload["is_rewatching"] = "true" if is_rewatching else "false"
        else:  # "revert"
            mal_status = "completed" if is_final_episode else "watching"
            payload["status"] = mal_status
    else:
        if is_final_episode:
            mal_status = "completed"
        else:
            mal_status = "watching"
        payload["status"] = mal_status

    url = f"{_constants.MAL_API_BASE_URL}/anime/{int(mal_id)}/my_list_status"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    last_error = None
    for attempt in range(3):
        if session != get_mal_session():
            return {"ok": False, "reason": "account_changed"}
        try:
            resp = requests.patch(url, data=payload, headers=headers, timeout=12)
            if resp.status_code == 200:
                with _constants.MAL_AUTH_LOCK:
                    if session != get_mal_session():
                        return {"ok": False, "reason": "account_changed"}
                    if session.owner_id is not None:
                        _cache_anime_status(session, int(mal_id), resp.json())
                    try:
                        record_mal_scrobble(mal_id, ep_num, mal_status, title=metadata_name or anime_name)
                        clear_mal_profile_cache()
                    except OSError as error:
                        app_log(f"Could not save the MyAnimeList scrobble cache: {error}", "WARN")
                rewatch_label = " (Rewatching)" if (was_completed_before and mal_status == "completed" and not is_final_episode) else ""
                app_log(f"Scrobbled {metadata_name} Ep {ep_num} ({mal_status}{rewatch_label}) to MyAnimeList successfully.", "INFO")
                return {
                    "ok": True,
                    "mal_id": mal_id,
                    "ep_num": int(ep_num),
                    "status": mal_status,
                    "is_rewatching": payload.get("is_rewatching") == "true"
                }
            elif resp.status_code in {500, 502, 503, 504} and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            else:
                app_log(f"MAL scrobble failed ({resp.status_code}) for {anime_name} Ep {ep_num}: {sanitize_log_text(resp.text)}", "WARN")
                if allow_queue and resp.status_code in {408, 429, 500, 502, 503, 504}:
                    enqueue_pending_scrobble(anime_name, episode, ep_num=ep_num, mal_id=mal_id, status=mal_status, error_message=f"http_{resp.status_code}", expected_session=session)
                return {"ok": False, "status_code": resp.status_code, "reason": resp.text}
        except (requests.RequestException, OSError) as error:
            last_error = error
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            app_log(f"MAL scrobble network error for {anime_name} Ep {ep_num}: {error}", "WARN")
            if allow_queue:
                enqueue_pending_scrobble(anime_name, episode, ep_num=ep_num, mal_id=mal_id, status=mal_status, error_message=str(error), expected_session=session)
            return {"ok": False, "reason": str(error)}

    if allow_queue:
        enqueue_pending_scrobble(anime_name, episode, ep_num=ep_num, mal_id=mal_id, status=mal_status, error_message=str(last_error) if last_error else "unknown_error", expected_session=session)
    return {"ok": False, "reason": str(last_error) if last_error else "unknown_error"}


def trigger_mal_scrobble_if_enabled(anime_name, episode):
    settings = load_settings()
    session = get_mal_session()
    if settings.get("mal_scrobble_enabled") and session:
        safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', anime_name)[:20]
        threading.Thread(
            target=scrobble_episode_to_mal,
            args=(anime_name, episode),
            kwargs={"expected_session": session},
            name=f"mal-scrobble-{safe_name}",
            daemon=True
        ).start()
        return True
    return False

