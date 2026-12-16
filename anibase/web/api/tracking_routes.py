# anibase/web/api/tracking_routes.py
"""MyAnimeList OAuth/scrobbling, watch progress/status, and Discord RPC endpoints."""

from functools import wraps
import math
import os
import secrets
from threading import Lock, Thread
import time
from urllib.parse import quote_plus

import requests
from flask import jsonify, redirect, request, url_for

from anibase.integrations import mal
from anibase.watch import WatchStorageError
from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import (
    _schedule_metadata_refresh,
    get_json_body,
    get_watch_status_payload,
    host_only,
    is_local_request,
    json_error,
    require_action_token,
    require_playback_action_token,
    validate_action_token,
)


def watch_storage_error_response(error):
    if error.busy:
        return json_error("watch_storage_busy", "Watch storage is busy. Try again shortly.", 503)
    if error.full:
        return json_error("watch_storage_full", "There is not enough space to save watch data.", 507)
    return json_error("watch_storage_failed", "Could not save watch data.", 500)


def _handle_watch_storage_error(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        try:
            return view(*args, **kwargs)
        except WatchStorageError as error:
            return watch_storage_error_response(error)
    return wrapped


@host_only
def mal_oauth_login():
    api = _api()
    settings = api.load_settings()
    if request.method == "POST":
        if not validate_action_token():
            return json_error(
                "invalid_action_token",
                "Invalid or missing action token.",
                403,
            )
        submitted_id = str(request.form.get("mal_client_id", "")).strip()
        if submitted_id:
            settings["mal_client_id"] = submitted_id
            api.save_settings(settings)

    client_id = api.get_effective_mal_client_id(settings)
    if not client_id:
        return redirect("/settings?mal_error=Please+configure+MyAnimeList+Client+ID+first")

    verifier = secrets.token_urlsafe(64)[:128]
    state = secrets.token_urlsafe(32)

    if client_id == api.DEFAULT_MAL_CLIENT_ID:
        redirect_uri = "http://localhost:5000/api/mal/callback"
    else:
        redirect_uri = url_for("mal_oauth_callback", _external=True)

    mal.start_mal_oauth(state, verifier, redirect_uri, client_id)

    auth_url = (
        f"{api.MAL_OAUTH_AUTH_URL}?"
        f"response_type=code&"
        f"client_id={quote_plus(client_id)}&"
        f"code_challenge={quote_plus(verifier)}&"
        f"code_challenge_method=plain&"
        f"state={quote_plus(state)}&"
        f"redirect_uri={quote_plus(redirect_uri)}"
    )
    return redirect(auth_url)


@host_only
def mal_oauth_callback():
    api = _api()
    error = request.args.get("error")
    if error:
        return redirect(f"/settings?mal_error={quote_plus(error)}")

    code = request.args.get("code")
    state = request.args.get("state")
    if not code or not state:
        return redirect("/settings?mal_error=Missing+authorization+code+or+state")

    session = mal.claim_mal_oauth(state)
    if not session:
        return redirect("/settings?mal_error=Invalid+or+expired+OAuth+session")

    verifier = session["verifier"]
    client_id = session["client_id"]
    redirect_uri = session["redirect_uri"]
    if client_id != api.get_effective_mal_client_id(api.load_settings()):
        return redirect("/settings?mal_error=MyAnimeList+Client+ID+changed")

    try:
        resp = api.requests.post(
            api.MAL_OAUTH_TOKEN_URL,
            data={
                "client_id": client_id,
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": verifier,
                "redirect_uri": redirect_uri,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        if resp.status_code != 200:
            from anibase.utils import sanitize_log_text
            api.app_log(f"MAL token exchange error {resp.status_code}: {sanitize_log_text(resp.text)}", "WARN")
            return redirect(f"/settings?mal_error=Token+exchange+failed+{resp.status_code}")

        auth_payload = mal.validate_mal_token_response(resp.json())
        profile = api.fetch_mal_user_profile(auth_payload["access_token"])
        identity = mal.mal_profile_identity(profile)
        if not identity:
            return redirect("/settings?mal_error=Could+not+verify+MyAnimeList+profile")
        auth_payload.update(identity)
        with api.constants.MAL_AUTH_LOCK:
            if not mal.complete_mal_oauth(state, client_id, auth_payload):
                return redirect("/settings?mal_error=MyAnimeList+session+changed")
            settings = api.load_settings()
            if not settings.get("mal_scrobble_enabled"):
                settings["mal_scrobble_enabled"] = True
                api.save_settings(settings)

        return redirect("/settings?mal_connected=1")
    except Exception as e:
        api.app_log(f"MAL callback error: {type(e).__name__}", "ERROR")
        return redirect("/settings?mal_error=OAuth+exchange+exception")


@host_only
@require_action_token
def mal_disconnect():
    api = _api()
    try:
        api.clear_mal_auth()
    except OSError:
        return redirect("/settings?mal_error=Could+not+remove+MyAnimeList+credentials")
    return redirect("/settings?mal_disconnected=1")


@host_only
def mal_status():
    api = _api()
    settings = api.load_settings()
    with api.constants.MAL_AUTH_LOCK:
        auth = api.load_mal_auth()
        is_authed = bool(auth.get("access_token"))
        pending_list = api.get_pending_scrobbles(limit=100) if is_authed else []
    token_info = api.get_mal_token_info(auth)
    return jsonify({
        "status": "success",
        "connected": is_authed,
        "username": auth.get("username", "") if is_authed else "",
        "picture": auth.get("picture", "") if is_authed else "",
        "scrobble_enabled": settings.get("mal_scrobble_enabled", False),
        "threshold": settings.get("mal_scrobble_threshold", 90),
        "rewatch_mode": settings.get("mal_rewatch_mode", "ignore"),
        "client_id_configured": bool(api.get_effective_mal_client_id(settings)),
        "pending_scrobbles": len(pending_list),
        "token_info": token_info,
    })


@host_only
@require_action_token
def mal_test_connection():
    api = _api()
    session = mal.get_mal_session()
    if not session:
        return jsonify(ok=False, valid=False, error="Not authenticated with MyAnimeList"), 401

    token = api.get_valid_mal_token()
    if session != mal.get_mal_session():
        return jsonify(ok=False, valid=False, error="MyAnimeList session changed. Try again."), 409
    if not token:
        return jsonify(ok=False, valid=False, error="Could not obtain a MyAnimeList access token."), 400

    try:
        profile = api.fetch_mal_user_profile(token)
        if mal.mal_profile_identity(profile) is None:
            return jsonify(ok=False, valid=False, error="Could not verify the MyAnimeList profile."), 502
        auth = mal.update_mal_identity(session, profile)
    except requests.HTTPError as error:
        status = error.response.status_code if error.response is not None else None
        if status in (401, 403):
            return jsonify(ok=False, valid=False, error="MyAnimeList rejected the access token."), 401
        if status == 429:
            return jsonify(ok=False, valid=False, error="MyAnimeList rate limit reached. Try again later."), 429
        return jsonify(ok=False, valid=False, error="Could not verify the MyAnimeList profile."), 502
    except (requests.RequestException, ValueError):
        return jsonify(ok=False, valid=False, error="Could not verify the MyAnimeList profile."), 502
    except (OSError, RuntimeError):
        return jsonify(ok=False, valid=False, error="Could not save MyAnimeList credentials."), 500
    if not auth:
        return jsonify(ok=False, valid=False, error="MyAnimeList session or profile changed. Try again."), 409

    return jsonify(
        ok=True, valid=True, username=auth["username"],
        token_info=api.get_mal_token_info(auth),
        message="MyAnimeList connection verified.",
    )


@host_only
def mal_recent_scrobbles():
    api = _api()
    limit_str = request.args.get("limit", "10")
    try:
        limit = min(50, max(1, int(limit_str)))
    except (ValueError, TypeError):
        limit = 10

    with api.constants.MAL_AUTH_LOCK:
        scrobbles = api.get_recent_mal_scrobbles(limit=limit)
        pending = api.get_pending_scrobbles(limit=10)
    return jsonify({
        "ok": True,
        "scrobbles": scrobbles,
        "pending": pending,
    })


# Keep only the latest job. The worker never uses Flask request state.
_RESYNC_JOB_LOCK = Lock()
_RESYNC_JOB = None


def _run_resync_job(api, job):
    try:
        result = api.flush_pending_scrobbles(expected_session=job["session"])
    except Exception as error:
        api.app_log(f"Manual MyAnimeList sync failed: {error}", "WARN")
        result = {"reason": "storage_unavailable"}
    with _RESYNC_JOB_LOCK:
        job["result"] = result


@host_only
@require_action_token
def mal_resync_pending():
    api = _api()
    if not api.is_mal_authenticated():
        return jsonify({"ok": False, "error": "Not authenticated with MyAnimeList"}), 401

    global _RESYNC_JOB
    if "job" in request.args or request.args.get("background") == "1":
        session = mal.get_mal_session()
        if session is None or session.owner_id is None:
            return jsonify(ok=False, error="Verify the MyAnimeList account first."), 400
        with _RESYNC_JOB_LOCK:
            job_id = request.args.get("job")
            job = _RESYNC_JOB
            if job_id is not None:
                if not job or job["id"] != job_id or job["session"] != session:
                    return jsonify(ok=False, error="Sync job is no longer available."), 404
                if job["result"] is None:
                    return jsonify(ok=True, pending=True, job=job_id), 202
                result = job["result"]
            else:
                if job and job["result"] is None:
                    if job["session"] == session:
                        return jsonify(ok=True, pending=True, job=job["id"]), 202
                    return jsonify(ok=False, error="The queue is already syncing."), 409
                job = {"id": secrets.token_urlsafe(18), "session": session, "result": None}
                _RESYNC_JOB = job
                try:
                    Thread(target=_run_resync_job, args=(api, job), daemon=True,
                           name="mal-manual-resync").start()
                except RuntimeError:
                    _RESYNC_JOB = None
                    return jsonify(ok=False, error="Could not start the sync worker."), 503
                return jsonify(ok=True, pending=True, job=job["id"]), 202
    else:
        result = api.flush_pending_scrobbles()
    reason = result.get("reason")
    if reason or result.get("failed") or result.get("remaining"):
        messages = {
            "already_running": ("The queue is already syncing.", 409),
            "rate_limited": ("MyAnimeList rate limit reached. Try again later.", 429),
            "account_changed": ("MyAnimeList session changed. Try again.", 409),
            "not_enabled": ("Enable scrobbling and verify the MyAnimeList account first.", 400),
            "storage_unavailable": ("Could not read or save the sync queue. Try again.", 503),
        }
        msg, status = messages.get(reason, ("Sync incomplete. Check the remaining items and try again later.", 502))
        return jsonify(ok=False, error=msg, result=result), status
    return jsonify(ok=True, result=result)


@host_only
@require_action_token
def mal_refresh_profile():
    api = _api()
    if not api.is_mal_authenticated():
        return jsonify({"ok": False, "error": "Not authenticated with MyAnimeList"}), 401

    profile = api.get_mal_user_full_profile(force=True)
    if profile.get("is_stale"):
        return jsonify({
            "ok": False,
            "is_stale": True,
            "error": "Could not reach MyAnimeList. Showing cached profile.",
            "user": profile.get("user"),
        }), 502
    return jsonify({
        "ok": True,
        "is_stale": False,
        "message": "Profile refreshed successfully",
        "user": profile.get("user"),
    })


@host_only
@require_action_token
def mal_update_progress():
    api = _api()
    if not api.is_mal_authenticated():
        return jsonify({"ok": False, "error": "Not authenticated with MyAnimeList"}), 401

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict()

    res = api.update_mal_user_anime_status(
        payload.get("mal_id"),
        num_watched=payload.get("num_watched"),
        score=payload.get("score"),
        status=payload.get("status"),
        comments=payload.get("comments"),
        anime_name=payload.get("anime_name"),
    )
    if res.get("ok"):
        return jsonify({"ok": True, "result": res.get("data")})
    return jsonify({"ok": False, "error": res.get("reason", "Update failed")}), 400


def _save_review_aliases(api, metadata_name, anime_name, mal_id, score, comments):
    api.save_user_anime_review(metadata_name, mal_id=mal_id, score=score or 0, comments=comments or "")
    if anime_name and anime_name != metadata_name:
        api.save_user_anime_review(anime_name, mal_id=mal_id, score=score or 0, comments=comments or "")


@host_only
@require_action_token
def api_mal_rate_review():
    """Endpoint untuk submit rating (skor 1-10) dan review/komentar pasca tamat."""
    api = _api()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        payload = request.form.to_dict()

    for field in ("anime_name", "metadata_name", "episode", "comments", "status"):
        value = payload.get(field)
        if value is not None and (not isinstance(value, str) or len(value) > 4096):
            return json_error("invalid_review", "Invalid review data.", 400)

    anime_name = (payload.get("anime_name") or "").strip()
    metadata_name = (payload.get("metadata_name") or anime_name).strip()
    episode = payload.get("episode")
    score = payload.get("score")
    comments = payload.get("comments")
    status = payload.get("status") or "completed"

    if score is not None:
        try:
            score = max(0, min(10, int(score)))
        except (ValueError, TypeError):
            score = 0

    mal_id = payload.get("mal_id")
    if not mal_id and (anime_name or episode):
        try:
            if episode:
                meta = api.resolve_episode_metadata(anime_name, episode)
                mal_id = meta.get("mal_id")
                metadata_name = meta.get("metadata_name") or metadata_name
            else:
                meta = api.resolve_episode_metadata(metadata_name, "")
                mal_id = meta.get("mal_id")
        except Exception:
            mal_id = None

    if not api.is_mal_authenticated():
        if metadata_name:
            _save_review_aliases(api, metadata_name, anime_name, mal_id, score, comments)
            return jsonify({
                "ok": True,
                "message": "Review & rating saved locally (MAL not connected)",
                "score": score,
                "comments": comments,
                "local_only": True,
            })
        return jsonify({"ok": False, "error": "Not authenticated with MyAnimeList"}), 401

    if not mal_id:
        if metadata_name:
            _save_review_aliases(api, metadata_name, anime_name, None, score, comments)
            return jsonify({
                "ok": True,
                "message": "Review & rating saved locally (No MAL ID)",
                "score": score,
                "comments": comments,
                "local_only": True,
            })
        return jsonify({"ok": False, "error": "MAL ID not found"}), 400

    session = mal.get_mal_session()
    res = api.update_mal_user_anime_status(
        mal_id,
        score=score,
        comments=comments,
        status=status,
        anime_name=metadata_name, expected_session=session,
    )
    with api.constants.MAL_AUTH_LOCK:
        if session != mal.get_mal_session() or res.get("reason") == "account_changed":
            return jsonify(ok=False, error="MyAnimeList session changed. Try again."), 409
        if res.get("ok"):
            _save_review_aliases(api, metadata_name, anime_name, mal_id, score, comments)
            return jsonify({
                "ok": True,
                "message": "Review & rating saved successfully",
                "score": score,
                "comments": comments,
                "data": res.get("data"),
            })

        if metadata_name:
            _save_review_aliases(api, metadata_name, anime_name, mal_id, score, comments)
            return jsonify({
                "ok": True,
                "message": "Saved locally, but MyAnimeList sync failed",
                "score": score,
                "comments": comments,
                "warning": res.get("reason", "Rating update failed"),
                "local_saved": True,
            })

        return jsonify({"ok": False, "error": res.get("reason", "Rating update failed")}), 400


@require_playback_action_token
@_handle_watch_storage_error
def update_progress():
    api = _api()
    anime_name, episode, data, error_response = get_watch_status_payload()
    if error_response:
        return error_response

    time_str = data.get("time_str")
    display_name = data.get("episode_display_name")
    if any(value is not None and (not isinstance(value, str) or len(value) > limit)
           for value, limit in ((time_str, 64), (display_name, 255))):
        return json_error("invalid_progress_data", "Invalid progress data.", 400)

    if not anime_name or not episode:
        return json_error(
            "missing_progress_fields",
            "Missing anime_name or episode.",
            400,
        )

    try:
        raw_episode_num = data.get("episode_num", 0)
        if raw_episode_num in (None, ""):
            episode_num = 0
        else:
            episode_num = api.normalize_episode_number(raw_episode_num)
            if episode_num is None:
                raise ValueError("invalid episode number")
        last_seconds = float(data.get("last_seconds", 0) or 0)
        duration = float(data.get("duration", 0) or 0)
        if not all(math.isfinite(value) and value >= 0 for value in (last_seconds, duration)):
            raise ValueError("non-finite progress value")
    except (TypeError, ValueError, OverflowError):
        return json_error(
            "invalid_progress_data",
            "Invalid progress data.",
            400,
        )

    api.update_watch_history(
        api.get_watch_history_key(anime_name, episode),
        episode,
        episode_num,
        time_str,
        last_seconds,
        duration,
        media_name=anime_name,
        display_name=api.get_watch_history_display_name(anime_name, episode),
        episode_display_name=data.get("episode_display_name"),
    )
    return jsonify({"ok": True, "status": "success"})


@require_action_token
def discord_presence_event():
    api = _api()
    if not is_local_request() or not api.constants.DISCORD_RPC_ENABLED:
        return jsonify(ok=True, ignored=True)
    data, error = get_json_body()
    if error:
        return error
    try:
        accepted = api.accept_discord_presence_event(data)
    except (ValueError, TypeError, OverflowError):
        return json_error("invalid_presence_event", "Invalid playback state.", 400)
    return jsonify(ok=True, accepted=accepted)


@require_playback_action_token
@_handle_watch_storage_error
def api_mark_episode_watched():
    api = _api()
    anime_name, episode, _, error_response = get_watch_status_payload()
    if error_response:
        return error_response

    if not anime_name or not episode:
        return json_error(
            "missing_watch_status_fields",
            "Missing anime_name or episode.",
            400,
        )

    api.mark_episode_watched(anime_name, episode, allow_scrobble=is_local_request())
    return jsonify({"ok": True, "watched": True})


@require_playback_action_token
@_handle_watch_storage_error
def api_mark_episode_unwatched():
    api = _api()
    anime_name, episode, _, error_response = get_watch_status_payload()
    if error_response:
        return error_response

    if not anime_name or not episode:
        return json_error(
            "missing_watch_status_fields",
            "Missing anime_name or episode.",
            400,
        )

    api.mark_episode_unwatched(anime_name, episode, allow_scrobble=is_local_request())
    return jsonify({"ok": True, "watched": False})


@require_playback_action_token
@_handle_watch_storage_error
def api_update_watch_status_progress():
    api = _api()
    anime_name, episode, data, error_response = get_watch_status_payload()
    if error_response:
        return error_response

    if not anime_name or not episode:
        return json_error(
            "missing_watch_status_fields",
            "Missing anime_name or episode.",
            400,
        )

    try:
        progress = float(data.get("progress", 0))
        if not math.isfinite(progress):
            raise ValueError("non-finite progress")
    except (TypeError, ValueError, OverflowError):
        return json_error("invalid_watch_status", "Invalid watch progress value.", 400)

    try:
        duration = float(data.get("duration", 0))
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("non-finite duration")
    except (TypeError, ValueError, OverflowError):
        return json_error("invalid_watch_status", "Invalid watch duration value.", 400)

    try:
        current_seconds = float(data.get("current_seconds", 0))
        if not math.isfinite(current_seconds) or current_seconds < 0:
            raise ValueError("non-finite current_seconds")
    except (TypeError, ValueError, OverflowError):
        return json_error("invalid_watch_status", "Invalid current playback time.", 400)

    progress = max(0, min(100, progress))
    settings = api.load_settings()
    threshold = float(settings.get("mal_scrobble_threshold") or 90)
    local_client = is_local_request()
    scrobbled = False

    def on_watched(name, filename):
        nonlocal scrobbled
        scrobbled = api.trigger_mal_scrobble_if_enabled(name, filename)

    status = api.update_episode_watch_status(
        anime_name,
        episode,
        {"progress": progress, "duration": duration, "current_seconds": current_seconds},
        threshold=threshold,
        on_watched=on_watched if local_client else None,
    )
    is_completed = False

    meta = api.resolve_episode_metadata(anime_name, episode, cache_only=True)
    info = meta.get("info") or {}
    mal_id = meta.get("mal_id")
    metadata_name = meta.get("metadata_name") or anime_name
    anime_title = meta.get("anime_title") or anime_name
    if local_client and not info.get("title"):
        _schedule_metadata_refresh(metadata_name)

    ep_num = api.get_episode_number(os.path.basename(episode))
    total_episodes = meta.get("total_episodes") or 0

    anime_status = (info.get("status") or "").strip().upper()
    is_airing = bool(
        anime_status in {"RELEASING", "CURRENTLY_AIRING", "AIRING", "NOT_YET_RELEASED"}
        or info.get("next_airing")
    )

    if anime_name == "Movies" or (not is_airing and total_episodes > 0 and ep_num and ep_num >= total_episodes):
        is_completed = True

    user_review = (
        (api.get_user_anime_review(metadata_name) or api.get_user_anime_review(anime_name))
        if (local_client and is_completed)
        else None
    )

    return jsonify({
        "ok": True,
        "watched": status.get("watched", False),
        "progress": status.get("progress", 0),
        "scrobbled": scrobbled,
        "anime_name": anime_name,
        "metadata_name": metadata_name,
        "anime_title": anime_title,
        "episode": episode,
        "is_completed": is_completed,
        "mal_id": int(mal_id) if mal_id else None,
        "mal_authenticated": api.is_mal_authenticated() if local_client else False,
        "ep_num": ep_num,
        "total_episodes": total_episodes,
        "user_score": user_review["score"] if user_review else None,
        "user_comments": user_review["comments"] if user_review else "",
    })


@host_only
@require_action_token
@_handle_watch_storage_error
def api_remove_watch_history_entry():
    api = _api()
    payload = request.get_json(silent=True) or request.form or {}
    history_key = payload.get("history_key") if isinstance(payload, dict) else None

    if not history_key:
        return json_error("missing_history_key", "Missing history_key.", 400)

    removed = api.remove_watch_history_entry(str(history_key))
    return jsonify({"ok": removed, "removed": removed})


@host_only
@require_action_token
def clear_rpc_route():
    """Compatibility endpoint for clients predating /api/discord/presence."""
    api = _api()
    owner_id = request.headers.get("X-AniBase-RPC-Session", "").strip() or None
    with api.RPC_STATE_LOCK:
        if api.constants.RPC_DESIRED and owner_id == api.constants.RPC_DESIRED["session"]:
            api.constants.RPC_DESIRED = None
            queued = api.dispatch_discord_rpc_task("reconcile")
        elif api.constants.RPC_DESIRED:
            queued = False
        else:
            queued = api.dispatch_discord_rpc_clear(owner_id)
    return jsonify({"status": "success", "queued": queued})
