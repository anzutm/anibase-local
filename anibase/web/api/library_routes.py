# anibase/web/api/library_routes.py
"""Library search, metadata matching, poster/banner/image proxy, and deletion endpoints."""

import hashlib
import json
import os
import re
import sqlite3
import sys
import threading
import tempfile
import time
from dataclasses import dataclass, field
from functools import wraps
from urllib.parse import urlparse

import requests
from flask import abort, jsonify, request, send_file

from anibase.constants import RESOURCE_DIR
from anibase.logging import app_log
from anibase.utils import is_shutdown_requested, open_directory_fd, open_media_file
from anibase.background import start_background_job
from anibase.scanner import acquire_library_sync, _schedule_pending_sync_drain, reconcile_catalog_deletion, queue_pending_anime_sync
from anibase.watch import remove_episode_watch_status
from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import (
    get_json_body,
    host_only,
    json_error,
    require_action_token,
)

_IMAGE_PROXY_CACHE_LOCK = threading.Lock()
_IMAGE_PROXY_FLIGHT_LOCK = threading.Lock()
_IMAGE_PROXY_FLIGHTS = {}
_IMAGE_PROXY_WAITING = threading.BoundedSemaphore(16)
_IMAGE_PROXY_MAX_FETCHES = 4
_IMAGE_PROXY_TIMEOUT = 9.0
IMAGE_PROXY_MAX_CACHE_BYTES = 128 * 1024 * 1024
IMAGE_PROXY_MAX_CACHE_FILES = 500


@dataclass
class _ImageFlight:
    done: threading.Event = field(default_factory=threading.Event)
    status: int = 503


def _prune_image_proxy_cache(cache_dir: str) -> None:
    """Evict oldest cached proxy images when count or total size exceeds quota."""
    if not cache_dir or not os.path.isdir(cache_dir):
        return
    try:
        entries = []
        total_size = 0
        with os.scandir(cache_dir) as it:
            for entry in it:
                if not entry.is_file() or entry.name.startswith("."):
                    continue
                try:
                    st = entry.stat()
                except OSError:
                    continue
                entries.append((st.st_mtime, st.st_size, entry.path))
                total_size += st.st_size

        if len(entries) <= IMAGE_PROXY_MAX_CACHE_FILES and total_size <= IMAGE_PROXY_MAX_CACHE_BYTES:
            return

        entries.sort(key=lambda item: item[0])
        remaining_count = len(entries)
        for _mtime, size, path in entries:
            if remaining_count <= IMAGE_PROXY_MAX_CACHE_FILES and total_size <= IMAGE_PROXY_MAX_CACHE_BYTES:
                break
            try:
                os.remove(path)
                total_size = max(0, total_size - size)
                remaining_count -= 1
            except OSError:
                continue
    except OSError:
        pass


def _placeholder_image_response():
    placeholder = os.path.join(RESOURCE_DIR, "static", "img", "arcana.jpg")
    if os.path.exists(placeholder):
        # Do not let the browser cache the placeholder: a warmed cache should
        # replace it on the next request. `apply_cache_headers()` reads this
        # marker because it runs after the route.
        response = send_file(placeholder, max_age=0)
        response.headers["X-AniBase-Placeholder"] = "1"
        return response
    return "", 404


def _warm_poster_cache(api, anime_name):
    def warm():
        try:
            api.get_anilist_poster(anime_name)
        except Exception as error:
            app_log(f"Async poster warm failed for {anime_name}: {error}", "WARN")

    return start_background_job("poster-cache-warm", anime_name, 4, warm)


@host_only
def api_anilist_search():
    api = _api()
    query_text = request.args.get("q", "").strip()
    media_type = request.args.get("media_type", "").strip().lower()
    if len(query_text) < 2:
        return json_error(
            "invalid_search_query",
            "Enter at least two characters to search AniList.",
            400,
        )
    if len(query_text) > 120:
        return json_error(
            "invalid_search_query",
            "Search query is too long.",
            400,
        )

    results, error = api.search_anilist_anime(query_text)
    provider = api.ANILIST_METADATA_PROVIDER
    if error or not results:
        fallback_results, fallback_error = api.search_tenrai_anime(query_text)
        if fallback_results:
            results = fallback_results
            provider = api.TENRAI_METADATA_PROVIDER
            error = None
        elif error:
            return json_error("metadata_search_failed", fallback_error or error, 502)
    if media_type == "movie":
        results = [item for item in results if str(item.get("format") or "").upper() == "MOVIE"]
    return jsonify({"ok": True, "provider": provider, "results": results})


@host_only
def api_spotlight_search():
    api = _api()
    query = request.args.get("q", "").strip()
    limit = max(1, min(50, request.args.get("limit", default=20, type=int)))
    results = api.get_spotlight_results(query=query, limit=limit)
    response = jsonify(results)
    response.headers["Cache-Control"] = "no-cache"
    return response


def _serialize_catalog_mutation(func):
    @wraps(func)
    def wrapped(*args, **kwargs):
        if not acquire_library_sync(func.__name__):
            return json_error("sync_in_progress", "A library refresh is already running. Try again shortly.", 409)
        try:
            return func(*args, **kwargs)
        finally:
            _api().constants.LIBRARY_SYNC_LOCK.release()
            _schedule_pending_sync_drain()

    return wrapped


@host_only
@require_action_token
@_serialize_catalog_mutation
def api_update_anime_metadata_match():
    api = _api()
    data, error_response = get_json_body()
    if error_response:
        return error_response

    anime_name = str(data.get("anime_name") or "").strip()
    is_movie = str(data.get("media_type") or "").strip().lower() == "movie"
    movie_filename = str(data.get("movie_filename") or "").strip()
    if is_movie:
        movie_path = (
            api.safe_join_media_path(api.constants.MOVIE_PATH, movie_filename)
            if anime_name and movie_filename
            else None
        )
        if (
            not movie_path
            or not os.path.isfile(movie_path)
            or not movie_path.lower().endswith(api.VIDEO_EXTENSIONS)
            or api.clean_movie_title(movie_filename) != anime_name
        ):
            return json_error("movie_not_found", "Movie file was not found.", 404)
        anime_path = None
    else:
        anime_path = api.find_anime_path(anime_name) if anime_name else None
        if not anime_path:
            return json_error("anime_not_found", "Anime folder was not found.", 404)

    season_name = str(data.get("season_name") or "").strip()
    metadata_name = anime_name
    if season_name and not is_movie:
        season_path = api.safe_join_media_path(anime_path, season_name)
        if (
            not season_path
            or not os.path.isdir(season_path)
            or os.path.normcase(os.path.dirname(season_path)) != os.path.normcase(anime_path)
        ):
            return json_error("season_not_found", "Season folder was not found.", 404)
        metadata_name = api.get_season_metadata_name(anime_name, season_name)

    if data.get("automatic") is True:
        removed = api.remove_anilist_mapping(metadata_name)
        api.invalidate_anilist_cache(metadata_name)
        return jsonify({
            "ok": True,
            "automatic": True,
            "mapping_removed": removed,
        })

    provider = str(data.get("provider") or api.ANILIST_METADATA_PROVIDER).strip().lower()
    if provider == api.TENRAI_METADATA_PROVIDER:
        mal_id = api.normalize_provider_id(data.get("mal_id"))
        if mal_id is None:
            return json_error("invalid_mal_id", "Select a valid Tenrai title.", 400)
        metadata = api.normalize_anime_metadata_identity(
            api.get_tenrai_anime_info(metadata_name, mal_id=mal_id)
        )
        valid_match = (
            metadata
            and metadata.get("metadata_provider") == api.TENRAI_METADATA_PROVIDER
            and metadata.get("mal_id") == mal_id
        )
    else:
        provider = api.ANILIST_METADATA_PROVIDER
        try:
            anilist_id = int(data.get("anilist_id"))
        except (TypeError, ValueError):
            return json_error("invalid_anilist_id", "Select a valid AniList title.", 400)
        if anilist_id <= 0:
            return json_error("invalid_anilist_id", "Select a valid AniList title.", 400)
        metadata = api.normalize_anime_metadata_identity(
            api.get_anilist_info(metadata_name, anilist_id=anilist_id)
        )
        valid_match = metadata and metadata.get("anilist_id") == anilist_id
    if not valid_match:
        return json_error(
            "metadata_fetch_failed",
            f"{provider.title()} metadata could not be loaded for that title.",
            502,
        )

    safe_meta = api.safe_cache_name(metadata_name)
    cache_file = api.safe_join_media_path(api.METADATA_CACHE, f"{safe_meta}.json")
    if not cache_file:
        return json_error("invalid_metadata_name", "Invalid metadata cache path.", 400)
    try:
        with api.db_connection() as conn:
            if not is_movie and not season_name:
                conn.execute(
                    """
                    UPDATE anime_library
                    SET score = ?, genres = ?, year = ?, season = ?, status = ?
                    WHERE name = ?
                    """,
                    (
                        metadata.get("score"),
                        json.dumps(metadata.get("genres")),
                        metadata.get("year"),
                        metadata.get("season"),
                        metadata.get("status"),
                        anime_name,
                    ),
                )
                if conn.execute(
                    "SELECT 1 FROM anime_library WHERE name = ?", (anime_name,)
                ).fetchone():
                    api.sync_anime_fts(
                        conn, anime_name, title=metadata.get("title") or anime_name,
                        genres=metadata.get("genres"), synonyms=metadata.get("synonyms"),
                        description=metadata.get("description"),
                    )
        api.save_metadata_mapping(metadata_name, metadata, manual=True)
        api.invalidate_anilist_cache(metadata_name)
        api.atomic_write_json_file(cache_file, metadata, f"{provider.title()} metadata", ensure_ascii=False)
    except (sqlite3.Error, OSError) as error:
        api.app_log(f"Unable to update matched metadata for {anime_name}: {error}", "WARN")
        if not is_movie:
            queue_pending_anime_sync(anime_name)
        return json_error("metadata_save_failed", "Could not save the metadata match.", 500)

    return jsonify({
        "ok": True,
        "mapping": api.get_metadata_mapping(metadata_name),
        "metadata": {
            "anilist_id": metadata.get("anilist_id"),
            "mal_id": metadata.get("mal_id"),
            "provider": metadata.get("metadata_provider"),
            "title": metadata.get("title"),
        },
    })


@host_only
@require_action_token
def api_update_episode_display_name():
    api = _api()
    data, error_response = get_json_body()
    if error_response:
        return error_response

    anime_name = str(data.get("anime_name") or "").strip()
    episode_path = api.normalize_episode_path_key(data.get("episode"))
    anime_path = api.find_anime_path(anime_name)
    video_path = api.safe_join_media_path(anime_path, episode_path) if anime_path else None
    if (
        not anime_path
        or not episode_path
        or not video_path
        or not os.path.isfile(video_path)
        or not video_path.lower().endswith(api.VIDEO_EXTENSIONS)
    ):
        return json_error("episode_not_found", "Episode file was not found.", 404)

    requested_name = data.get("display_name", "")
    if not isinstance(requested_name, str):
        return json_error("invalid_display_name", "Display name must be text.", 400)
    if len(requested_name) > 500:
        return json_error("invalid_display_name", "Display name is too long.", 400)

    saved_name = api.save_episode_display_override(
        anime_name,
        episode_path,
        requested_name,
    )
    default_name = api.get_episode_default_display_name(os.path.basename(episode_path))
    return jsonify({
        "ok": True,
        "display_name": saved_name or default_name,
        "custom": bool(saved_name),
        "default_name": default_name,
    })


@host_only
@require_action_token
def refresh_library():
    """Refresh the local index quickly, then enrich metadata in the background."""
    api = _api()
    try:
        sync_result = api.sync_all_library("Manual home library refresh", enrich_metadata=False)
    except sqlite3.Error as error:
        api.app_log(f"Library refresh failed: {error}", "WARN")
        return json_error("library_refresh_failed", "Library refresh could not be completed.", 500)
    if sync_result.get("reason") == "sync_in_progress":
        return jsonify({
            "ok": False,
            "error": "sync_in_progress",
            "message": "A library refresh is already running. Try again shortly.",
        }), 409

    if not sync_result.get("ok"):
        return json_error(
            "library_refresh_failed",
            "Library refresh could not be completed.",
            500,
        )

    threading.Thread(
        target=api.sync_all_library,
        kwargs={"trigger_label": "Manual refresh metadata sync"},
        name="manual-metadata-sync",
        daemon=True,
    ).start()

    return jsonify({
        "ok": True,
        "anime_count": sync_result.get("anime_count", api.count_library_rows()),
        "message": "Library refreshed. Metadata will continue loading in the background.",
    })


def _cached_jpeg(root, name):
    try:
        handle = open_media_file(root, name)
    except OSError:
        return None
    try:
        info = os.fstat(handle.fileno())
        response = send_file(handle, mimetype="image/jpeg", max_age=86400,
                             last_modified=info.st_mtime, conditional=False)
        response.content_length = info.st_size
        response.set_etag(f"{info.st_mtime_ns:x}-{info.st_size:x}")
        return response.make_conditional(request, accept_ranges=True, complete_length=info.st_size)
    except BaseException:
        handle.close()
        raise


def poster(anime_name):
    api = _api()
    if not anime_name or anime_name in {".", ".."} or "/" in anime_name or "\\" in anime_name:
        return "", 404
    name = f"{api.safe_cache_name(anime_name)}.jpg"
    response = _cached_jpeg(api.POSTER_CACHE, name)
    if response is not None:
        return response
    _warm_poster_cache(api, anime_name)
    return _placeholder_image_response()


def banner(anime_name):
    api = _api()
    if not anime_name or anime_name in {".", ".."} or "/" in anime_name or "\\" in anime_name:
        return "", 404
    name = f"{api.safe_cache_name(anime_name)}.jpg"
    response = _cached_jpeg(api.BANNER_CACHE, name)
    if response is not None:
        return response
    _warm_poster_cache(api, anime_name)
    response = _cached_jpeg(api.POSTER_CACHE, name)
    return response if response is not None else _placeholder_image_response()


def character_img(anime_name, filename):
    api = _api()
    img_path = api.get_character_image_cache_path(anime_name, filename)
    if img_path and os.path.isfile(img_path):
        return send_file(img_path, max_age=86400)
    abort(404)


_PROXY_HOSTS = {"cdn.myanimelist.net", "s4.anilist.co", "img.anili.st"}
_PROXY_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def _proxy_image_type(signature):
    if signature.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if signature.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if signature.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if signature.startswith(b"RIFF") and signature[8:12] == b"WEBP":
        return "image/webp"
    return None


def _cached_proxy_image(cache_dir, name):
    handle = None
    try:
        handle = open_media_file(cache_dir, name)
        length = os.fstat(handle.fileno()).st_size
        if not length:
            handle.close()
            return None
        signature = handle.read(12)
        handle.seek(0)
        mime = _proxy_image_type(signature)
        if mime not in _PROXY_TYPES:
            handle.close()
            return None
        try:
            os.utime(os.path.join(cache_dir, name), None)
        except OSError:
            pass
        response = send_file(handle, mimetype=mime, max_age=86400)
        response.content_length = length
        return response
    except OSError:
        if handle is not None:
            handle.close()
        return None
    except BaseException:
        if handle is not None:
            handle.close()
        raise


def _proxy_chunks(response):
    # urllib3 read1 yields available bytes without filling an entire chunk.
    raw = getattr(response, "raw", None)
    read = getattr(raw, "read1", None)
    if isinstance(response, requests.Response) and callable(read):
        from urllib3.exceptions import HTTPError, TimeoutError as UpstreamTimeout
        try:
            while chunk := read(65536, decode_content=True):
                yield chunk
        except UpstreamTimeout as exc:
            raise requests.Timeout("Upstream image read timed out") from exc
        except HTTPError as exc:
            raise requests.RequestException("Upstream image read failed") from exc
    else:
        yield from response.iter_content(chunk_size=4096)


def _fetch_proxy_image(api, url, cache_dir, name, deadline):
    max_bytes = 8 * 1024 * 1024
    tmp_path = upstream = None
    try:
        upstream = api.safe_provider_get(
            url, headers={"User-Agent": "AniBase/1.0 image proxy", "Accept-Encoding": "identity"},
            allowed_hosts=_PROXY_HOSTS, max_redirects=3, stream=True, requester=api.requests.get,
            deadline=deadline,
        )
        content_type = (upstream.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if upstream.status_code != 200 or content_type not in _PROXY_TYPES:
            return 404
        length = upstream.headers.get("Content-Length")
        if length and length.isdigit() and int(length) > max_bytes:
            return 413
        os.makedirs(cache_dir, exist_ok=True)
        size = 0
        with tempfile.NamedTemporaryFile(dir=cache_dir, prefix=".image-proxy-", suffix=".tmp",
                                         mode="w+b", delete=False) as out:
            tmp_path = out.name
            for chunk in _proxy_chunks(upstream):
                if is_shutdown_requested():
                    return 503
                if time.monotonic() >= deadline:
                    return 504
                size += len(chunk)
                if size > max_bytes:
                    return 413
                out.write(chunk)
            if time.monotonic() >= deadline:
                return 504
            out.seek(0)
            if not size or _proxy_image_type(out.read(12)) != content_type:
                return 404
        with _IMAGE_PROXY_CACHE_LOCK:
            os.replace(tmp_path, os.path.join(cache_dir, name))
            tmp_path = None
            _prune_image_proxy_cache(cache_dir)
        return 200
    except ValueError:
        return 403
    except requests.Timeout:
        return 504
    except requests.RequestException:
        return 404
    except OSError:
        return 503
    finally:
        if upstream is not None:
            try:
                upstream.close()
            except Exception:
                pass
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def image_proxy():
    """Coalesce provider fetches per cache key and stream completed images from disk."""
    api = _api()
    url = api.sanitize_external_url(request.args.get("url"))
    if not url:
        abort(400)
    parsed = urlparse(url)
    if (parsed.hostname or "").casefold() not in _PROXY_HOSTS:
        abort(403)
    extension = os.path.splitext(parsed.path)[1].lower()
    if extension not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        extension = ".img"
    name = hashlib.sha256(url.encode("utf-8")).hexdigest() + extension
    cache_dir = api.IMAGE_PROXY_CACHE
    key = (os.path.abspath(cache_dir), name)
    cached = _cached_proxy_image(cache_dir, name)
    if cached is not None:
        return cached

    deadline = time.monotonic() + _IMAGE_PROXY_TIMEOUT
    with _IMAGE_PROXY_FLIGHT_LOCK:
        # A leader may have published the file since the initial miss.
        cached = _cached_proxy_image(cache_dir, name)
        if cached is not None:
            return cached
        flight = _IMAGE_PROXY_FLIGHTS.get(key)
        leader = flight is None
        if is_shutdown_requested() or (leader and len(_IMAGE_PROXY_FLIGHTS) >= _IMAGE_PROXY_MAX_FETCHES):
            abort(503)
        if leader:
            flight = _IMAGE_PROXY_FLIGHTS[key] = _ImageFlight()
        elif not _IMAGE_PROXY_WAITING.acquire(blocking=False):
            abort(503)
    if leader:
        try:
            flight.status = _fetch_proxy_image(api, url, cache_dir, name, deadline)
        finally:
            with _IMAGE_PROXY_FLIGHT_LOCK:
                _IMAGE_PROXY_FLIGHTS.pop(key, None)
                flight.done.set()
    else:
        try:
            while not flight.done.wait(min(0.1, max(0, deadline - time.monotonic()))):
                if is_shutdown_requested():
                    abort(503)
                if time.monotonic() >= deadline:
                    abort(504)
        finally:
            _IMAGE_PROXY_WAITING.release()
    if flight.status != 200:
        abort(flight.status)
    cached = _cached_proxy_image(cache_dir, name)
    return cached if cached is not None else abort(503)


@host_only
@require_action_token
@_serialize_catalog_mutation
def api_delete_anime():
    """Endpoint to delete an anime folder or movie file and all associated caches."""
    api = _api()
    payload, error = get_json_body() if request.is_json else (request.form, None)
    if error:
        return error
    anime_name = payload.get("anime_name")
    filename = payload.get("filename")
    raw_is_movie = payload.get("is_movie", False)
    if isinstance(raw_is_movie, str):
        is_movie = raw_is_movie.strip().lower() in {"1", "true", "yes", "on"}
    elif isinstance(raw_is_movie, bool):
        is_movie = raw_is_movie
    else:
        return json_error("invalid_media", "Invalid media type.", 400)
    if not isinstance(anime_name, str) or not anime_name or len(anime_name) > 255:
        return json_error("missing_anime_name", "Missing or invalid anime_name.", 400)

    if is_movie:
        if not isinstance(filename, str) or not filename or len(filename) > 4096:
            return json_error("missing_filename", "Missing or invalid filename for movie.", 400)

        movies_dir = api.find_media_path("Movies")
        if not movies_dir:
            return json_error("not_found", "Movies directory not found.", 404)

        target_path = api.safe_join_media_path(movies_dir, filename)
        if not target_path or not os.path.isfile(target_path):
            return json_error("not_found", "Movie file not found on disk.", 404)
        if not target_path.lower().endswith(api.VIDEO_EXTENSIONS):
            return json_error("invalid_movie_file", "Only video files can be deleted from the Movies folder.", 400)

        try:
            if os.unlink in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW"):
                parent, basename = os.path.split(target_path)
                directory = open_directory_fd(parent)
                try:
                    os.unlink(basename, dir_fd=directory)
                finally:
                    os.close(directory)
            else:
                os.remove(target_path)
        except OSError as e:
            api.app_log(f"Failed to delete movie file {target_path}: {e}", "ERROR")
            return json_error("delete_failed", "Failed to delete movie file.", 500)

        cleanup_summary = api.make_cache_cleanup_summary()
        movies_cache_dir = os.path.join(api.CACHE_DIR, "Movies")

        def remove_legacy_cache(ext):
            cache_file = api.safe_join_media_path(movies_cache_dir, f"{filename}{ext}")
            if cache_file and os.path.isfile(cache_file):
                os.remove(cache_file)

        def remove_title_cache():
            clean_title = api.clean_movie_title(filename)
            if clean_title:
                api.cleanup_anime_cache(clean_title, summary=cleanup_summary, include_watch_data=True)

        steps = (
            ("legacy image", lambda: remove_legacy_cache(".jpg")),
            ("legacy seek index", lambda: remove_legacy_cache(".vtt")),
            ("thumbnails", lambda: api.cleanup_thumbnails_for_video_paths(
                [target_path, os.path.join("Movies", filename)], cleanup_summary,
                thumbnail_cache_dir=api.THUMBNAIL_CACHE,
            )),
            ("watch history", lambda: api.remove_watch_history_entry(
                api.get_watch_history_key("Movies", filename),
            )),
            ("watch status", lambda: remove_episode_watch_status("Movies", filename)),
            ("title cache", remove_title_cache),
        )
        failed = []
        for label, cleanup in steps:
            previous_failures = cleanup_summary["failed"]
            try:
                cleanup()
            except Exception as error:
                api.app_log(f"Movie cleanup failed for {filename} ({label}): {error}", "WARN")
                failed.append(label)
            else:
                if cleanup_summary["failed"] > previous_failures:
                    api.app_log(f"Movie cleanup incomplete for {filename} ({label})", "WARN")
                    failed.append(label)

        api.app_log(f"Deleted movie file: {filename}", "INFO")
        if failed:
            return jsonify(status="success", ok=True, deleted=True, cleanup_complete=False,
                           warning="The movie file was deleted, but some cache or watch data could not be removed.",
                           cleanup_failed=failed)
        return jsonify(status="success", ok=True, deleted=True, cleanup_complete=True)

    target_path = api.find_anime_path(anime_name)
    if not target_path or not os.path.isdir(target_path):
        return json_error("not_found", "Anime folder not found on disk.", 404)

    try:
        with api.db_connection() as conn:
            conn.execute("INSERT OR IGNORE INTO pending_catalog_deletions VALUES (?)", (anime_name,))
    except sqlite3.Error as error:
        api.app_log(f"Unable to record deletion for {anime_name}: {error}", "WARN")
        return json_error("delete_failed", "Could not prepare the library for deletion.", 500)

    directory = None
    try:
        import stat

        delete_path = target_path
        if sys.platform.startswith("linux") and os.path.isdir("/proc/self/fd"):
            parent, basename = os.path.split(target_path)
            directory = open_directory_fd(parent)
            delete_path = os.path.join("/proc/self/fd", str(directory), basename)

        def handle_remove_readonly(func, path, exc_info):
            if os.name == "nt":
                os.chmod(path, stat.S_IWRITE)
            else:
                abs_target = os.path.abspath(delete_path)
                parent = os.path.dirname(path)
                if parent and os.path.isdir(parent):
                    try:
                        if os.path.commonpath([abs_target, os.path.abspath(parent)]) == abs_target:
                            os.chmod(parent, 0o700)
                    except ValueError:
                        pass
                mode = 0o700 if os.path.isdir(path) else 0o600
                if not os.path.islink(path):
                    os.chmod(path, mode)
            func(path)

        if sys.version_info >= (3, 12):
            api.shutil.rmtree(delete_path, onexc=handle_remove_readonly)
        else:
            api.shutil.rmtree(delete_path, onerror=handle_remove_readonly)

        if os.path.lexists(delete_path):
            raise OSError("Anime folder still exists after deletion.")
    except Exception as e:
        api.app_log(f"Failed to delete anime folder {target_path}: {e}", "ERROR")
        return json_error(
            "delete_failed",
            "Failed to delete the anime folder. Database and cache were preserved.",
            500,
        )
    finally:
        if directory is not None:
            os.close(directory)

    try:
        reconcile_catalog_deletion(anime_name)
    except (sqlite3.Error, OSError) as error:
        api.app_log(f"Catalog reconciliation needed for {anime_name}: {error}", "WARN")
        queue_pending_anime_sync(anime_name)
        return jsonify(ok=False, deleted=True, status="error", error="catalog_cleanup_pending",
                       message="The folder was deleted. Library cleanup will be retried."), 500

    api.app_log(f"Deleted anime folder and caches for: {anime_name}", "INFO")
    return jsonify({"status": "success", "ok": True, "deleted": True})
